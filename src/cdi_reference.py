"""Append one confirmed DI level. No fetch, inference from ETF or replay of a stale rate."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_DOWN
from hashlib import sha256
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from .raw_archive import RawArchive

# ANBIMA, feriados nacionais. The DI calendar is not the equity trading calendar.
FIXED = {"01-01", "04-21", "05-01", "09-07", "10-12", "11-02", "11-15", "11-20", "12-25"}
MOVABLE = {
    2026: {"02-16", "02-17", "04-03", "06-04"},
    2027: {"02-08", "02-09", "03-26", "05-27"},
    2028: {"02-28", "02-29", "04-14", "06-15"},
    2029: {"02-12", "02-13", "03-30", "05-31"},
}
SOURCE = "Taxa DI da B3 (Cetip) via Banco Central do Brasil · SGS 12"
NOTE = ("Acumulação da Psyche com as taxas diárias desde a base inclusive até o fim exclusivo. "
        "Sem nível em dia não útil financeiro.")
URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.12/dados?formato=json&dataInicial="
BRT = ZoneInfo("America/Sao_Paulo")


def business(day: date) -> bool:
    if day.year not in MOVABLE:
        raise ValueError(f"Revisar o calendário financeiro de {day.year}")
    return day.weekday() < 5 and day.isoformat()[5:] not in FIXED | MOVABLE[day.year]


def window(start, end):
    days = (start + timedelta(days=i) for i in range((end-start).days))
    return [d for d in days if business(d)]


def factor(rates, days):
    result = Decimal(1)
    for day in days:
        result = (result * (1 + rates[day]/100)).quantize(Decimal("1e-16"), rounding=ROUND_DOWN)
    return result


def inputs(evidence, start, end, retrospective):
    if not evidence:
        raise ValueError("SGS 12 indisponível")
    url, received, body = evidence
    if received.tzinfo is None:
        raise ValueError("Horário de recebimento sem fuso")
    capture_day = received.astimezone(BRT).date()
    if capture_day < end or (capture_day != end and not retrospective):
        raise ValueError("Consulta fora da coleta")
    if not url.startswith(URL):
        raise ValueError("Fonte diferente do SGS 12")
    query = url[len(URL):].split("&dataFinal=")
    lower, upper = [datetime.strptime(v, "%d/%m/%Y").date() for v in query]
    if lower > start or upper < end-timedelta(days=1):
        raise ValueError("Consulta não cobre o período")
    raw = json.loads(body)
    if not isinstance(raw, list):
        raise ValueError("Resposta SGS inválida")
    rates = {}
    for row in raw:
        d = datetime.strptime(row["data"], "%d/%m/%Y").date()
        if not lower <= d <= upper:
            raise ValueError("Data fora da consulta")
        if not start <= d < end:
            continue  # The DI rate on the end date never enters its own level.
        if (d in rates or not business(d) or
                not re.fullmatch(r"-?\d{1,2}\.\d{6}", str(row["valor"]))):
            raise ValueError(f"Taxa duplicada, calendário ou unidade inválida em {d}")
        rates[d] = Decimal(row["valor"])
    missing = set(window(start, end)) - rates.keys()
    if missing:
        raise ValueError(f"SGS 12 incompleto desde {min(missing)}")
    return rates


def reconcile_snapshot(snapshot, rates, days):
    """Corroborate each published rate from adjacent legacy levels rounded to 4 decimals."""
    rows = snapshot["benchmarks"]["CDI"]
    required = {d.isoformat() for d in days}
    checked = set()
    previous = None
    for row in rows:
        day = row["data"]
        if previous and day <= previous["data"]:
            raise ValueError("Datas de CDI no snapshot fora de ordem")
        if day in required:
            if previous is None:
                raise ValueError("Falta a base anterior no snapshot")
            prior = date.fromisoformat(previous["data"])
            if window(prior, date.fromisoformat(day)) != [prior]:
                raise ValueError("Lacuna no CDI do snapshot")
            before = Decimal(str(previous["valor"]))
            actual = Decimal(str(row["valor"]))
            multiplier = 1 + rates[date.fromisoformat(day)]/100
            # Each endpoint is independently rounded to four decimal places.
            tolerance = Decimal("0.00005") * (1+multiplier)
            if (not before.is_finite() or not actual.is_finite() or min(before, actual) <= 0 or
                    abs(actual - before*multiplier) > tolerance):
                raise ValueError(f"SGS 12 diverge da coleta em {day}")
            checked.add(day)
        previous = row
    if required != checked:
        raise ValueError("A coleta não comprova todas as taxas do intervalo")


def update_cdi(dashboard: Path, day: str, evidence, archive_root: Path, recipient,
               *, retrospective=False):
    """Extend only the current collection. A missing or conflicting input leaves the file intact."""
    end = date.fromisoformat(day)
    if not business(end):
        return "sem dia útil financeiro"
    path = dashboard / "historico/indices.json"
    data = json.loads(path.read_bytes())
    levels = data["series"]["CDI"]
    if data["versao"] != 1 or len(levels) < 2 or day != end.isoformat():
        raise ValueError("Contrato de índices incompatível")
    if levels[-1]["data"] == day:
        return "já registrado"
    prior, base = [date.fromisoformat(row["data"]) for row in levels[-2:]]
    if not prior < base < end or not business(prior) or not business(base):
        raise ValueError("Âncoras inválidas")
    snapshot = json.loads((dashboard / f"{day}.json").read_bytes())
    if snapshot["data"] != day or json.loads((dashboard / "index.json").read_bytes())[0] != day:
        raise ValueError("A data não é a coleta corrente")
    previous, last = [Decimal(str(row["valor"])) for row in levels[-2:]]
    if not all(v.is_finite() and v > 0 for v in (previous, last)):
        raise ValueError("Nível acumulado inválido")
    rates = inputs(evidence, prior, end, retrospective)
    # Both reference levels are rounded to 9 decimal places. Verify the overlap
    # without ever replacing an earlier level with today's revised data.
    if abs(previous * factor(rates, window(prior, base)) - last) > Decimal("0.000000002"):
        raise ValueError("Taxas do período anterior não conciliam com a série arquivada")
    days = window(base, end)
    reconcile_snapshot(snapshot, rates, days)
    new = round(last * factor(rates, days), 9)
    url, received, body = evidence
    provenance = dict(inicio=base.isoformat(), fim=day, nivel=float(new), taxas=len(days),
                      ultima_taxa=days[-1].isoformat(), consulta=url, recebido_em=received.isoformat(),
                      modo="reconciliacao_posterior" if retrospective else "coleta",
                      sha256=sha256(body).hexdigest())
    archive = RawArchive(str(archive_root), str(recipient), day)
    envelope = archive.save_sgs12(body, provenance)
    provenance.update(execucao=archive.target.name, cms_sha256=sha256(envelope.read_bytes()).hexdigest())
    levels.append({"data": day, "valor": float(new)})
    meta = data["metadados"]["CDI"]
    meta.update(fonte=SOURCE, nota=NOTE)
    meta.setdefault("atualizacoes", []).append(provenance)
    # Commit only the derived level and its provenance to the web bundle.
    encoded = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n"
    with NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as f:
        temp = Path(f.name)
        f.write(encoded.encode("utf8"))
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return f"{len(days)} taxas, última em {days[-1]}, nível {new}"


def validate_archive(dashboard: Path, archive_root: Path, latest: str):
    path = dashboard / "historico/indices.json"
    if not path.exists():
        return
    data = json.loads(path.read_bytes())
    levels = data["series"]["CDI"]
    if levels[-1]["data"] > latest:
        raise ValueError("CDI além da coleta")
    additions = data["metadados"]["CDI"].get("atualizacoes", [])
    if levels[-1]["data"] > "2026-12-21" and not additions:
        raise ValueError("CDI sem proveniência")
    if not additions:
        return
    tail = levels[-len(additions)-1:]
    if len(tail) != len(additions)+1 or tail[0]["data"] != "2026-12-21":
        raise ValueError("Origem da atualização CDI divergente")
    for prev, curr, entry in zip(tail, tail[1:], additions):
        start, end = date.fromisoformat(prev["data"]), date.fromisoformat(curr["data"])
        if (start >= end or not business(start) or not business(end)
                or entry["inicio"] != prev["data"] or entry["fim"] != curr["data"]
                or entry["nivel"] != curr["valor"] or curr["valor"] <= 0
                or not re.fullmatch(r"[a-f0-9]{64}", entry["sha256"])
                or not re.fullmatch(r"(?:[0-9]+-[0-9]+|[a-f0-9]{32})", entry["execucao"])):
            raise ValueError("Proveniência CDI inválida")
        days = window(start, end)
        if len(days) != entry["taxas"] or days[-1].isoformat() != entry["ultima_taxa"]:
            raise ValueError("Janela CDI inválida")
        raw = archive_root / curr["data"] / entry["execucao"] / "sgs12.zip.cms"
        if sha256(raw.read_bytes()).hexdigest() != entry["cms_sha256"]:
            raise ValueError("Envelope CDI divergente")

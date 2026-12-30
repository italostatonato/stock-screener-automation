"""Contrato público V2 separado. Nenhum arquivo V1 é escrito ou reutilizado como V2."""
from datetime import date, timedelta, datetime
from hashlib import sha256
from zoneinfo import ZoneInfo
import json
import os
from pathlib import Path
import re

from src.psyche15 import (DIRECTION, FIRST, LIVE, TRIAL, VERSION, digest, fingerprint,
                          numeric, screen, validate_result)
from src.ranking_history import read, write
from src.psyche15_documents import validate_documents
from src.psyche15_market import calendar, distributions, trading

FILES = {LIVE: "coletas.json", TRIAL: "simulacao.json"}
BUNDLE = "psyche15"
SHA = re.compile("[0-9a-f]{64}")


def series(origin):
    if origin not in FILES:
        raise ValueError("Origem desconhecida")
    return {"schema": 2, "versao": VERSION, "origem": origin, "metodo": fingerprint(), "datas": {}}


def validate(data, origin):
    if (data.keys() != series(origin).keys() or data["schema"] != 2 or data["origem"] != origin
            or data["versao"] != VERSION or data["metodo"] != fingerprint()
            or not isinstance(data["datas"], dict)):
        raise ValueError("Método, origem ou identidade v2 divergente")
    days = sorted(data["datas"])
    if origin == TRIAL:
        expected = [(date.fromisoformat(FIRST)+timedelta(weeks=i)).isoformat() for i in range(len(days))]
        if not days or days != expected:
            raise ValueError("Falta uma segunda-feira na simulação")
    for day, row in data["datas"].items():
        if date.fromisoformat(day).isoformat() != day or day < FIRST:
            raise ValueError("Data de sinal inválida")
        if set(row) != {*DIRECTION, "auditoria"}:
            raise ValueError("Par de classes incompleto")
        audit = row["auditoria"]
        if origin == LIVE:
            if set(audit) != {*DIRECTION, "run", "commit", "coleta"} or audit["coleta"] != day:
                raise ValueError("Metadados de coleta inconsistentes")
        else:
            if set(audit) != {*DIRECTION, "sensibilidade"} or set(audit["sensibilidade"]) != set(DIRECTION):
                raise ValueError("Teste de sensibilidade ausente")
            for cls in DIRECTION:
                f = audit["sensibilidade"][cls]
                if (set(f) != {"base", "aprovados", "selecionados"} or
                        any(type(v) is not int for v in f.values()) or
                        not 0 <= f["aprovados"] <= f["base"] <= row[cls]["funil"]["candidatos"]
                        or f["selecionados"] != min(f["aprovados"], 15)):
                    raise ValueError("Sensibilidade incoerente")
        for cls in DIRECTION:
            validate_result(row[cls], cls)
            if not SHA.fullmatch(audit[cls]):
                raise ValueError("Falta o hash da entrada")
        if origin == LIVE and (not audit["run"] or not audit["commit"] or not audit["coleta"]):
            raise ValueError("Coleta sem identificação")
    return days


def read_checked(path, origin):
    data = read(path)
    validate(data, origin)
    return data


def health(directory, *, require_live=False):
    folder = Path(directory) / BUNDLE
    if not folder.is_dir():
        raise ValueError("Pacote v2 ausente")
    allowed = {*FILES.values(), "retornos.json", "observados.json"}
    if any(p.name not in allowed or not p.is_file() for p in folder.iterdir()):
        raise ValueError("Artefato público inesperado na versão 2")
    stats = {}
    for origin, name in FILES.items():
        path = folder / name
        if not path.exists():
            if (folder / ("retornos.json" if origin == TRIAL else "observados.json")).exists():
                raise ValueError("Curva sem as seleções da mesma origem")
            continue
        data = read_checked(path, origin)
        days = sorted(data["datas"])
        stats[origin] = {"datas": len(days), "fim": days[-1] if days else None}
        returns = folder / ("retornos.json" if origin == TRIAL else "observados.json")
        if origin == TRIAL and not returns.exists():
            raise ValueError("Arquivo de retornos históricos ausente")
        if not returns.exists():
            continue
        curves = read(returns)
        if (curves["metodo"] != data["metodo"] or curves["origem"] != origin
                or curves["sha256"] != digest(data)):
            raise ValueError("Curvas vinculadas a outra seleção")
        if (set(curves) != {"acoes", "fiis", "metodo", "origem", "sha256", "fimSinal", "referencias"}
                or not days or curves["fimSinal"] != days[-1] or len(curves["referencias"]) != len(days)-1):
            raise ValueError("Calendário das referências divergente")
        tickers = {"BOVA11", "XFIX11", "IVVB11", "CDI"}
        for cls in DIRECTION:
            windows = curves[cls]
            if [w["sinal"] for w in windows] != days[:-1]:
                raise ValueError("Calendário incompatível com as seleções")
            for i, w in enumerate(windows):
                n = len(data["datas"][w["sinal"]][cls]["top"])
                ref = curves["referencias"][i]
                failures = w.get("falhas", [])
                if (set(w) - {"sinal", "inicio", "fim", "posicoes", "cobertura", "retorno", "falhas", "ajustes"}
                        or any(not re.fullmatch(r"[A-Z0-9]+ (?:→ [A-Z0-9]+|[0-9-]{10} ×[0-9.]+)", a)
                               for a in w.get("ajustes", []))
                        or type(w["cobertura"]) is not int or len(set(failures)) != n-w["cobertura"]
                        or not set(failures) <= {t["ticker"] for t in data["datas"][w["sinal"]][cls]["top"]}
                        or set(ref) != {"inicio", "fim", *tickers}
                        or any(ref[k] != w[k] or date.fromisoformat(w[k]).isoformat() != w[k]
                               for k in ("inicio", "fim"))
                        or any(ref[k] is not None and (not numeric(ref[k]) or ref[k] < -1) for k in tickers)):
                    raise ValueError("Referência, janela ou indicação de lacuna inconsistente")
                ok = n > 0 and w["cobertura"] == n
                if (not 0 <= w["cobertura"] <= n or w["posicoes"] != n
                        or (ok and (not numeric(w["retorno"]) or w["retorno"] < -1))
                        or (not ok and w["retorno"] is not None)
                        or not days[i] < w["inicio"] <= days[i+1] < w["fim"]
                        or (i and windows[i-1]["fim"] != w["inicio"])):
                    raise ValueError("Retorno sem lastro, data ou cobertura inconsistente")
    if not stats or (require_live and not stats.get(LIVE, {}).get("datas")):
        raise ValueError("Nenhuma coleta efetiva da v2")
    return stats


def append(directory, day, row):
    path = Path(directory) / BUNDLE / FILES[LIVE]
    data = read_checked(path, LIVE) if path.exists() else series(LIVE)
    recorded = data["datas"]
    if day in recorded and all(recorded[day]["auditoria"][k] == row["auditoria"][k]
                               and recorded[day][k] == row[k] for k in DIRECTION):
        return False
    if recorded and day <= max(recorded):
        raise ValueError("Revisão antiga ou conflitante. Manter o registro efetivamente observado.")
    recorded[day] = row
    validate(data, LIVE)
    write(path, data)
    return True


def validate_receipts(manifest, rows):
    """A data de alteração de uma base ou o último evento não substituem o recibo de consulta."""
    day = date.fromisoformat(manifest["data"])
    cutoff = datetime.fromisoformat(manifest["instante"])
    zone = ZoneInfo("America/Sao_Paulo")
    session = date.fromisoformat(manifest["ultimo_pregao"])
    if (not cutoff.tzinfo or cutoff.astimezone(zone).date() != day or session >= day
            or not SHA.fullmatch(manifest["sha256_calendario"])):
        raise ValueError("Sinal ou calendário sem evidência")
    start = day.replace(year=day.year-1, day=28 if (day.month, day.day) == (2, 29) else day.day)
    for row in rows:
        if row["motivo"] or row["dy"] is None:
            continue
        receipt = row.get("consulta_eventos", {})
        end = datetime.fromisoformat(receipt["consulta"]) if receipt.get("consulta") else None
        if (not end or not end.tzinfo or end > cutoff or end.astimezone(zone).date() < session
                or receipt.get("status") != "ok" or receipt.get("escopo") != "todos_os_avisos"
                or any(receipt.get(k) is not True for k in
                       ("paginas_completas", "vinculo_conferido", "versoes_conferidas"))
                or any(receipt.get(k) != row.get(k) for k in ("isin", "id", "ticker"))
                or row.get("pregao") != str(session) or date.fromisoformat(receipt["inicio"]) > start
                or date.fromisoformat(receipt["fim"]) != session
                or receipt.get("sha256") != row.get("sha256_eventos")
                or type(receipt.get("quantidade")) is not int or receipt["quantidade"] < 0
                or (row["dy"] > 0 and not receipt["quantidade"])):
            raise ValueError("Consulta de eventos sem comprovação até o sinal")


def capture_originals(archive, source, manifest, rows):
    """O extrato normalizado sozinho não substitui a resposta original do fornecedor."""
    originals = source / "originais"
    if originals.is_symlink() or originals.resolve().parent != source.resolve():
        raise ValueError("Pasta de originais inválida")
    hashes = set()

    def remember(proof):
        key = proof.get("sha256_original")
        if not isinstance(key, str) or not SHA.fullmatch(key):
            raise ValueError("Falta o hash do original")
        hashes.add(key)

    remember(manifest["calendario"])
    for row in rows:
        for name in ("consulta_eventos", "mercado"):
            if row.get(name) is not None:
                remember(row[name])
        for event in row.get("eventos", []):
            remember(event)
        docs = row.get("documentos", [])
        if len(row.get("originais_contabeis", [])) != len(docs):
            raise ValueError("Cada extrato exige um original correspondente")
        for doc, proof in zip(docs, row.get("originais_contabeis", [])):
            if doc["protocolo"] != proof["protocolo"] or doc["versao"] != proof["versao"]:
                raise ValueError("Protocolo ou versão divergente do original")
            remember(proof)
    for key in sorted(hashes):
        path = originals / key
        if not path.is_file() or path.is_symlink() or path.resolve().parent != originals.resolve():
            raise ValueError("Original ausente ou fora do cofre de entrada")
        raw = path.read_bytes()
        if not raw or sha256(raw).hexdigest() != key:
            raise ValueError("Original vazio ou alterado")
        archive.capture("original-" + key, raw)


def collect(source, directory, archive_dir, recipient, *, expected_day=None):
    """Consome um par pré-score e manifesto de aquisição. Não aceita arquivo de simulação."""
    import pandas as pd
    from src.raw_archive import RawArchive

    source, directory = Path(source), Path(directory)
    if (directory.resolve().is_relative_to(Path(archive_dir).resolve())
            or Path(archive_dir).resolve().is_relative_to(directory.resolve())
            or source.resolve().is_relative_to(directory.resolve())):
        raise ValueError("Área privada deve ficar fora da pasta pública")
    if (source.resolve().is_relative_to(Path(archive_dir).resolve()) or
            Path(archive_dir).resolve().is_relative_to(source.resolve()) or
            directory.resolve().is_relative_to(source.resolve())):
        raise ValueError("Separe insumos, pacote e arquivo")
    raw_manifest = (source / "manifesto.json").read_bytes()
    manifest = json.loads(raw_manifest)
    day = manifest["data"]
    if (not expected_day or expected_day != day or manifest["tipo"] != LIVE
            or manifest["metodo"] != fingerprint() or manifest["versao"] != VERSION):
        raise ValueError("Manifesto fora do sinal ou de outro método")
    archive = RawArchive(str(archive_dir), str(recipient), day)
    stamp = dict(run=archive.target.name, coleta=day,
                 commit=os.getenv("SCREENER_SOURCE_SHA") or os.getenv("GITHUB_SHA") or "local")
    collection = {"auditoria": stamp}
    inputs = {}
    for cls in DIRECTION:
        raw = (source / f"{cls}.json").read_bytes()
        rows = json.loads(raw)
        spec = manifest[cls]
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"Fonte ausente em {cls}")
        archive.capture("manifesto-fonte.json", raw_manifest)
        archive.capture("universo.json", raw)
        capture_originals(archive, source, manifest, rows)
        archive.save(cls, VERSION, pd.DataFrame(rows), required_input="universo.json")
        if (not spec["fonte"] or spec["status"] != "ok" or spec["linhas"] != len(rows)
                or spec["sha256"] != digest(rows) or spec["janela_dy_verificada"] is not True
                or spec["autorizacao_agregados"] is not True or spec["precos_validos"] is not True):
            raise ValueError(f"Fonte inválida ou em quarentena em {cls}")
        inputs[cls] = rows
        stamp[cls] = digest(rows)
    ctx = calendar(manifest)
    for cls, rows in inputs.items():
        validate_receipts(manifest, rows)
        for row in rows:
            if row["motivo"] or not all(numeric(row[k]) for k in ("valor", "qualidade", "solidez", "dy")):
                continue
            validate_documents(row, cls, day)
            trading(row, cls, ctx)
            distributions(row, cls, ctx)
        collection[cls] = screen(rows, cls, day, live=True)
    return append(directory, day, collection)

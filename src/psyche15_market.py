"""Reconciliação de extratos normalizados antes de aceitar uma observação V2.

Os recibos preservam a evidência que um adaptador terá de produzir. Conferir o
extrato não certifica, por si, a cobertura, autorização ou autenticidade da fonte.
"""
from calendar import monthrange
from datetime import date, datetime, timedelta
import math
import re
from zoneinfo import ZoneInfo

from src.psyche15 import digest, numeric

BR = ZoneInfo("America/Sao_Paulo")


def instant(value):
    t = datetime.fromisoformat(value)
    if t.tzinfo is None:
        raise ValueError("Instante sem fuso horário")
    return t.astimezone(BR)


def positive(number):
    return numeric(number) and number > 0


def agree(number, expected):
    if not numeric(number) or not math.isclose(number, expected, rel_tol=1e-9, abs_tol=0):
        raise ValueError("Valor divergente do extrato de mercado")


def valid_isin(code):
    if not isinstance(code, str) or not re.fullmatch(r"BR[A-Z0-9]{9}[0-9]", code):
        return False
    digits = "".join(str(int(c, 36)) for c in code)
    return sum(sum(map(int, str(int(c) * (1 + i % 2))))
               for i, c in enumerate(reversed(digits))) % 10 == 0


def check_origin(item):
    if (not item.get("fonte") or not re.fullmatch("[a-f0-9]{64}", str(item.get("sha256_original")))
            or item["sha256_original"] == "0" * 64):
        raise ValueError("Extrato sem origem ou hash do original")


def calendar(manifest):
    day = date.fromisoformat(manifest["data"])
    session = date.fromisoformat(manifest["ultimo_pregao"])
    cutoff = instant(manifest["instante"])
    cal = manifest["calendario"]
    check_origin(cal)
    early = day.replace(year=day.year-1, day=min(day.day, monthrange(day.year-1, day.month)[1]))
    closes = [instant(s) for s in cal["fechamentos"]]
    dates = [t.date() for t in closes]
    if (digest(cal) != manifest["sha256_calendario"] or cutoff.date() != day
            or not dates or dates != sorted(set(dates)) or dates[-1] != session
            or date.fromisoformat(cal["inicio"]) > early or cal["fim"] != str(day-timedelta(days=1))
            or cal["completo"] is not True or dates[0] < date.fromisoformat(cal["inicio"])
            or not closes[-1] <= instant(cal["consulta"]) <= cutoff
            or any(not 0 < (b-a).days <= 7 for a, b in zip(
                [date.fromisoformat(cal["inicio"])-timedelta(days=1), *dates], [*dates, day]))):
        raise ValueError("Calendário incompleto ou divergente do sinal")
    return session, early, closes[-1], cutoff, set(dates)


def trading(row, cls, ctx):
    session, _, close, cutoff, dates = ctx
    market = row["mercado"]
    check_origin(market)
    if (not valid_isin(row["isin"]) or row["pregao"] != str(session)
            or digest(market) != row["sha256_mercado"] or market["moeda"] != "BRL"
            or not close <= instant(market["consulta"]) <= cutoff
            or any(row[k] != market[k] for k in ("id", "isin", "ticker"))
            or market["vinculo_conferido"] is not True):
        raise ValueError("Instrumento, moeda ou fechamento sem prova")
    n = session.month-2
    y, m = session.year + (n-1)//12, (n-1)%12 + 1
    start = (date(y, m, min(session.day, monthrange(y, m)[1])) if cls == "acoes"
             else session - timedelta(days=120))
    expected = sorted(s for s in dates if start < s <= session)
    records = market["sessoes"]
    if [v["data"] for v in records] != list(map(str, expected)):
        raise ValueError("Janela de liquidez incompleta ou duplicada")
    amounts = []
    for v in records:
        if type(v["negocios"]) is not int or v["negocios"] < 0:
            raise ValueError("Número de negócios inválido")
        if not v["negocios"]:
            if v["preco"] is not None or v["financeiro"] != 0 or v.get("sem_negocio") is not True:
                raise ValueError("Ausência de negócio sem evidência")
            continue
        if not positive(v["financeiro"]) or not positive(v["preco"]):
            raise ValueError("Preço unitário ou volume inválido")
        amounts.append(v["financeiro"])
    if (type(row["negocios"]) is not int or row["negocios"] <= 0
            or row["negocios"] != records[-1]["negocios"]):
        raise ValueError("Fechamento sem negócios")
    agree(row["preco"], records[-1]["preco"])
    # Mesma média dos dias com negócios do painel B3. Nunca omitir pregão sem evidência.
    agree(row["liquidez"], math.fsum(amounts)/len(amounts))


def distributions(row, cls, ctx):
    """Versões em ordem de divulgação por direito/parcela canônica, sem somar revisões."""
    session, early, close, cutoff, dates = ctx
    receipt = row["consulta_eventos"]
    events = row["eventos"]
    observed = instant(receipt["consulta"])
    check_origin(receipt)
    if (not close <= observed <= cutoff or not isinstance(events, list)
            or receipt["quantidade"] != len(events) or receipt["sha256"] != digest(events)
            or receipt["ajustes_completos"] is not True or receipt["zero_verificado"] is not (row["dy"] == 0)
            or date.fromisoformat(receipt["inicio"]) > early or receipt["fim"] != str(session)):
        raise ValueError("Consulta fora do período ou extrato de eventos divergente")
    rights = {}
    for e in events:
        check_origin(e)
        known, released = instant(e["captura"]), instant(e["publicacao"])
        record = date.fromisoformat(e["data_com"])
        key = e["direito"]
        versions = rights.setdefault(key, [])
        if (not isinstance(key, str) or not key.strip() or not released <= known <= observed
                or released.date() >= cutoff.date() or not early <= record <= session or record not in dates
                or any(e[k] != row[k] for k in ("id", "isin", "ticker"))
                or type(e["versao"]) is not int or e["versao"] != len(versions)+1
                or (versions and released <= instant(versions[-1]["publicacao"]))
                or e["status"] not in ("ativo", "cancelado") or not e.get("protocolo")):
            raise ValueError("Versão, data, histórico ou identidade de evento inconsistente")
        versions.append(e)
    cash, changes = [], []
    ordinary = {"dividendo", "jcp"} if cls == "acoes" else {"rendimento"}
    for versions in rights.values():
        e = versions[-1]
        if e["status"] == "cancelado":
            continue
        record = date.fromisoformat(e["data_com"])
        if e["tipo"] in {"desdobramento", "grupamento", "bonificacao"}:
            old, new = e["antes"], e["depois"]
            if (not positive(old) or not positive(new) or old == new
                    or (e["tipo"] == "grupamento") != (new < old)):
                raise ValueError("Mudança de unidade inválida")
            changes.append((record, new/old))
        elif e["tipo"] in ordinary | {"amortizacao", "extraordinario", "devolucao_capital"}:
            if not positive(e["valor_bruto"]) or date.fromisoformat(e["pagamento"]) < record:
                raise ValueError("Parcela inválida")
            if e["tipo"] in ordinary:
                cash.append((record, e["valor_bruto"]))
        else:
            raise ValueError("Natureza de evento sem conciliação")

    def factor(since):
        return math.prod(f for d, f in changes if since <= d < session)

    reference = date.fromisoformat(row["referencia"])
    if not early <= reference <= session:
        raise ValueError("Competência fora do histórico de ajustes")
    multiple = factor(reference)
    if cls == "acoes":
        if not positive(row["acoes_declaradas"]) or row["escala"] not in (1, 1000) or type(row["escala"]) is not int:
            raise ValueError("Escala do capital não verificada")
        agree(row["fator_acoes"], multiple)
        agree(row["tamanho"], row["preco"]*row["acoes_declaradas"]*row["escala"]*multiple)
    else:
        agree(row["fator_vpa"], multiple)
    gross = math.fsum(amount/factor(record) for record, amount in cash)
    if ((gross == 0) != (row["origem_dy"] == "zero_confirmado")
            or (gross == 0) != (row["dy"] == 0) or (gross == 0) != (row["proventos_12m"] == 0)):
        raise ValueError("Sinal do DY inconsistente com a evidência de distribuição")
    agree(row["proventos_12m"], gross)
    agree(row["dy"], gross/row["preco"])

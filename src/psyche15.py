"""Método v2. Um universo por data e classe. Sem dependências de rede ou ML."""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
import math
from pathlib import Path
import re

LIMIT = 15
KEYS = ("valor", "qualidade", "solidez", "dy")
# Maior é melhor em +1. Valores percentuais são frações.
DIRECTION = {"acoes": (1, 1, -1, 1), "fiis": (-1, 1, -1, 1)}
FLOORS = {"acoes": (500000, 200000000), "fiis": (100000, 50000000)}
VERSION = "PSYCHE_15_V2"
TRIAL = "SIMULACAO_RETROSPECTIVA"
LIVE = "COLETA_V2"
FIRST = "2022-01-03"
REQUIRED = {"id", "data", "ticker", "isin", "preco", "liquidez", "tamanho",
            "motivo", "origem_dy", "referencia", "entrega", "versao", *KEYS}
TICKER = re.compile(r"[A-Z][A-Z0-9]{3,11}")


def digest(obj):
    return sha256(json.dumps(obj, ensure_ascii=False, sort_keys=True,
                             allow_nan=False, separators=(",", ":")).encode()).hexdigest()


def fingerprint():
    return sha256(Path(__file__).read_text(encoding="utf8").encode()).hexdigest()


def numeric(v):
    return type(v) in (int, float) and math.isfinite(v)


def quantile(ascending, p):
    """Interpolação linear no índice (n-1) p, inclusive em amostras pequenas."""
    pos = (len(ascending) - 1) * p
    lo = int(pos)
    if pos == lo:
        return ascending[lo]
    return ascending[lo] + (pos - lo) * (ascending[lo + 1] - ascending[lo])


def midranks(values, sign):
    # Dobra as posições para manter desempate exato na soma antes de dividir.
    ordered = sorted(values, reverse=sign < 0)
    ranks = {}
    for i, v in enumerate(ordered, start=1):
        ranks[v] = (ranks.get(v, (i, i))[0], i)
    return {v: first + last for v, (first, last) in ranks.items()}


def check_evidence(r, cls, day):
    """Concilia cada observação integral com as rubricas arquivadas pelo fornecedor."""
    if (not re.fullmatch(r"[0-9]{14}", r["id"]) or not r["origem_dy"]
            or not r["versao"] or not r["referencia"] or not r["entrega"]
            or not date.fromisoformat(r["referencia"]) <= date.fromisoformat(r["entrega"]) < date.fromisoformat(day)):
        raise ValueError("Origem ou entrega não comprovada antes do sinal")
    if (not r.get("pregao") or not date.fromisoformat(r["pregao"]) < date.fromisoformat(day)
            or not r.get("vigente_ate") or date.fromisoformat(r["vigente_ate"]) < date.fromisoformat(day)
            or not re.fullmatch("[a-f0-9]{64}", str(r.get("sha256_documento")))
            or not re.fullmatch("[a-f0-9]{64}", str(r.get("sha256_eventos")))
            or r.get("eventos_conferidos") is not True or r.get("negocios", 0) <= 0):
        raise ValueError("Evidência incompleta de negociação, eventos ou vigência")
    def number(key, positive=False):
        v = r.get(key)
        if not numeric(v) or (positive and v <= 0):
            raise ValueError("Rubrica ausente ou inválida em " + key)
        return v

    price = number("preco", True)
    pl = number("pl", True)
    if cls == "acoes":
        if r.get("grupo") != "nao_financeira":
            raise ValueError("Grupo sem equivalência validada")
        ebit, debt = number("ebit"), number("dl")
        ev = number("tamanho", True) + debt
        if ev <= 0:
            raise ValueError("EV inválido")
        factors = [ebit / ev, ebit / number("capital_investido", True), debt / pl]
    else:
        if (r.get("grupo") != "fii" or r["tamanho"] != pl or r.get("trimestres_consecutivos") != 4
                or r.get("caixa_reconciliado") is not True or not r.get("entrega_tri")
                or date.fromisoformat(r["entrega_tri"]) >= date.fromisoformat(day)):
            raise ValueError("Informe mensal ou trimestral sem conciliação")
        asset = number("ativo", True)
        factors = [price * number("fator_vpa", True) / number("vpa", True),
                   number("caixa_4t") / pl, (asset - pl) / asset]
    cash = number("proventos_12m")
    if cash < 0 or (cash == 0 and r["origem_dy"] != "zero_confirmado"):
        raise ValueError("DY sem confirmação")
    factors.append(cash / price)
    if not all(math.isclose(r[k], v, rel_tol=1e-9, abs_tol=1e-12) for k, v in zip(KEYS, factors)):
        raise ValueError("Fator não reconciliado com os valores primários")


def validate_input(rows, cls, day, *, live):
    if cls not in DIRECTION or date.fromisoformat(day).isoformat() != day or day < FIRST:
        raise ValueError("Universo ou data inválida")
    if not rows or any(not REQUIRED.issubset(r) or r["data"] != day for r in rows):
        raise ValueError(f"Fonte vazia, incompleta ou fora do corte em {cls}")
    for key in (*KEYS, "preco", "liquidez", "tamanho"):
        if any(r[key] is not None and not numeric(r[key]) for r in rows):
            raise ValueError(f"Unidade ou número inválido em {key}")
        if live and not any(numeric(r[key]) for r in rows):
            raise ValueError(f"Fonte integralmente ausente em {key}")
    if live:
        for r in rows:
            if not r["motivo"] and all(numeric(r[k]) for k in KEYS):
                check_evidence(r, cls, day)
        if not any(identified(r) and not r["motivo"] and all(numeric(r[k]) for k in KEYS)
                   and numeric(r["liquidez"]) and r["liquidez"] > 0 for r in rows):
            raise ValueError("Fonte sem nenhuma observação integral comprovada")


def identified(row):
    return (isinstance(row["id"], str) and bool(row["id"].strip())
            and isinstance(row["isin"], str) and bool(re.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", row["isin"]))
            and isinstance(row["ticker"], str) and bool(TICKER.fullmatch(row["ticker"])))


def screen(rows, cls, day, *, live=False, trace=None):
    """Nunca retorna insumos individuais. trace é para auditoria privada pré e pós-filtro."""
    validate_input(rows, cls, day, live=live)
    directions = dict(zip(KEYS, DIRECTION[cls]))
    floors = FLOORS[cls]
    counts = {k: sum(numeric(r[k]) for r in rows) for k in KEYS}
    counts["simultanea"] = sum(all(numeric(r[k]) for k in KEYS) for r in rows)
    counts["dy_zero"] = sum(r["dy"] == 0 for r in rows)
    counts["dy_positivo"] = sum(numeric(r["dy"]) and r["dy"] > 0 for r in rows)
    funnel = {"candidatos": len(rows)}
    discarded = Counter()
    statuses = [{} for _ in rows]
    pool = list(range(len(rows)))

    def stage(name, accepts):
        for i in pool:
            if not accepts(rows[i]):
                why = rows[i]["motivo"] if name == "validos" and rows[i]["motivo"] else name
                statuses[i]["exclusao"] = why
                discarded[why] += 1
        pool[:] = [i for i in pool if not statuses[i]]
        funnel[name] = len(pool)

    stage("identificados", identified)
    stage("negociados", lambda r: numeric(r["preco"]) and r["preco"] > 0)
    stage("liquidez", lambda r: numeric(r["liquidez"]) and r["liquidez"] > floors[0])
    stage("porte", lambda r: numeric(r["tamanho"]) and r["tamanho"] > floors[1])
    stage("validos", lambda r: not r["motivo"] and all(numeric(r[k]) for k in KEYS)
          and (cls != "fiis" or (r["valor"] > 0 and 0 <= r["solidez"] < 1)))
    stage("dy_positivo", lambda r: r["dy"] > 0 and bool(r["origem_dy"]))
    # Rejeita vínculos contraditórios. Não escolhe um emissor por ordem do arquivo.
    for field in ("ticker", "isin"):
        repeated = {k for k, n in Counter(rows[i][field] for i in pool).items() if n > 1}
        stage("unico_" + field, lambda r: r[field] not in repeated)
    pool.sort(key=lambda i: (-rows[i]["liquidez"], rows[i]["ticker"], rows[i]["isin"]))
    best = {}
    for i in pool:
        best.setdefault(rows[i]["id"], i)
    winners = {rows[i]["isin"] for i in best.values()}
    stage("base", lambda r: r["isin"] in winners)
    n = len(pool)
    statistics = {}
    ranks = {}
    for key, sign in directions.items():
        values = sorted(rows[i][key] for i in pool)
        thresholds = [quantile(values, q) if n else None for q in (.25, .5, .75)]
        limit = thresholds[0 if sign > 0 else 2]
        ranks[key] = midranks(values, sign)
        statistics[key] = dict(quartis=thresholds, corte=limit, percentil=25 if sign > 0 else 75,
                               removidos=sum(sign * (v-limit) < 0 for v in values),
                               empates=sum(v == limit for v in values))
    approved = []
    for i in pool:
        row = rows[i]
        failed = [k for k, sign in directions.items() if sign*(row[k]-statistics[k]["corte"]) < 0]
        statuses[i]["falhou"] = failed
        if failed:
            continue
        positions = [ranks[k][row[k]] for k in KEYS]
        total = sum(positions)
        statuses[i]["percentis"] = [p * 50/n for p in positions]
        statuses[i]["score"] = total * 12.5/n
        approved.append((-total, row["ticker"], i))
    approved.sort()
    top = []
    for pos, (_, ticker, i) in enumerate(approved, 1):
        statuses[i]["posicao"] = pos
        if pos <= LIMIT:
            # Só resultados derivados. Nunca valores individuais da base de mercado.
            top.append(dict(ticker=ticker, score=round(statuses[i]["score"], 8),
                            percentis=[round(v, 8) for v in statuses[i]["percentis"]]))
    funnel.update(aprovados=len(approved), selecionados=len(top))
    if trace is not None:
        trace.extend(dict(**r, diagnostico=a) for r, a in zip(rows, statuses))
    return dict(funil=funnel, completude=counts, exclusoes=dict(discarded), fatores=statistics,
                corte15=top[-1]["score"] if len(top) == LIMIT else None, top=top)


def validate_result(row, cls):
    if (set(row) != {"funil", "completude", "exclusoes", "fatores", "corte15", "top"}
            or set(row["fatores"]) != set(KEYS)
            or set(row["completude"]) != {*KEYS, "simultanea", "dy_zero", "dy_positivo"}
            or any(type(n) is not int or n < 0 for n in row["exclusoes"].values())):
        raise ValueError("Campos inconsistentes na seleção")
    funnel = row["funil"]
    keys = ("candidatos", "identificados", "negociados", "liquidez", "porte", "validos",
            "dy_positivo", "unico_ticker", "unico_isin", "base", "aprovados", "selecionados")
    values = [funnel[k] for k in keys]
    if (set(funnel) != set(keys) or any(type(n) is not int or n < 0 for n in values)
            or not values[0] or values != sorted(values, reverse=True)):
        raise ValueError("Funil v2 inválido")
    counts = row["completude"]
    if (any(type(n) is not int or not 0 <= n <= values[0] for n in counts.values())
            or counts["simultanea"] > min(counts[k] for k in KEYS)
            or counts["simultanea"] < funnel["validos"]
            or counts["dy_positivo"] + counts["dy_zero"] > counts["dy"]
            or counts["dy_positivo"] < funnel["dy_positivo"]
            or sum(row["exclusoes"].values()) != values[0]-funnel["base"]):
        raise ValueError("Completude inconsistente")
    for key, sign in zip(KEYS, DIRECTION[cls]):
        f = row["fatores"][key]
        q = f["quartis"]
        if (set(f) != {"corte", "quartis", "percentil", "removidos", "empates"}
                or any(type(f[k]) is not int or not 0 <= f[k] <= funnel["base"]
                       for k in ("removidos", "empates"))
                or len(q) != 3 or (not funnel["base"] and q != [None]*3)
                or (funnel["base"] and (not all(map(numeric, q)) or q != sorted(q)))
                or f["percentil"] != (25 if sign > 0 else 75)
                or f["corte"] != q[0 if sign > 0 else 2]
                or not 0 <= f["removidos"] <= funnel["base"]-funnel["aprovados"]):
            raise ValueError(f"Corte incompatível em {key}")
    top = row["top"]
    if (len(top) != min(LIMIT, funnel["aprovados"]) or len(top) != funnel["selecionados"]
            or len({r["ticker"] for r in top}) != len(top)
            or top != sorted(top, key=lambda t: (-t["score"], t["ticker"]))
            or row["corte15"] != (top[-1]["score"] if len(top) == LIMIT else None)):
        raise ValueError("Seleção Top 15 incompatível")
    for r in top:
        p = r["percentis"]
        if (set(r) != {"ticker", "percentis", "score"} or not TICKER.fullmatch(r["ticker"])
                or not numeric(r["score"]) or len(p) != 4 or not all(numeric(v) and 0 <= v <= 100 for v in p)
                or abs(r["score"]-math.fsum(p)/4) > 1.1e-8):
            raise ValueError("Score inválido")

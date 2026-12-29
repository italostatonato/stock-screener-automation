"""Validação local de extratos CVM normalizados em reais, antes da seleção V2.

O hash vincula as rubricas recebidas. A autenticidade do protocolo e a captura
do original permanecem responsabilidades da fonte e do arquivo privado.
"""
from calendar import monthrange
from datetime import date, timedelta
from math import isclose
import re

from src.psyche15 import digest, numeric


BASE = {"formulario", "protocolo", "id", "referencia", "entrega", "versao", "moeda"}
FLOW = {"3.03", "3.04.01", "3.04.02"}
BALANCE = {"1", "1.01.01", "1.01.02", "2.01.02", "2.01.04", "2.02.01", "2.03"}
# Nomes do resultado financeiro, sem o sufixo comum _Financeiro.
GROUPS = (
    ("Resultado_Liquido_Renda_Investimento",
     ("Receita_Aluguel_Investimento", "Despesa_Manutencao_Investimento"),
     ("Receita_Venda_Investimento", "Custo_Investimento", "Ajuste_Justo_Investimento",
      "Outras_Receitas_Despesas_Investimento")),
    ("Resultado_Liquido_TVM", ("Receita_Juros_TVM",),
     ("Resultado_Venda_TVM", "Ajuste_Justo_TVM", "Outras_Receitas_Despesas_TVM")),
    ("Resultado_Liquido_Recurso_Liquidez", ("Receita_Juros_Aplicacao",),
     ("Resultado_Venda_Aplicacao", "Ajuste_Justo_Aplicacao", "Outras_Receitas_Despesas_Aplicacao")),
)
TOTALS = {"Resultado_Liquido_Estoque", "Resultado_Liquido_Total", "Resultado_Liquido_Derivativos",
          "Total_Receitas_Despesas", "Resultado_Trimestral_Liquido"}
LINES = TOTALS | {name for total, included, excluded in GROUPS for name in (total, *included, *excluded)}


def require(ok):
    if not ok:
        raise ValueError("Extrato contábil sem conciliação de campos, período ou protocolo")


def iso(value):
    parsed = date.fromisoformat(value)
    require(parsed.isoformat() == value)
    return parsed


def month_end(ref, shift=0):
    year, month = divmod(ref.year * 12 + ref.month - 1 + shift, 12)
    return date(year, month + 1, monthrange(year, month + 1)[1])


def expires(ref, monthly=False, stock=False):
    """Último sinal admissível pela véspera civil, sem antecipar pregão."""
    nxt = month_end(ref, 1 if monthly else 3)
    if stock and nxt.month == 12:
        return month_end(nxt, 3)
    return nxt + timedelta(days=15 if monthly else 45)


def close(actual, expected):
    require(numeric(actual) and numeric(expected) and isclose(actual, expected, rel_tol=0, abs_tol=.010001))


def header(doc, row, day, form, ref, fields):
    require(isinstance(doc, dict) and set(doc) == BASE | fields)
    require(doc["formulario"] == form and doc["moeda"] == "BRL" and doc["id"] == row["id"])
    require(type(doc["versao"]) is int and doc["versao"] >= 1)
    require(isinstance(doc["protocolo"], str) and re.fullmatch(r"[1-9][0-9]{0,19}", doc["protocolo"]))
    require(iso(doc["referencia"]) == ref <= iso(doc["entrega"]) < day)


def flow(data, ref):
    require(isinstance(data, dict) and set(data) == FLOW | {"inicio", "fim"})
    require(iso(data["inicio"]) == date(ref.year, 1, 1) and iso(data["fim"]) == ref)
    require(all(numeric(data[k]) for k in FLOW))
    return data["3.03"] + data["3.04.01"] + data["3.04.02"]


def stocks(row, docs, day, ref):
    require(ref == month_end(ref) and ref.month % 3 == 0)
    annual = ref.month == 12
    require(len(docs) == (1 if annual else 2))
    balance_fields = {"balanco", "QT_ACAO_TOTAL_CAP_INTEGR"}
    first = ref if annual else date(ref.year - 1, 12, 31)
    header(docs[0], row, day, "DFP", first, {"escopo", "dre"} | (balance_fields if annual else set()))
    ebit = flow(docs[0]["dre"], first)
    last = docs[-1]
    if not annual:
        header(last, row, day, "ITR", ref, {"escopo", "dre", "comparativo"} | balance_fields)
        ebit += flow(last["dre"], ref) - flow(last["comparativo"], month_end(ref, -12))
    require(last["escopo"] in ("con", "ind") and last["escopo"] == docs[0]["escopo"])
    consolidated = last["escopo"] == "con"
    b = last["balanco"]
    require(isinstance(b, dict) and set(b) == BALANCE | ({"2.03.09"} if consolidated else set()))
    require(all(numeric(v) for v in b.values()))
    shares = last["QT_ACAO_TOTAL_CAP_INTEGR"]
    require(numeric(shares) and shares > 0 and shares == int(shares)
            and numeric(row["acoes_declaradas"]) and row["acoes_declaradas"] == shares)
    available = b["1.01.01"] + b["1.01.02"]
    close(row["ebit"], ebit)
    close(row["pl"], b["2.03"] - (b["2.03.09"] if consolidated else 0))
    close(row["dl"], b["2.01.04"] + b["2.02.01"] - available)
    close(row["capital_investido"], b["1"] - b["2.01.02"] - available)
    return last, expires(ref, stock=True)


def cash(lines):
    """Mesma ponte de caixa trimestral da pesquisa, sem dependência de pandas."""
    require(isinstance(lines, dict) and set(lines) == LINES)
    require(all(v is None or numeric(v) for v in lines.values()))
    investments = lines["Resultado_Liquido_Estoque"] + lines[GROUPS[0][0]] + lines[GROUPS[1][0]]
    close(lines["Resultado_Liquido_Total"], investments)
    recurring = lines["Total_Receitas_Despesas"]
    before_derivatives = investments + lines[GROUPS[2][0]] + recurring
    derivatives = lines["Resultado_Liquido_Derivativos"]
    if derivatives is None:
        close(lines["Resultado_Trimestral_Liquido"], before_derivatives)
    else:
        close(lines["Resultado_Trimestral_Liquido"], before_derivatives + derivatives)
    for key, included, excluded in GROUPS:
        left = all(lines[k] is not None for k in included)
        right = all(lines[k] is not None for k in excluded)
        require(left or right)
        if left:
            amount = sum(lines[k] for k in included)
            if right:
                close(lines[key], amount + sum(lines[k] for k in excluded))
        else:
            amount = lines[key] - sum(lines[k] for k in excluded)
        recurring += amount
    return recurring


def funds(row, docs, day, ref):
    require(len(docs) == 5 and ref == month_end(ref))
    monthly = docs[0]
    header(monthly, row, day, "INF_MENSAL_FII", ref,
           {"isin", "Valor_Ativo", "Patrimonio_Liquido", "Valor_Patrimonial_Cotas"})
    require(all(doc["isin"] == row["isin"] for doc in docs))
    close(row["ativo"], monthly["Valor_Ativo"])
    close(row["pl"], monthly["Patrimonio_Liquido"])
    require(row["ativo"] >= row["pl"] > 0 and numeric(monthly["Valor_Patrimonial_Cotas"])
            and row["vpa"] == monthly["Valor_Patrimonial_Cotas"] and row["vpa"] > 0)
    end = iso(docs[-1]["referencia"])
    require(end.month % 3 == 0 and end == month_end(end))
    total = 0.
    for index, doc in enumerate(docs[1:]):
        period = month_end(end, 3 * (index - 3))
        header(doc, row, day, "INF_TRIMESTRAL_FII", period, {"isin", "inicio", "financeiro"})
        require(iso(doc["inicio"]) == month_end(period, -3) + timedelta(days=1))
        total += cash(doc["financeiro"])
    close(row["caixa_4t"], total)
    require(row["entrega_tri"] == max(doc["entrega"] for doc in docs[1:]))
    return monthly, min(expires(ref, monthly=True), expires(end))


def validate_documents(row, cls, day):
    """Extratos ordenados de DFP/ITR ou mensal e quatro trimestres em ordem crescente."""
    try:
        docs = row["documentos"]
        require(cls in ("acoes", "fiis") and row["data"] == day and isinstance(docs, list))
        require(row["sha256_documento"] == digest(docs))
        require(re.fullmatch(r"[0-9]{14}", row["id"]) and type(row["versao"]) is int)
        signal, ref = iso(day), iso(row["referencia"])
        check = stocks if cls == "acoes" else funds
        primary, until = check(row, docs, signal, ref)
        require(len(set(d["protocolo"] for d in docs)) == len(docs))
        require(primary["entrega"] == row["entrega"] and primary["versao"] == row["versao"])
        require(signal <= iso(row["vigente_ate"]) <= until)
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("Documentação contábil V2 inválida ou vencida") from exc

"""Extratos inteiramente fictícios das duas competências usadas pela integração."""
from copy import deepcopy

import pytest

from src.psyche15 import digest
from src.psyche15_documents import LINES, validate_documents


def documents(row, cls):
    """Atualiza em lugar uma linha da fixture inputs, sem gerar arquivos."""
    def doc(form, protocol, ref, delivery, **values):
        return dict(formulario=form, protocolo=str(protocol), id=row["id"], referencia=ref,
                    entrega=delivery, versao=1, moeda="BRL", **values)

    def dre(year, end, amount):
        return {"inicio": f"{year}-01-01", "fim": f"{year}-{end}", "3.03": amount + 50000000,
                "3.04.01": -20000000, "3.04.02": -30000000}

    if cls == "acoes":
        shares = row.setdefault("acoes_declaradas", 40000000)
        balance = {"1": 2700000000, "1.01.01": 50000000, "1.01.02": 50000000,
                   "2.01.02": 100000000, "2.01.04": 50000000, "2.02.01": 150000000,
                   "2.03": 550000000, "2.03.09": 50000000}
        docs = [
            doc("DFP", 1001, "2025-12-31", "2026-03-20", escopo="con", dre=dre(2025, "12-31", 480000000)),
            doc("ITR", 1002, "2026-09-30", "2026-11-10", escopo="con", dre=dre(2026, "09-30", 380000000),
                comparativo=dre(2025, "09-30", 360000000), balanco=balance, QT_ACAO_TOTAL_CAP_INTEGR=shares),
        ]
        primary = docs[1]
        row["vigente_ate"] = "2027-03-31"
    else:
        primary = doc("INF_MENSAL_FII", 2001, "2026-11-30", "2026-12-10", isin=row["isin"],
                      Valor_Ativo=500000000, Patrimonio_Liquido=400000000, Valor_Patrimonial_Cotas=10)
        docs = [primary]
        quarters = [
            ("2025-10-01", "2025-12-31", "2026-02-10"),
            ("2026-01-01", "2026-03-31", "2026-05-10"),
            ("2026-04-01", "2026-06-30", "2026-08-10"),
            ("2026-07-01", "2026-09-30", "2026-11-10"),
        ]
        for n, (start, ref, delivery) in enumerate(quarters, 2002):
            values = dict.fromkeys(LINES, 0)
            values.update(Receita_Aluguel_Investimento=12000000, Despesa_Manutencao_Investimento=-1000000,
                          Receita_Venda_Investimento=3000000, Resultado_Liquido_Renda_Investimento=14000000,
                          Receita_Juros_TVM=10000000, Resultado_Liquido_TVM=10000000,
                          Resultado_Liquido_Total=24000000, Total_Receitas_Despesas=-1000000,
                          Resultado_Trimestral_Liquido=23000000)
            docs.append(doc("INF_TRIMESTRAL_FII", n, ref, delivery, isin=row["isin"],
                            inicio=start, financeiro=values))
        row.update(entrega_tri="2026-11-10", vigente_ate="2027-01-15")
    row.update(referencia=primary["referencia"], entrega=primary["entrega"], versao=primary["versao"],
               documentos=docs, sha256_documento=digest(docs))


DAY = "2026-12-28"


def sample(cls, day=DAY):
    row = dict(data=day, id="00000000000001", isin="BRTEST000001", pl=500000000, dl=100000000,
               ebit=500000000, capital_investido=2500000000)
    if cls == "fiis":
        row.update(pl=400000000, ativo=500000000, vpa=10, caixa_4t=80000000)
    documents(row, cls)
    return row


@pytest.mark.parametrize("cls", ["acoes", "fiis"])
@pytest.mark.parametrize("day", [DAY, "2027-01-04", "2027-01-11"])
def test_document_bundle_and_hash(cls, day):
    row = sample(cls, day)
    validate_documents(row, cls, day)
    row["documentos"][0]["protocolo"] = "9999"
    with pytest.raises(ValueError):
        validate_documents(row, cls, day)


@pytest.mark.parametrize("cls", ["acoes", "fiis"])
@pytest.mark.parametrize("change", [
    {"versao": -1}, {"versao": True}, {"protocolo": ""}, {"protocolo": "0"},
    {"moeda": "USD"}, {"formulario": "cadastro"}, {"id": "00000000000002"},
    {"entrega": DAY}, {"entrega": "2000-01-01"}, {"referencia": "2025-06-30"},
])
def test_header_must_agree_even_if_rehashed(cls, change):
    row = sample(cls)
    row["documentos"][-1].update(change)
    row["sha256_documento"] = digest(row["documentos"])
    with pytest.raises(ValueError):
        validate_documents(row, cls, DAY)


@pytest.mark.parametrize("cls,key", [
    ("fiis", "ativo"), ("fiis", "caixa_4t"), ("fiis", "vpa"), ("fiis", "pl"),
    ("acoes", "pl"), ("acoes", "dl"), ("acoes", "capital_investido"),
    ("acoes", "acoes_declaradas"), ("acoes", "ebit"),
])
def test_used_values_must_reconcile(cls, key):
    row = sample(cls)
    row[key] += 1
    with pytest.raises(ValueError):
        validate_documents(row, cls, DAY)


def test_missing_and_repeated_quarters_and_wrong_instrument():
    row = sample("fiis")
    docs = row["documentos"]
    for wrong in [docs[:-1], docs[:2] + docs[3:], docs[:2] + [docs[1]] + docs[3:],
                  docs[:-1] + [dict(docs[-1], isin="BRTEST000002")],
                  docs[:-1] + [dict(docs[-1], protocolo=docs[0]["protocolo"])]]:
        with pytest.raises(ValueError):
            validate_documents(dict(row, documentos=wrong, sha256_documento=digest(wrong)), "fiis", DAY)
    with pytest.raises(ValueError):
        validate_documents(dict(row, entrega_tri="2000-01-01"), "fiis", DAY)


def test_homologous_period_scope_and_balance():
    for field, value in [("escopo", "ind"), ("comparativo", {"inicio": "2025-07-01"}),
                         ("balanco", {"2.03.09": None})]:
        row = sample("acoes")
        last = row["documentos"][-1]
        if isinstance(value, dict):
            last[field].update(value)
        else:
            last[field] = value
        row["sha256_documento"] = digest(row["documentos"])
        with pytest.raises(ValueError):
            validate_documents(row, "acoes", DAY)


def test_annual_branch_no_itr_required():
    day = "2027-04-05"
    row = sample("acoes", day)
    doc = deepcopy(row["documentos"][-1])
    doc.pop("comparativo")
    doc.update(formulario="DFP", referencia="2026-12-31", entrega="2027-03-15")
    doc["dre"].update({"fim": "2026-12-31", "3.03": 550000000})
    row.update(documentos=[doc], sha256_documento=digest([doc]), referencia=doc["referencia"],
               entrega=doc["entrega"], vigente_ate="2027-05-15")
    validate_documents(row, "acoes", day)


@pytest.mark.parametrize("cls,day", [("fiis", "2027-01-16"), ("acoes", "2027-04-01")])
def test_inventing_validity_cannot_restore_expired_reports(cls, day):
    row = sample(cls, day)
    row["vigente_ate"] = day
    with pytest.raises(ValueError):
        validate_documents(row, cls, day)


def test_cash_by_difference_requires_complete_exclusions():
    row = sample("fiis")
    lines = row["documentos"][2]["financeiro"]
    lines["Receita_Aluguel_Investimento"] = None
    row["sha256_documento"] = digest(row["documentos"])
    validate_documents(row, "fiis", DAY)
    lines["Receita_Venda_Investimento"] = None
    row["sha256_documento"] = digest(row["documentos"])
    with pytest.raises(ValueError):
        validate_documents(row, "fiis", DAY)

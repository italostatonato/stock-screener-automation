import math

import numpy as np
import pandas as pd
import pytest

from research.radar import psyche_fiis as f


def ledger():
    row = dict.fromkeys(f.LINES, 0.)
    row.update(Receita_Aluguel_Investimento=122., Despesa_Manutencao_Investimento=-12.,
               Receita_Venda_Investimento=25., Custo_Investimento=-5., Ajuste_Justo_Investimento=10.,
               Resultado_Liquido_Renda_Investimento=140., Resultado_Liquido_Estoque=33.,
               Receita_Juros_TVM=32., Resultado_Venda_TVM=16., Ajuste_Justo_TVM=-8.,
               Resultado_Liquido_TVM=40., Resultado_Liquido_Total=213.,
               Receita_Juros_Aplicacao=5., Resultado_Venda_Aplicacao=3.,
               Resultado_Liquido_Recurso_Liquidez=8., Resultado_Liquido_Derivativos=8.,
               Total_Receitas_Despesas=-24., Resultado_Trimestral_Liquido=205.)
    return row


def test_cash_bridge_uses_signed_financial_income_and_removes_sales_and_mark_to_market():
    row = ledger()
    proxy, direct = f.cash(pd.DataFrame([row, {**row, "Receita_Juros_TVM": None}]))
    assert list(proxy) == [123, 123]
    assert list(direct) == [True, False]


@pytest.mark.parametrize("replacement", [
    {"Receita_Juros_TVM": None, "Resultado_Venda_TVM": None},
    {"Receita_Aluguel_Investimento": 150.},
    {"Total_Receitas_Despesas": None},
    {"Resultado_Liquido_Derivativos": None},
    {"Resultado_Trimestral_Liquido": 180.},
    {"Resultado_Liquido_Total": 190.},
])
def test_unknown_cash_or_mismatch_never_becomes_zero(replacement):
    frame = pd.DataFrame([ledger(), {**ledger(), **replacement}])
    assert pd.isna(f.cash(frame)[0].iat[1])


def test_next_month_end_and_weekend_use_last_completed_session():
    reference = pd.to_datetime(pd.Series(["2025-01-31"] * 2))
    close = pd.to_datetime(pd.Series(["2025-03-14", "2025-03-17"]))
    assert f.stale(reference, close).tolist() == [False, True]
    reference = pd.to_datetime(pd.Series(["2024-09-30"] * 2))
    close = pd.to_datetime(pd.Series(["2025-02-13", "2025-02-14"]))
    assert f.stale(reference, close, True).tolist() == [False, True]


def test_last_four_no_lookahead_no_skipped_quarter_and_no_isin_conflict():
    reports = pd.DataFrame(dict(CNPJ=["1"]*5, ISIN=["A"]*5, Versao=[1, 1, 1, 1, 2],
                                Data_Referencia=pd.to_datetime(["2024-03-31", "2024-06-30", "2024-09-30",
                                                               "2024-12-31", "2024-12-31"]),
                                Data_Entrega=pd.to_datetime(["2024-05-07", "2024-08-07", "2024-11-07",
                                                            "2025-02-04", "2025-02-17"]),
                                caixa=[1., 2., 3., 4., 44.], direto=True))
    days = pd.DataFrame(dict(CNPJ=["1"]*3, ISIN=["A", "A", "B"],
                             Data=pd.to_datetime(["2025-02-17", "2025-02-24", "2025-02-24"]),
                             Pregao=pd.to_datetime(["2025-02-14", "2025-02-21", "2025-02-21"])))
    q = f.history(days, reports)
    assert list(q.caixa_4t.iloc[:2]) == [10., 50.]
    assert q.at[0, "versoes_tri"] == "1,1,1,1"
    assert q.at[1, "versoes_tri"] == "2,1,1,1"
    assert q.at[2, "motivo_tri"] == "isin_trimestral" and pd.isna(q.at[2, "caixa_4t"])
    assert f.history(days, reports.drop(index=1)).caixa_4t.isna().all()
    assert f.history(days, reports.iloc[:3]).motivo_tri.eq("trimestre_vencido").all()


def dist(events):
    return f.regular(events, "2024-02-19", "2025-02-19", "2025-02-18",
                     {"2024-02-19": 10., "2025-02-18": 3.}, "TEST11", "TEST")


def test_dividends_use_exclusive_end_adjust_only_when_ex_and_exclude_capital():
    events = [dict(dataCom=d, tipo="REND", valor=10.) for d in [
        "2024-02-18", "2024-02-19", "2025-02-18", "2025-02-19"]]
    events += [dict(dataCom="2024-09-20", tipo="AMORT", valor=50.),
               dict(dataCom="2024-10-20", tipo="REND", valor=30., extraordinario=True)]
    assert dist(events) == (11., 2, 1, 1, "")
    assert math.isnan(f.factor_between({"2024-03-01": None}, "2024-01-01", "2024-04-01"))


def test_absence_is_unknown_and_duplicates_are_quarantined():
    assert np.isnan(dist([])[0])
    event = dict(dataCom="2025-02-18", tipo="REND", valor=10.)
    for events in [[event, event], [{**event, "aprovado": "2025-02-19"}], [{**event, "tipo": "OUTRO"}]]:
        assert dist(events)[4] == "parcela_incerta"
        assert np.isnan(dist(events)[0])


def test_nchb_split_is_not_a_second_missing_right_and_adjusts_cash_and_vpa():
    trades = pd.DataFrame({"Data": ["2024-01-18", "2024-01-19"], "Ticker": "NCHB11", "ISIN": f.NCHB,
                           "ESPECI": ["CI ER", "CI ERB"], "DISMES": [224, 225],
                           f.fiis.PRICE: [83.01, 9.23]})
    factors = {f.SPLIT: 9.}
    rights, gaps, unknown = f.signals(trades, {"2024-01-19": f.SPLIT}, factors, [])
    assert not (rights or gaps or unknown)
    assert f.factor_between(factors, "2023-12-28", "2024-01-19") == 9
    assert f.factor_between(factors, "2023-12-28", f.SPLIT) == 1
    amount = f.regular([dict(tipo="REND", dataCom="2024-01-08", valor=.795)],
                       "2023-01-22", "2024-01-22", "2024-01-19", factors, "NCHB11", f.NCHB)
    assert amount[0] == pytest.approx(.795 / 9)


def test_reviewed_sales_and_unresolved_nature_are_not_regular_income():
    event = dict(tipo="REND", dataCom="2025-12-12", valor=18.189443574)
    args = ("2025-08-01", "2026-08-01", "2026-07-31", {}, "RDLI11", "BRRDLICTF006")
    result = f.regular([event], *args)
    assert result[3] == 1 and math.isnan(result[0])
    assert f.regular([{**event, "dataCom": "2026-02-13"}], *args)[4] == "parcela_incerta"

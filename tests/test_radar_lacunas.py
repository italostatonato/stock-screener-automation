"""Contratos da auditoria offline, sem baixar cotações ou documentos."""
import numpy as np
import pandas as pd
import pytest

from research.radar import caixa_cvm as caixa, complementos as c, lacunas as l
from research.radar import lacunas_cvm_fii as mensal, zeros_fiis as zeros


def test_dfc_nao_confunde_credito_provisao_e_caixa_de_outros():
    ok, both = caixa.cash_label(pd.Series([
        "Pagamento de dividendos e juros sobre capital próprio",
        "Dividendos pagos", "JCP pagos", "Dividendos recebidos e pagos",
        "Pagamento de juros a não controladores e dividendos",
        "Provisão de pagamento de dividendos e JCP", "Dividendos e JCP a pagar", None]))
    assert ok.tolist() == [True, True, True, False, False, False, False, False]
    assert (ok & both).tolist() == [True] + [False] * 7
    assert caixa.covers_years({2020}, "2020-01-01", "2021-01-01")
    assert not caixa.covers_years({2020}, "2020-03-01", "2021-03-01")


def test_caixa_por_especie_com_conflito_sem_generalizar(monkeypatch):
    monkeypatch.setattr(caixa, "annual", lambda: (
        {("x", "3", "2020-05-01"), ("x", "4", "2021-01-01")},
        [("x", 2020, "DFC_MI_ind", "6.03.01", 1)]))
    rows = pd.DataFrame({"CNPJ_CIA": ["x", "x", "y"], "Ticker": ["TEST3", "TEST4", "BRFS3"],
                         l.DAY: ["2021-01-01"] * 3})
    assert caixa.evidence(rows, l.p.bounds)[0].tolist() == ["conflito", "dfc_zero", "indeterminado"]


def test_creditos_distintos_com_mesma_data_nao_alteram_original():
    cash = [dict(dataCom=day, tipo="JCP", valor=amount, dataPag=None)
            for day, amount in (("2019-08-21", .1184432437), ("2020-08-21", .121398406))
            for _ in range(2)]
    doc = dict(proventos=cash)
    assert len({x["dataPag"] for x in c.crfb(doc)["proventos"]}) == 4
    assert not any(x["dataPag"] for x in cash)
    with pytest.raises(ValueError):
        c.crfb(dict(proventos=cash[:-1]))


def test_documentos_preservam_especie_identidade_e_revisao():
    docs = c.confirmed()
    assert len(docs) == len(c.ENET)
    assert {d["ticker"] for d in docs if d["dataCom"] == "2019-12-09"} == {"LAME3", "LAME4"}
    assert all(d["url"].startswith("https://www.rad.cvm.gov.br/") and d["entrega"] for d in docs)
    with pytest.raises(ValueError):
        l.official_stock("PETZ3", {"PETZ3": {"eventos": []}}, [])


def test_acao_ex_sem_valor_e_entrega_no_corte_nao_preenchem():
    code, isin = c.IDENTITY["SMLS3"]
    panel = pd.DataFrame({"Ticker": ["SMLS3"], "ISIN": [isin], "ref": [code],
                          "bruto": [np.nan], l.DAY: ["2020-08-10"],
                          "dia_preco": ["2020-08-07"], "Preço": [10.]})
    prices = pd.DataFrame({"ISIN": [isin] * 3, "Ticker": ["SMLS3"] * 3,
                           "Data": ["2020-08-03", "2020-08-04", "2020-08-07"],
                           "DISMES": ["101", "102", "102"], "ESPECI": ["ON", "ON ED", "ON ED"]})
    args = (panel, {}, prices.groupby("ISIN"), {"2020-08-04": "2020-08-03", "2020-08-07": "2020-08-04"})
    event = next(d for d in c.confirmed() if d["ticker"] == "SMLS3" and d["dataCom"] == "2020-08-03")
    assert l.stocks(*args, []).novo.isna().all()
    late = l.stocks(*args, [dict(event, entrega="2020-08-10")])
    assert late.novo.isna().all() and late.bloqueio.iloc[0] == "entrega_posterior"
    result = l.stocks(*args, [event])
    assert result.novo.iloc[0] == pytest.approx(event["valor"] / 10)
    assert result.sinal_ex.iloc[0] == 1


def test_cotacao_ausente_ou_repetida_nao_prova_serie_estavel():
    dates = np.array(["2020-08-03", "2020-08-04", "2020-08-05"], dtype=object)
    prices = pd.DataFrame({"Data": dates, "DISMES": ["101"] * 3})
    args = (dates, dates[0], dates[-1])
    assert l.closed_window(prices, *args, {})
    assert not l.closed_window(prices.drop(1), *args, {})
    assert not l.closed_window(pd.concat([prices, prices.iloc[[1]]]), *args, {})


def test_cnpj_nao_autoriza_vinculo_ambiguo_ou_de_outra_classe():
    fund = dict(tipoAtivo="fii", cnpj="123", isin="BRNOVOCTF000")
    args = ("TEST11", "BRTESTCTF000", "123", {"NOVO11": fund})
    assert l.fund_link(*args, {"123": ["NOVO11"]}) == (fund, "cnpj_historico")
    assert l.fund_link(*args, {"123": ["NOVO11", "OUTR11"]}) == (None, "")
    assert l.fund_link("TEST12", *args[1:], {"123": ["NOVO11"]}) == (None, "")
    assert l.fund_link("TEST11", "BRTESTCTF000", "123", {"TEST11": fund}, {}) == (None, "")
    other = dict(tipoAtivo="acao", isin="BRTESTCTF000")
    assert l.fund_link("TEST11", "BRTESTCTF000", "123", {"TEST11": other}, {}) == (None, "")


def test_fundo_com_mudanca_de_codigo_exige_direitos_e_precos_historicos():
    months = pd.date_range("2019-01-01", periods=12, freq="MS")
    dates = sorted(months.tolist() + (months + pd.offsets.Day()).tolist())
    days = [d.date().isoformat() for d in dates]
    isin = "BRTESTCTF000"
    quotes = pd.DataFrame({"Data": days, "Ticker": "TEST11", "ISIN": isin, l.p.PRICE: 100.,
                           "DISMES": [(i + 1) // 2 for i in range(24)], "ESPECI": ["CI", "CI ER"] * 12})
    panel = pd.DataFrame({"FUNDOS": ["TEST11"], "ISIN": [isin], "ref": ["123"],
                          "bruto": [np.nan], l.DAY: ["2020-01-06"], "dia_preco": ["2020-01-03"]})
    doc = dict(ticker="NOVO11", tipoAtivo="fii", cnpj="123", isin="BRNOVOCTF000",
               atualizado="2020-01-06", eventos=[],
               proventos=[dict(dataCom=d, tipo="REND", valor=1) for d in days[::2]])
    args = (panel, {"NOVO11": doc}, quotes.groupby("ISIN"), dict(zip(days[1:], days)))
    assert l.funds(*args).novo.iloc[0] == pytest.approx(.01)
    # O evento ausente na bolsa impede o vínculo mesmo com doze valores publicados.
    quotes.loc[1, "ESPECI"] = "CI"
    rejected = l.funds(panel, args[1], quotes.groupby("ISIN"), args[3])
    assert rejected.empty


def test_suplemento_fii_sem_sobrepor_evento():
    doc = dict(ticker="HGLG11", proventos=[])
    updated = c.fund_doc(doc, "BRHGLGCTF004")
    assert not doc["proventos"]
    assert any(e.get("url", "").endswith("id=6978") for e in updated["proventos"])
    with pytest.raises(ValueError):
        c.fund_doc(dict(doc, proventos=[dict(dataCom=c.NOV, tipo="REND")]), "BRHGLGCTF004")


def test_disponibilidade_do_informe_ate_fim_do_dia_da_retificacao():
    table = pd.DataFrame({"Data_Entrega": pd.to_datetime(["2023-04-01", "2023-04-10", "2023-04-10"]),
                          "proxima": pd.to_datetime(["2023-04-10", None, None]),
                          "dia": pd.to_datetime(["2023-04-10", "2023-04-10", "2023-04-11"])})
    assert mensal.visible(table).tolist() == [True, False, True]


def test_aviso_positivo_prevalece_e_ausencia_exige_toda_a_janela():
    assert zeros.document("", "BROUFFCTF005", "2021-03-12", "2022-03-12") == ("aviso_positivo", "154452")
    assert zeros.document("", "BROUFFCTF005", "2020-03-12", "2021-03-12")[1] == ""
    owner = "13.584.584/0001-31"
    assert zeros.document(owner, "", "2024-01-01", "2025-01-01")[0] == "sem_distribuicao"
    assert zeros.document(owner, "", "2024-02-01", "2025-02-01")[1] == ""


def test_zeros_mensais_nao_viram_ausencia_automatica():
    x = pd.read_csv(l.OUT / "lacunas_zeros_fiis.csv")
    assert not x.duplicated(["ticker", "data"]).any()
    assert len(x) == 1934
    x = x[x.demais_pisos]
    assert x.teste.value_counts().to_dict() == {"sem_distribuicao": 10, "aviso_positivo": 53,
                                                "marca_er": 271, "serie_estavel": 84, "inconclusivo": 128}
    assert set(x[x.teste.eq("aviso_positivo")].ticker) == {"OUFF11"}
    assert set(x[x.teste.eq("sem_distribuicao")].ticker) == {"CARE11", "FIVN11", "HOFC11"}


@pytest.mark.parametrize("cls,start,continuous,n,post,filled", [
    ("acoes", "2020-05-18", "2021-08-23", 33512, 7964, 810),
    ("fiis", "2016-11-07", "2017-11-06", 48461, 25609, 2227)])
def test_inventario_semanal_sem_perda_ou_dupla_contagem(cls, start, continuous, n, post, filled):
    weekly = pd.read_csv(l.OUT / f"lacunas_semanas_{cls}.csv")
    assert weekly.data.tolist() == pd.date_range(start, "2026-12-21", freq="W-MON").strftime("%Y-%m-%d").tolist()
    assert (weekly.dy_depois == weekly.dy_antes + weekly.recuperados).all()
    assert (weekly.dy_pisos_depois == weekly.dy_pisos_antes + weekly.recuperados_pisos).all()
    assert (weekly.dy_sensibilidade_pisos <= weekly.dy_pisos_depois).all()
    assert (weekly.top == weekly.elegiveis.clip(upper=20)).all()
    assert weekly.corte.notna().equals(weekly.top.eq(20))
    assert weekly.loc[weekly[weekly.top.lt(20)].index.max() + 1, "data"] == continuous
    current = weekly[weekly.data.ge(l.p.START[cls])]
    assert (current.universo - current.dy_antes).sum() == n
    assert (current.outros_pisos - current.dy_pisos_antes).sum() == post
    assert current.recuperados_pisos.sum() == filled
    inventory = pd.read_csv(l.OUT / f"lacunas_cobertura_{cls}.csv")
    assert inventory.iloc[:, 3:].sum().sum() == n
    periods = pd.read_csv(l.OUT / f"lacunas_ativos_{cls}.csv")
    assert ((pd.to_datetime(periods.fim) - pd.to_datetime(periods.inicio)).dt.days == 7 * (periods.semanas - 1)).all()
    assert periods.semanas.sum() == post
    assert periods[periods.diagnostico.eq("recuperado")].semanas.sum() == filled


def test_comparacao_preserva_datas_e_conta_apenas_posicoes_comuns():
    table = pd.read_csv(l.OUT / "lacunas_selecao.csv")
    assert len(table) == 2 * (345 + 462)
    assert not table.duplicated(["classe", "cenario", "data"]).any()
    assert (table.mesma_nota <= table.comuns).all()
    assert (table.mesma_posicao <= table.comuns).all()
    assert (table.comuns <= table[["referencia", "alternativa"]].min(axis=1)).all()
    x = table[table.data.between("2021-10-04", "2026-12-07") & table.cenario.eq("sensibilidade")]
    assert x.groupby("classe").size().to_dict() == {"acoes": 271, "fiis": 271}
    assert x.alternativa.eq(20).all()
    assert x[x.comuns.eq(20)].groupby("classe").size().to_dict() == {"acoes": 38, "fiis": 2}

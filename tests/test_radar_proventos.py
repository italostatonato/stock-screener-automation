import math

import pandas as pd
import pytest

from research.radar import proventos as p
from research.radar.naturezas_dy import reclassify
from research.radar import prov_ri


def payment(day, amount=1.0, kind="DIV", paid=None):
    return dict(tipo=kind, dataCom=day, aprovado=day, valor=amount, dataPag=paid)


def stock(events, changes=()):
    doc = {"proventos": events, "eventos": changes}
    return p.stock_amount(doc, "2019-05-18", "2020-05-18", "2020-05-15", "ISIN")


def test_com_e_pagamento_separados_parcelas_e_lados_da_janela():
    events = [payment("2019-05-17", 9), payment("2019-05-18", 1),
              payment("2020-05-15", 2, "JCP", "2020-05-21"),
              payment("2020-05-15", 2, "JCP", "2020-06-21"),
              payment("2020-05-15", 8, "REST CAP DIN"), payment("2020-05-18", 9)]
    assert stock(events) == (5, "soma")
    assert math.isnan(stock([])[0])
    assert stock(events + [events[1]])[1] == "parcela_incerta"
    assert stock([dict(events[1], aprovado=None)])[1] == "parcela_incerta"
    assert stock([dict(events[1], aprovado="2020-05-18")])[1] == "parcela_incerta"


def test_ajusta_na_base_do_preco_sem_usar_desdobramento_futuro():
    change = dict(dataCom="2020-04-01", aprovado="2020-03-01",
                  tipo="DESDOBRAMENTO", multiplicador=2, isin="ISIN")
    events = [payment("2020-04-01", 6), payment("2020-05-05", 1)]
    assert stock(events, [change, dict(change, dataCom="2020-05-15")])[0] == 4
    assert stock(events, [dict(change, tipo="INCORPORACAO")])[1] == "capital_incerto"
    assert stock(events, [dict(change, isin="outro")])[1] == "capital_incerto"


def test_fii_exige_meses_completos_e_distingue_amortizacao():
    dates = pd.date_range("2019-02-01", periods=12, freq="MS").strftime("%Y-%m-%d")
    prices = dict.fromkeys(dates, 100.)
    events = [payment(d, kind="REND") for d in dates]
    doc = dict(ticker="TEST11", proventos=events + [payment(dates[-1], 8, "AMORT")])
    start, end = p.bounds("2020-02-17", False)
    assert (start, end) == ("2019-02-01", "2020-02-01")
    assert p.fund_mean(doc, start, end, prices, "2020-02-17")[0] == pytest.approx(.01)
    assert p.fund_mean(doc, start, end, prices, "2020-02-17", True)[0] == pytest.approx(
        (1.01**12 - 1)/12)
    doc["proventos"].pop(0)
    assert p.fund_mean(doc, start, end, prices, "2020-02-17")[1] == "menos_de_12_meses"
    assert p.fund_mean(doc, start, end, {}, "2020-02-17")[1] == "sem_cotacao_com"


def test_retificacao_nao_antecipa_valor():
    dates = [*pd.date_range("2018-07-01", periods=11, freq="MS").strftime("%Y-%m-%d"), "2019-06-28"]
    doc = dict(ticker="VRTA11", proventos=[payment(d, 1.02, "REND") for d in dates])
    args = (doc, "2018-07-01", "2019-07-01", dict.fromkeys(dates, 100.))
    assert p.fund_mean(*args, "2019-07-04")[0] == pytest.approx((11*1.02+.97)/1200)
    assert p.fund_mean(*args, "2019-07-05")[0] == pytest.approx(.0102)


def test_nao_confunde_classe_cnpj_ou_isin():
    doc = dict(tipoAtivo="acao", codigoCVM="123", classe="PN")
    assert p.matches(doc, "TEST4", "isin", "123", True)
    assert not p.matches(doc, "TEST3", "isin", "123", True)
    assert not p.matches(doc, "TEST4", "isin", "124", True)
    fii = dict(tipoAtivo="fii", cnpj="123", isin="BR1")
    assert not p.matches(fii, "TEST11", "BR2", "123", False)
    assert not p.matches(fii, "TEST11", "BR1", "", False)


def test_marca_dupla_exige_duas_naturezas_sem_inventar_valores():
    data = pd.DataFrame({"Data": ["2019-09-24", "2019-09-25"], p.PRICE: [50., 49.],
                         "ESPECI": ["ON NM", "ON EDJ NM"], "DISMES": ["107", "108"]})
    sessions = {"2019-09-25": "2019-09-24"}
    doc = {"proventos": [payment("2019-09-24")], "eventos": []}
    assert len(p.market_evidence(data, sessions, doc, True)[1]) == 1
    doc["proventos"].append(payment("2019-09-24", kind="JCP"))
    assert not p.market_evidence(data, sessions, doc, True)[1]


def test_suplemento_exige_mesmo_isin_e_nao_duplica():
    doc = dict(ticker="CPTS11", proventos=[])
    assert p.supplement(doc, "outro")["proventos"] == []
    extra = p.supplement(doc, "BRCPTSCTF004")
    assert extra["proventos"][0]["id_fnet"] == 9726
    with pytest.raises(ValueError):
        p.supplement(extra, "BRCPTSCTF004")


def test_devolucao_de_capital_fica_fora_da_serie_principal():
    doc = {"proventos": [payment("2020-01-01", 2, "REST CAP DIN")]}
    variant = reclassify(doc, "REST CAP DIN", "DIV")
    assert stock(variant["proventos"])[0] == 2
    assert math.isnan(stock(doc["proventos"])[0])


def test_btwr_sem_valor_retificado_antes_da_divulgacao():
    events = [payment(s, kind="REND") for s in
              pd.date_range("2025-07-31", periods=12, freq="ME").strftime("%Y-%m-%d")]
    prices = {e["dataCom"]: 100 for e in events}
    doc = dict(ticker="BTWR11", proventos=events)
    args = (doc, "2025-07-01", "2026-07-01", prices)
    assert math.isnan(p.fund_mean(*args, "2026-07-13")[0])
    assert p.fund_mean(*args, "2026-07-14")[0] == pytest.approx(.01)


def test_relatorio_aceita_duas_datas_mas_recusa_isin_desconhecido():
    report = ("Ultimo dia de negociação com Direitos 11/3/2022 12:00:00 AM "
              "11/21/2022 12:00:00 AM Protocolo Provento Versão Data Envio "
              "1027543 3 11/18/2022 9:29:23 PM BRPETRACN\nOR9 "
              "1.1558230000\n0 5 2022 N V 20/12/2022")
    row, = prov_ri.parse_report(report)
    assert (row["base"], row["pagamento"], row["versao"]) == ("2022-11-21", "2022-12-20", 3)
    assert str(row["bruto"]) == "1.15582300000"
    with pytest.raises(ValueError):
        prov_ri.parse_report(report.replace("PETR", "XXXX"))


def test_piso_independente_de_presenca_dos_demais_fatores():
    frame = pd.DataFrame({"Preço/VPA": [1, 1], "EV/EBITDA": [1, 1], p.VOL: [500000, 500001],
                          p.disp.CAP: [2.1e8, 2.1e8]})
    assert p.without_yield(frame, "acoes", p.load_config()).tolist() == [False, True]


@pytest.mark.parametrize("cls,start,first_full,continuous", [
    ("acoes", "2018-01-01", "2021-01-11", "2021-09-13"),
    ("fiis", "2016-11-07", "2018-02-05", "2018-02-05"),
])
def test_cobertura_da_revisao_publicada_sem_saltar_semanas(cls, start, first_full, continuous):
    frame = pd.concat([pd.read_csv(p.OUTPUT / f"proventos_{part}_{cls}.csv")
                       for part in ("anteriores", "semanas")], ignore_index=True)
    assert frame.data.tolist() == pd.date_range(start, "2026-12-21", freq="W-MON").strftime(
        "%Y-%m-%d").tolist()
    missing = ["sem_arquivo", "identidade", "parcela_incerta", "capital_incerto",
               "sem_lancamento", "menos_de_12_meses", "sem_cotacao_com"]
    assert (frame[missing].sum(axis=1) + frame.bruto_dy == frame.universo).all()
    assert (frame.restrito_dy <= frame.bruto_dy).all()
    for variant in ("bruto", "restrito"):
        n = frame[variant + "_dy_demais_pisos"]
        eligible = frame[variant + "_elegiveis"]
        assert (n <= frame.demais_pisos).all() and (eligible <= n).all()
        assert (frame[variant + "_top"] == eligible.clip(upper=20)).all()
    full = frame.bruto_top.eq(20)
    assert frame[full].data.min() == first_full
    assert frame.loc[frame[~full].index.max() + 1, "data"] == continuous

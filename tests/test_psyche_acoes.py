"""Testes do painel de ações. Não fazem chamadas externas."""
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from research.radar import acoes, psyche_acoes as pa


def test_energisa_indice_entrega_estrita_e_conteudo_por_versao():
    # Entradas de ITR 2024 da CVM, incluindo duas entregas do 2T no mesmo dia.
    docs = pd.DataFrame([
        ("2024-06-30", "2024-08-07", 1, "140485"),
        ("2024-06-30", "2024-08-07", 2, "140526"),
        ("2024-09-30", "2024-11-07", 1, "142693"),
        ("2024-09-30", "2024-11-14", 2, "143317"),
    ], columns=["DT_REFER", "DT_RECEB", "VERSAO", "ID_DOC"])
    docs["CNPJ_CIA"] = pa.ENERGISA
    for day, expected in [("2024-11-04", "140526"), ("2024-11-07", "140526"),
                          ("2024-11-11", "142693"), ("2024-11-14", "142693"),
                          ("2024-11-18", "143317")]:
        assert acoes.latest(docs, day).ID_DOC.item() == expected

    # Nem um valor propositalmente absurdo da v2 pode modificar o preenchimento da v1.
    x = docs.iloc[2:].copy().assign(DFP_ID_DOC="134790", DFP_Escopo="con",
                                    Data_Execucao=["2024-11-11", "2024-11-18"], Bruto=[np.nan, -1.0])
    pa.restore_itr(x)
    v1 = x.iloc[0]
    assert v1.Bruto + v1.Vendas + v1.Adm == 6_856_918_000
    assert v1.PL == 16_229_287_000
    assert v1.Acoes == 2_289_424_663
    assert x.iloc[1].Bruto == -1
    with pytest.raises(ValueError, match="Energisa"):
        pa.restore_itr(x.assign(Data_Execucao="2024-11-07"))


def test_escala_requer_evidencia_e_bloqueia_transicao():
    x = pd.DataFrame({
        "CNPJ_CIA": ["vale", "B", "B", "C", "D"],
        "Data_Execucao": ["2022-04-25", "2022-01-01", "2022-02-01", "2022-01-01", "2022-01-01"],
        "ID_DOC": ["112054", "B1", "B2", "C1", "D1"],
        "Acoes": [5132458, 125000, 125000, 10, 5000000],
        "implícitas": [np.nan, 125000, 125000000, 10, np.nan],
        "fre_acoes": [np.nan, np.nan, np.nan, 10000, np.nan],
        "fator_acoes": 1.,
    })
    r = pa.scale(x)
    assert r.escala.iloc[0] * r.Acoes.iloc[0] * 80.45 == 412906246100
    assert r.origem_escala.tolist() == ["xml", "dre", "transicao_nao_conciliada", "conflito", "indeterminada"]
    assert r.escala.iloc[2:].isna().all()


def event(day, value, kind="DIV"):
    return dict(tipo=kind, dataCom=day, aprovado=day, valor=value)


def test_dy_regular_datas_distintas_jcp_bruto_grupamento_e_limites():
    cash = [event("2023-02-05", 300), event("2023-02-06", 1), event("2023-02-06", .5, "JCP"),
            event("2024-02-02", 1), event("2024-02-06", 99)]
    e = dict(tipo="GRUPAMENTO", dataCom="2023-10-05", aprovado="2023-10-01",
             multiplicador=.1, isin="test")
    doc = dict(proventos=cash, eventos=[e])
    result = pa.income(doc, "TEST3", "test", [], "2024-02-06", "2024-02-05", 100.)
    assert result == (.16, "regular", 2, 0)
    assert pa.capital_factor(doc, "test", "2023-09-30", "2024-02-05", "2024-02-06") == .1
    assert pa.capital_factor(doc, "test", "2023-12-31", "2024-02-05", "2024-02-06") == 1.
    assert np.isnan(pa.capital_factor(doc, "unknown", "2023-09-30", "2024-02-05", "2024-02-06"))


def test_dy_especial_nao_exclui_dividendo_anual_e_sem_parcela_nao_e_zero():
    doc = dict(proventos=[event("2024-12-11", 1.55174293), event("2024-12-23", .65356508)], eventos=[])
    y, why, dates, excluded = pa.income(doc, "PETR4", "test", [], "2024-12-30", "2024-12-27", 40.)
    assert y == pytest.approx(.65356508 / 40)
    assert (why, dates, excluded) == ("regular", 1, 1)
    before = pa.income(doc, "PETR4", "test", [], "2024-09-30", "2024-09-27", 40.)
    assert np.isnan(before[0]) and before[1] == "sem_lancamento"
    assert pa.nature("HBRE3", event("2025-12-30", .8740714739), [], "2026-01-05") == "incerto"
    assert pa.nature("TEST3", event("2025-01-06", 1), [("2025-01-06", "2025-01-13")], "2025-01-13") == "div"
    assert pa.nature("TEST3", event("2025-01-06", 1), [("2025-01-06", "2025-01-13")], "2025-01-20") == "incerto"


@pytest.mark.skipif(not pa.DEST.exists(), reason="Exige painel local, não versionado")
def test_painel_local_tempo_versoes_fatores_e_ausencias():
    panel = pd.read_parquet(pa.DEST)
    assert len(panel) == 68685
    assert sorted(panel.data.unique()) == list(pa.DATES)
    assert panel.id.str.fullmatch("[0-9]{14}").all()
    assert not panel.duplicated(["data", "ticker"]).any()
    assert not {"score", "quartil", "posicao"} & set(panel)
    for col in ["dia_preco", "entrega", "dfp_entrega", "fre_entrega", "fca_entrega"]:
        assert panel[col].fillna("").lt(panel.data).all()
    g = panel[panel.motivo.eq("")]
    assert g.data.nunique() == 260
    assert not g.setor.str.contains(pa.FINANCE).any()
    assert g.escala.isin([1, 1000]).all()
    assert g[["ev", "pl", "capital_investido"]].gt(0).all().all()
    np.testing.assert_allclose(g.valor, g.ebit / g.ev)
    np.testing.assert_allclose(g.qualidade, g.ebit / g.capital_investido)
    np.testing.assert_allclose(g.solidez, g.dl / g.pl)
    assert g.solidez.lt(0).any() and g.valor.lt(0).any()
    confirmed = panel[panel.origem_dy.eq("sec_20f_2023/zero_confirmado_ex_post")]
    assert len(confirmed) == 92 and confirmed.dy.eq(0).all() and confirmed.dy_estrito.isna().all()
    assert panel.loc[panel.origem_dy.eq("indisponivel/sem_lancamento"), "dy"].isna().all()
    assert panel.loc[panel.ocorrencia_isolada, "dy_estrito"].isna().all()
    assert panel.loc[panel.ticker.eq("HBRE3") & panel.data.ge("2026"), "dy"].isna().all()
    assert panel.loc[panel.ticker.eq("VALE3") & panel.data.eq("2022-04-25"), "tamanho"].item() == 412906246100
    k = panel.loc[panel.ticker.eq("KEPL3")].set_index("data")
    assert k.at["2022-05-02", "fator_acoes"] == 1
    assert k.at["2022-05-09", "fator_acoes"] == 3
    assert k.at["2022-05-09", "tamanho"] == pytest.approx(29953000 * 3 * 19.04)
    assert k.at["2022-05-09", "dy"] == pytest.approx((.708 + .57574565 + 1.95139581) / 3 / 19.04)
    assert k.at["2022-08-01", "fator_acoes"] == 1
    assert k.at["2022-08-01", "tamanho"] == pytest.approx(89860000 * 20.44)
    with ZipFile(acoes.archive("itr", 2024, offline=True)[0]) as z:
        source = acoes.read_table(z, "itr", 2024)
        source["VERSAO"] = pd.to_numeric(source.VERSAO)
    subset = panel[panel.ticker.eq("ENGI3") & panel.data.between("2024-11-04", "2024-11-18")]
    assert subset.ebit.tolist() == [7025665000, 6856918000, 6856918000]
    for row in subset.itertuples():
        r = acoes.latest(source[source.CNPJ_CIA.eq(pa.ENERGISA)], row.data).iloc[0]
        assert (r.ID_DOC, r.VERSAO, r.DT_RECEB) == (row.protocolo, row.versao, row.entrega)

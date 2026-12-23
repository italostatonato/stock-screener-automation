"""Controles de temporalidade, identidade e unidades do piloto de FIIs."""
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest

from research.radar import fiis


def sample():
    ref = pd.date_range("2020-01-01", periods=13, freq="MS")
    return pd.DataFrame({
        "CNPJ": "A", "ISIN": "BRTESTCTF000", "Data_Referencia": ref,
        "Data_Entrega": ref + pd.offsets.MonthEnd() + pd.Timedelta(days=7),
        "Versao": 1, "VPA": 100.0, "fechamento_mes": 125.0,
        "DY_CVM": 0.01, "ambiguo": False,
    })


def test_revisao_so_depois_da_entrega_e_mes_fechado():
    rows = sample().iloc[:1].copy()
    revision = rows.assign(Data_Entrega=pd.Timestamp("2020-03-01"), Versao=2, VPA=80)
    versions = pd.concat([rows, revision], ignore_index=True)
    assert fiis.available(versions, "2020-02-07").empty
    assert fiis.available(versions, "2020-03-01").VPA.item() == 100
    assert fiis.available(versions, "2020-03-02").VPA.item() == 80
    assert fiis.available(revision, "2020-02-28").empty
    premature = rows.assign(Data_Entrega=pd.Timestamp("2020-01-02"))
    assert fiis.available(premature, "2020-01-31").empty


def test_dy_patrimonial_nao_e_o_dy_por_preco_e_exige_janela():
    raw = sample()
    result = fiis.monthly_asof(raw, "2021-02-08").iloc[0]
    assert result[fiis.YIELD] == pytest.approx(.01)
    assert result.dy_12m_preco == pytest.approx(.008)
    assert result.rendimento_inferido == pytest.approx(1)
    twelve = fiis.monthly_asof(raw.iloc[1:], "2021-02-08").iloc[0]
    assert twelve[fiis.YIELD] == pytest.approx(.01)
    assert np.isnan(twelve.dy_12m_preco)
    assert fiis.monthly_asof(raw.drop(6), "2021-02-08")[fiis.YIELD].isna().all()
    raw.loc[6, "ISIN"] = "BROUTRCTF000"
    assert fiis.monthly_asof(raw, "2021-02-08")[fiis.YIELD].isna().all()


def test_chaves_ambiguas_nao_multiplicam_linhas():
    common = sample().iloc[:1][fiis.KEY]
    rows = pd.concat([common, common], ignore_index=True)
    general = rows.assign(Tipo_Fundo_Classe=["Fundo", "Classe"])
    joined = fiis.join_report(general, rows.assign(VPA=[80., 100.]))
    assert len(joined) == 2 and joined.ambiguo.all() and joined.VPA.isna().all()
    collision = pd.concat([sample(), sample().assign(CNPJ="B")], ignore_index=True)
    assert fiis.monthly_asof(collision, "2021-02-08").empty


def test_sem_carregar_fechamento_e_sem_duplica_lo():
    daily = pd.DataFrame({
        "Data": pd.to_datetime(["2020-01-30", "2020-01-31", "2020-01-31", "2020-01-31"]),
        "ISIN": ["A", "B", "B", "C"], fiis.PRICE: [12., 13., 14., 15.],
    })
    assert fiis.month_closes(daily).ISIN.tolist() == ["C"]
    with pytest.raises(ValueError, match="Pregão"):
        fiis.build_panel(sample(), sample(), daily.assign(Data_Execucao="2020-01-31"))


def test_esquemas_geral_antigo_e_novo(tmp_path):
    for name in ("CNPJ_Fundo", "CNPJ_Fundo_Classe"):
        path = tmp_path / "dados.zip"
        with ZipFile(path, "w") as archive:
            archive.writestr("a_geral_2016.csv", f"{name};Codigo_ISIN;Email\nA;BRTESTCTF000;omitido\n")
        subset = fiis.read_part(path, "_geral_", ["CNPJ", "ISIN"])
        assert subset.to_dict("records") == [{"CNPJ": "A", "ISIN": "BRTESTCTF000"}]
        with pytest.raises(ValueError, match="Layout inesperado"):
            fiis.read_part(path, "_geral_", ["CNPJ", "Versao"])


def test_texto_anual_nao_vira_taxa_do_score():
    raw = pd.DataFrame({"Politica_Remuneracao": ["Administração 0,12% a.a.",
                        "Administração 1% + performance 20%", "Administrador R$ 800", None]})
    result = fiis.fee_hypothesis(raw)
    assert result.adm_texto[0] == pytest.approx(.0012)
    assert result.adm_texto.iloc[1:].isna().all()
    assert "TAX. ADMINISTRAÇÃO" not in result and "TAX. PERFORMANCE" not in result


def test_fiagro_em_outro_regime_sem_preencher_lacunas():
    observed = sample().iloc[-1:].assign(Data="2021-02-08", FUNDOS="TEST11")
    later = observed.assign(Data_Referencia=pd.Timestamp("2021-02-01"), DY_CVM=np.nan)
    combined = fiis.with_agro(observed, later)
    assert combined.Fonte.item() == "FIAGRO" and combined.DY_CVM.isna().all()
    assert fiis.with_agro(observed, later.assign(CNPJ="B")).empty
    assert fiis.with_agro(observed, observed).empty

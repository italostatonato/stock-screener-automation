"""As saídas de pesquisa não podem virar substitutos silenciosos da coleta."""
import pandas as pd
import numpy as np
import pytest

from research.radar import acoes, replay, sgs
from src.config import load_config
from src.scorer import FII_WEIGHTS


def test_ausencia_de_media_nao_ativa_dy_mensal():
    df = pd.DataFrame({c: [0.01] for c in FII_WEIGHTS}).assign(FUNDOS="TEST11")
    df["DIVIDEND YIELD"] = .05
    df["LIQUIDEZ DIÁRIA (R$)"] = 1e6
    df["PATRIMÔNIO LÍQUIDO"] = 1e8
    with pytest.raises(ValueError, match="DY"):
        replay.rank(df.drop(columns="DY (12M) MÉDIA"), "fiis", load_config())
    df["DY (12M) MÉDIA"] = np.nan
    assert replay.rank(df, "fiis", load_config())[0].empty


def test_ranking_e_intersecao_nao_fazem_imputacao():
    df = pd.DataFrame({c: [0.3, 0.3, 0.4] for c in FII_WEIGHTS})
    df["FUNDOS"] = ["BBBB11", "AAAA11", "CCCC11"]
    df[replay.LIQ] = 1e6
    df["PATRIMÔNIO LÍQUIDO"] = 1e8
    df["Score"] = [100, 0, 0]
    panel = df.iloc[[0, 1]].copy()
    panel["volume_30d"] = [1e5, 2e6]
    panel["dy_12m_preco"] = .03
    panel["ret_preco"] = 0
    variants = dict(replay.variants(df, panel, "fiis"))
    current = replay.rank(variants["intersecao"], "fiis", load_config())
    assert current[0].FUNDOS.to_list() == ["AAAA11", "BBBB11"]
    assert replay.rank(variants["so_liquidez"], "fiis", load_config())[0].FUNDOS.tolist() == ["AAAA11"]
    assert df.Score.iloc[0] == 100
    with pytest.raises(ValueError):
        list(replay.variants(df, pd.concat([panel, panel]), "fiis"))


def test_cobertura_separa_fora_da_intersecao_ausencia_e_divergencia():
    df = pd.DataFrame({c: [0.1, 0.2, np.nan, 0.4] for c in replay.FIELDS["acoes"]})
    df["Ação"] = ["AAAA3", "BBBB3", "CCCC3", "DDDD3"]
    panel = pd.DataFrame({"Ação": ["AAAA3", "BBBB3", "CCCC3"], "RPL": [.1, .7, .3]})
    report = {r["campo"]: r for r in replay.field_report(df, panel, "acoes")}
    assert report["RPL"]["iguais"] == 1 and report["RPL"]["pares"] == 2
    assert report["RPL"]["nulos_pct"] == 25
    assert report[replay.DY]["sem_candidato"] == 4


def test_recebimento_sem_hora_versao_e_competencia():
    docs = pd.DataFrame({
        "DT_REFER": ["2020-12-31"] * 3 + ["2021-03-31"],
        "DT_RECEB": ["2021-02-02", "2021-02-03", "2021-02-03", "2021-01-01"],
        "CNPJ_CIA": ["A"] * 4, "VERSAO": [1, 2, 3, 1], "ID_DOC": [1, 2, 3, 4]})
    assert acoes.latest(docs, "2021-02-02").empty
    assert acoes.latest(docs, "2021-02-03").ID_DOC.item() == 1
    assert acoes.latest(docs, "2021-02-04").ID_DOC.item() == 3


def test_fluxos_comparativos_sem_somar_trimestres_e_sem_cruzar_escopo():
    def frame(period, scope, amount):
        return pd.DataFrame([dict(CNPJ_CIA="1", DT_REFER=period, DT_RECEB="2023-09-10",
                                  ID_DOC="2", VERSAO=1, Escopo=scope, CATEG_DOC="DFP" if
                                  period.endswith("12-31") else "ITR",
                                  **{c: amount for c in acoes.FLOW},
                                  **{c + "_prev": 40 for c in acoes.FLOW},
                                  Caixa=10, Aplicacoes=1, Curto=3, Longo=20, Ativo=200,
                                  PL=50, Fornecedores=1)])
    d = frame("2022-12-31", "con", 100)
    q = frame("2023-06-30", "con", 60)
    assert acoes.ttm(d, q, "2023-10-01").Receita.item() == 120
    assert acoes.ttm(d, q.assign(Escopo="ind"), "2023-10-01").Receita.isna().all()
    assert acoes.ttm(d, q, "2023-09-10").empty


def test_escala_e_duplicidade_contabil():
    df = pd.DataFrame(dict(CNPJ_CIA=["A", "B", "B"], DT_REFER="2018-12-31",
                           VERSAO=1, CD_CONTA="1", DS_CONTA="Ativo Total", MOEDA="REAL",
                           VL_CONTA="22", ESCALA_MOEDA="MIL", ORDEM_EXERC="ÚLTIMO",
                           DT_FIM_EXERC="2018-12-31"))
    assert acoes.accounts(df, "BPA", "con").Ativo.tolist() == [22000]


def test_sgs_reconciliacao_composta_e_sem_extender_serie():
    series = pd.DataFrame({"data": pd.date_range("2020-01-01", periods=3), "valor": [1., 2., 3.]})
    data = {"benchmarks": {"CDI": [{"data": "2020-01-02", "valor": 102.},
                                   {"data": "2020-01-03", "valor": 105.06}]}}
    assert sgs.reconcile(12, series, data)["iguais"] == 2

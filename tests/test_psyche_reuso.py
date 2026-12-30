from hashlib import sha256
import json

import numpy as np
import pandas as pd
import pytest

from research.radar import psyche_reuso as study


def source(**overrides):
    row = dict(preco=2., preco_v1=4., dy=.1, dy_v1=.25, motivo="", origem_dy="comprovante",
               par=True, valor=.5, qualidade=.4, solidez=.05, liquidez=900_000.,
               tamanho=200., acoes_declaradas=10., fator_acoes=2., escala=5., dl=40., ebit=120.,
               fator_vpa=2., vpa=8.)
    return pd.DataFrame([{**row, **overrides}])


def test_preco_recalcula_caixa_implicito_ev_e_vpa():
    panel = source()
    a = study.alternate(panel, "acoes", "preco").iloc[0]
    assert a.preco == 4 and a.tamanho == 400 and a.valor == pytest.approx(120/440)
    assert a.dy == .05 and a.liquidez == 900_000 and a.qualidade == .4 and a.solidez == .05
    f = study.alternate(panel, "fiis", "preco").iloc[0]
    assert f.valor == 1 and f.tamanho == 200 and f.dy == .05
    assert panel.iloc[0].preco == 2
    assert study.alternate(panel, "fiis", "dy").iloc[0].preco == 2
    both = study.alternate(panel, "fiis", "ambos").iloc[0]
    assert both.preco == 4 and both.dy == .25 and both.valor == 1


def test_mantem_lacuna_veto_e_papel_sem_par():
    panel = pd.concat([source(dy=np.nan, motivo="impedido"), source(par=False),
                       source(dy_v1=np.nan), source(dy_v1=0.), source(preco_v1=np.nan)],
                      ignore_index=True)
    a = study.alternate(panel, "acoes", "ambos")
    assert pd.isna(a.dy[0]) and a.motivo[0] == "impedido"
    pd.testing.assert_series_equal(panel.iloc[1], a.iloc[1])
    assert pd.isna(a.dy[2]) and a.dy[3] == 0
    assert pd.isna(a.preco[4]) and pd.isna(a.valor[4])
    assert pd.isna(study.alternate(source(dl=-500.), "acoes", "preco").valor[0])


def test_ticker_ambiguo_e_outra_data():
    rows = pd.DataFrame(dict(ticker=["ABCD3", "ABCD3", "", "ABCD3"],
                             data=["2026-01-05"]*3+["2026-01-12"]))
    kept, invalid, ambiguous = study.clean(rows)
    assert (invalid, ambiguous) == (1, 2)
    assert kept.data.tolist() == ["2026-01-12"]


def test_pares_nulos_ou_zero_nao_significam_mesmo_dy():
    a = study.measure(pd.Series([0., .2, np.nan, 0.]), pd.Series([np.nan, .2, .1, .1]),
                      "dy", "acoes")
    assert (a["comparaveis"], a["iguais"], a["muda_piso"]) == (2, 1, 1)
    assert a["zero_v1_ausente_v2"] == a["sem_v1"] == 1


def test_hash_obrigatorio_e_conteudo_integro(tmp_path):
    folder = tmp_path / "psyche15/auditoria"
    folder.mkdir(parents=True)
    source_path = folder / "pre_score_acoes.parquet"
    source_path.write_bytes(b"test")
    key = "psyche15/auditoria/pre_score_acoes.parquet"
    (folder / "hashes.json").write_text(json.dumps({".radar-cache/"+key: sha256(b"test").hexdigest()}))
    assert study.checked(tmp_path, key) == source_path
    source_path.write_bytes(b"alterado")
    with pytest.raises(ValueError, match="SHA"):
        study.checked(tmp_path, key)


def test_vazia_nao_ignora_erro_de_hash(tmp_path):
    folder = tmp_path / "2026-08-24"
    folder.mkdir()
    filename = study.ready.FILES["acoes"]
    path = folder / filename
    pd.DataFrame({"x": []}).to_parquet(path, index=False)
    metadata = dict(data_execucao=folder.name, layer="lake_snapshot",
                    files=[dict(name=filename, rows=0, columns=1, sha256=sha256(path.read_bytes()).hexdigest())])
    (folder / "manifest.json").write_text(json.dumps(metadata))
    assert study.read_day(folder, "acoes") is None
    path.write_bytes(b"alterado")
    with pytest.raises(ValueError, match="integridade"):
        study.read_day(folder, "acoes")


def test_lista_menor_preserva_apenas_os_selecionados():
    def result(values):
        return dict(top=[dict(ticker=t, score=s) for t, s in values], corte15=None,
                    funil=dict(base=8, aprovados=len(values)),
                    fatores={k: dict(corte=1., quartis=[1., 2., 3.]) for k in study.model.KEYS})

    a, b = result([("AAAA3", 80), ("BBB11", 75)]), result([("BBB11", 76)])
    d = study.effect(a, b)
    assert (d["inicio"], d["fim"], d["comuns"]) == (2, 1, 1)
    assert d["mesmo_lugar"] == d["mesma_nota"] == d["corte15_muda"] == 0
    assert d["erro_nota"] == d["lista_muda"] == d["saidas"] == 1
    empty = study.effect(a, result([]))
    assert empty["saidas"] == 2 and empty["comuns"] == 0


def test_mesmo_universo_e_mesmo_metodo_sem_imputacao():
    day, close = "2026-12-21", "2026-12-18"
    panel = pd.concat([
        source(ticker=f"AAAA{i}", isin=f"BRTESTACNOR{i}", id=str(i).zfill(14),
               data=day, pregao=close, tamanho=100_000_000., entrega="2026-12-11",
               referencia="2026-11-01", versao=1, dy_estrito=np.nan) for i in range(3, 6)
    ], ignore_index=True).drop(columns=["par", "preco_v1", "dy_v1"])
    v1 = panel.iloc[:2][["ticker", "data", "preco", "liquidez", "dy"]].assign(cotacao=None)
    v1.loc[0, "dy"] = np.nan
    prices = panel[["ticker", "data", "isin"]].assign(preco_b3=2., pregao_b3=close, volume_120d=900_000.)
    ranking = study.screen(panel, "fiis", day)
    ref = {day: dict(fiis=ranking, auditoria={"sensibilidade": {"fiis": {"selecionados": 0}}})}
    result = study.compare_group(v1, panel, prices, ref, "fiis", daily=True)
    coverage = result["cobertura"]
    assert coverage["pares"] == coverage["tres_numericos"] == 2
    assert coverage["quatro_nominais"] == coverage["tambem_preco_igual"] == 1
    assert coverage["tambem_dy_estrito_positivo"] == coverage["tambem_dy_dentro_de_1pb"] == 0
    assert coverage["quatro_com_evidencia_v1"] is False
    assert coverage == result["por_sinal"][day]["cobertura"]
    c = result["cenarios"]
    assert c["principal_total"]["fim"] == 3 and c["principal_comuns"]["fim"] == 2
    assert c["principal_total_dy"]["fim"] == 2 and c["principal_comuns_dy"]["fim"] == 1
    assert c["estrito_total_dy"]["fim"] == c["estrito_comuns_ambos"]["fim"] == 0
    with pytest.raises(ValueError, match="COTAHIST"):
        study.compare_group(v1, panel, prices.assign(preco_b3=42.), ref, "fiis")

from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pandas as pd
import pytest

from research.radar import psyche_defasagem as d


def row(**kw):
    base = dict(data=d.CUT, ticker="TEST11", isin="BRTESTCTF000", id="00123456000199",
                pregao="2026-12-18", atualizacao_g20="2026-12-11", inicio_dy="2025-12-21",
                eventos_rend=1, dy=0.01, dy_estrito=None, defasado_g20=True,
                vinculo_estrito=True, fiagro=False, estavel_pos_g20=True,
                motivo="", auditoria_v2='{"falhou": [], "posicao": 15}')
    return {**base, **kw}


def test_counts_pre_filter_losses_without_dropping_zero_or_counting_missing_dy():
    frame = pd.DataFrame([row(), row(ticker="FIAG11", fiagro=True, motivo="fiagro",
                                     auditoria_v2='{"exclusao": "fiagro"}'),
                          row(ticker="ZERO11", vinculo_estrito=False, defasado_g20=False, dy=0),
                          row(ticker="DUAL11", vinculo_estrito=False), row(ticker="NONE11", dy=None),
                          row(ticker="FULL11", dy_estrito=0.)])
    counts, target = d.cohorts(frame)
    assert counts == dict(perdas=4, apenas_defasagem=2, apenas_vinculo=1, ambos=1, tickers_defasados=2,
                          fiagro=1, estavel_pos_g20=2, sem_veto=1, base=1, aprovados=1, top15=1)
    assert list(target.ticker) == ["TEST11", "FIAG11"]


@pytest.mark.parametrize("rows", [[row(), row()], [row(defasado_g20=False)], [row(pregao=d.CUT)]])
def test_rejects_ambiguous_classification_or_trade_date(rows):
    with pytest.raises(ValueError):
        d.cohorts(pd.DataFrame(rows))


def document():
    r = row()
    return dict(ticker=r["ticker"], isin=r["isin"], cnpj=r["id"], atualizado=r["atualizacao_g20"],
                avisosFalhos=0, avisosIgnorados=1, proventos=[
                    dict(tipo="REND", dataCom="2025-12-20"),
                    dict(tipo="REND", dataCom="2026-12-10", dataPag="2026-12-23", aprovado="2026-12-10"),
                    dict(tipo="AMORT", dataCom="2026-12-11"),
                    dict(tipo="REND", dataCom="2026-12-17", aprovado=d.CUT),
                    dict(tipo="REND", dataCom=d.CUT)])


def test_last_coupon_and_payment_are_not_proof_of_query():
    detail = d.observation(SimpleNamespace(**row()), document())
    assert detail["consulta_comprovada"] is detail["dy_estrito"] is None
    assert detail["ultima_data_com"] == "2026-12-11"
    assert detail["ultimo_rendimento"]["dataCom"] == "2026-12-10"
    assert detail["ultimo_rendimento"]["dataPag"] > d.CUT


@pytest.mark.parametrize("change", [dict(ticker="ELSE11"), dict(isin="OTHER"), dict(cnpj="1"),
                                    dict(atualizado="2026-12-12")])
def test_rejects_wrong_security_or_revision(change):
    with pytest.raises(ValueError):
        d.observation(SimpleNamespace(**row()), {**document(), **change})


def test_compares_content_independently_of_index_timestamp():
    hashes = dict.fromkeys(["ONE11", "TWO11", "THREE11"], sha256(b"{}").hexdigest())
    with ZipFile(BytesIO(), "w") as archive:
        archive.writestr(d.folder("rev") + "/indice.json", '{"atualizado":"2026-12-26"}')
        archive.writestr(d.member("rev", "ONE11"), b"{}")
        archive.writestr(d.member("rev", "TWO11"), b"{}\n")
        assert d.compare_archive(archive, "rev", hashes) == dict(
            revisao="rev", indice_global="2026-12-26", identicos=1, alterados=1, ausentes=1)


def test_rejects_unlisted_source_and_invalid_path():
    with pytest.raises(ValueError):
        d.fetch("main")
    with pytest.raises(ValueError):
        d.member("rev", "../OTHER11")


@pytest.mark.skipif(not d.PANEL.exists() or not d.ARCHIVE.exists(), reason="Requer painel e ZIP privados")
def test_local_frozen_sample_without_network(monkeypatch):
    monkeypatch.setattr(d, "fetch", lambda _: pytest.fail("Consulta remota no modo local"))
    result = d.audit(["VGIR11"])
    assert result["datas"] == 16 and not result["publicavel"]
    assert (result["total"]["perdas"], result["total"]["apenas_defasagem"]) == (486, 477)
    assert (result["no_corte"]["perdas"], result["no_corte"]["apenas_defasagem"]) == (168, 166)
    assert result["casos_privados"]["VGIR11"]["consulta_comprovada"] is None
    assert result["comparacoes_no_corte"] == []

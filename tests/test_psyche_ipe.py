from datetime import date
from hashlib import sha256
import json
from zipfile import ZipFile

import pandas as pd
import pytest

from research.radar.psyche_ipe import cruzar, resumo, revisao_local


def registros():
    base = dict(CNPJ_Companhia="A", Categoria="Relatório Proventos", Data_Entrega="2026-12-07",
                Data_Referencia="2025-08-27", Versao="4", Tipo_Apresentacao="AP - Apresentação",
                Assunto=None, Protocolo_Entrega=None)
    return pd.DataFrame([base, dict(base, Data_Entrega="2026-12-21"),
                         dict(base, CNPJ_Companhia="B", Categoria="Aviso aos Acionistas",
                              Assunto="Dividendos/Juros sobre Capital Próprio")])


def test_revisao_e_outro_emissor_sem_relatorio():
    r = resumo(registros(), date(2026, 12, 1), date(2026, 12, 21))
    assert r["documentos"] == 2
    assert r["versao_maior_1"] == r["referencia_anterior_inicio"] == r["relatorios"] == 1
    assert r["emissores_so_assunto"] == 1
    assert not r["completo_por_isin"] and not r["publicavel"]


def test_vazio_nao_prova_zero():
    r = resumo(registros(), date(2026, 12, 8), date(2026, 12, 21))
    assert r["relatorios"] == r["documentos"] == 0
    assert r["dy_verificado"] is None and r["ultima_entrega"] is None


def test_sem_entrega():
    with pytest.raises(ValueError):
        resumo(registros().assign(Data_Entrega=None), date(2026, 12, 1), date(2026, 12, 21))


def amostra():
    docs = registros().replace({"CNPJ_Companhia": {"A": "01.234.567/0001-00", "B": "33.333.333/0001-99"}})
    base = dict(id="01234567000100", data="2026-12-21", ticker="AABC3", datas_com=3, dy=.02,
                auditoria_v2=json.dumps(dict(falhou=[], posicao=1)))
    panel = pd.DataFrame([base, dict(base, ticker="BBBC3", id="33333333000199",
                                     auditoria_v2=json.dumps(dict(falhou=["valor"])))])
    saida = dict(funil=dict(candidatos=2, base=2, aprovados=1, selecionados=1), top=[dict(ticker="AABC3")])
    return docs, date(2025, 12, 21), date(2026, 12, 21), panel, saida


def test_cruzamento_nao_confunde_relatorios_com_datas():
    r = cruzar(*amostra())
    assert r["base"]["so_mencoes"] == 1
    assert r["base"]["com_documentos"] == 2
    assert r["top"]["relatorios"] == r["top"]["so_revisoes"] == r["top"]["so_anteriores"] == 1
    assert r["top"]["menos"] == 1 and r["top"]["datas_com"] == 3


def test_cruzamento_recusa_painel_incoerente():
    docs, inicio, sinal, panel, saida = amostra()
    with pytest.raises(ValueError, match="12 meses"):
        cruzar(docs, date(2026, 12, 1), sinal, panel, saida)
    with pytest.raises(ValueError, match="CNPJ"):
        cruzar(docs, inicio, sinal, panel.assign(id="01234567000100"), saida)
    saida["top"][0]["ticker"] = "BBBC3"
    with pytest.raises(ValueError, match="Posições"):
        cruzar(docs, inicio, sinal, panel, saida)


def test_captura_posterior_nao_substitui_original(tmp_path):
    original = registros().assign(Link_Download=["a", "b", "c"], Nome_Companhia="Anterior")
    nova = original.assign(Nome_Companhia="Nova")
    nova = pd.concat([nova, nova.iloc[[0]].assign(Link_Download="d")])
    arquivo = tmp_path / "ipe.zip"
    with ZipFile(arquivo, "w") as z:
        z.writestr("ipe_cia_aberta_2026.csv", nova.to_csv(index=False, sep=";").encode("latin1"))
    meta = dict(coleta="2026-12-29", url="origem", sha256=sha256(arquivo.read_bytes()).hexdigest())
    arquivo.with_suffix(".meta").write_text(json.dumps(meta))
    r = revisao_local(original, arquivo, "origem", date(2026, 12, 21))
    assert r["linhas_antigas_divergentes"] == 2 and r["antigos_reconciliados_sem_nome"]
    assert r["novos_links_antes"] == r["relatorios_desde_sinal"] == 1
    with pytest.raises(ValueError, match="incompatível"):
        revisao_local(original, arquivo, "outra", date(2026, 12, 21))

from datetime import date

import pandas as pd
import pytest

from research.radar.psyche_ipe import resumo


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

"""A cobertura dos fatores é independente da identidade dos antigos selecionados."""
import numpy as np
import pandas as pd
import pytest

from research.radar import disponibilidade as disp
from src.config import load_config


def test_acao_sem_dy_so_mede_potencial_e_separa_classes():
    data = pd.DataFrame({col: [1.0] * 3 for col in disp.ACOES_WEIGHTS})
    data[disp.DY] = np.nan
    data[disp.CAP] = 300_000_000
    data[disp.VOL] = [600_000, 700_000, 500_000]
    data[disp.acoes.CNPJ] = ["a", "a", "b"]
    data["Preço"] = 20
    stats = disp.contar_acoes(data, load_config())
    assert stats[disp.DY] == 0
    assert stats["seis_e_capitalizacao"] == 3
    assert stats["seis_com_demais_pisos"] == 2
    assert stats["emissores_seis_com_demais_pisos"] == 1
    with pytest.raises(ValueError):
        disp.contar_acoes(data.fillna(0), load_config())


def test_taxas_nao_inventadas_e_fundo_sem_retorno_pode_passar():
    data = pd.DataFrame({
        "FUNDOS": ["AAAA11", "BBBB11", "CCCC11"],
        "P/VP": 1, disp.LIQ: 200_000, disp.fiis.EQUITY: 100_000_000,
        disp.fiis.YIELD: [0.004, 0.005, 0.003], disp.fiis.RETURN: [0.1, np.nan, 0.1],
        "dy_12m_preco": [np.nan, 0.006, 0.002], "ret_preco": 0.2,
        "TAX. ADMINISTRAÇÃO": np.nan, "TAX. PERFORMANCE": np.nan, "adm_texto": 0.01,
    })
    stats = disp.contar_fundos(data, load_config())
    assert stats["elegiveis_patrimonial"] == 2
    assert stats["top_cinco_patrimonial"] == 1
    assert stats["elegiveis_preco_estimado"] == 1
    assert stats["adm_texto_sem_validacao"] == 3
    assert stats["TAX. ADMINISTRAÇÃO"] == stats["TAX. PERFORMANCE"] == 0
    data["TAX. PERFORMANCE"] = 0
    with pytest.raises(ValueError):
        disp.contar_fundos(data, load_config())

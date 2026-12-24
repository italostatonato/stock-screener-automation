"""Unidades de negociação para o ML. Não altera preços observados nem o Radar.

As datas de corte abaixo são as PRIMEIRAS COLETAS já na nova unidade. Uma
coleta matinal pode trazer o fechamento anterior mesmo no dia ex. Evidências,
datas ex e ressalvas em research/radar/ML_AUDITORIA.md.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd


# (ticker, primeira coleta pós-evento, unidades antigas, unidades novas).
# O valor 1:1 só dispensa a quarentena para oscilações conferidas na B3.
UNIT_CHANGES = (
    ("AZTE3", "2026-07-10", 10, 1),
    ("RDLI11", "2026-07-10", 1, 1),   # preço ex-amortização, sem ajuste de caixa
    ("VVRI11", "2026-07-17", 1, 10),
    ("CTAX3", "2026-08-03", 5000, 1500),
    ("ORVR3", "2026-08-12", 1, 4),
    ("LUPA3", "2026-08-17", 10, 1),
    ("TOKY3", "2026-08-30", 20, 1),
    ("BTYU11", "2026-09-01", 100, 1),
    ("JFEN3", "2026-09-21", 5, 1),
    ("ENJU3", "2026-10-12", 10, 1),
    ("RCSL3", "2026-10-12", 4, 1),
    ("RCSL4", "2026-10-12", 4, 1),
    ("PDGR3", "2026-10-19", 1, 1),   # queda genuína, mesma distribuição
    ("SEQL3", "2026-11-09", 150, 1),
    ("TCSA3", "2026-11-09", 10, 1),
    ("FASA3", "2026-11-30", 37, 1),
)


def mark_price_units(frame: pd.DataFrame, ticker: str, day: str, price: str) -> None:
    """Recebe ativos ordenados por ticker/data. Só usa transições passadas."""
    symbols, dates = frame[ticker], frame[day]
    factor = pd.Series(1.0, index=frame.index)
    reviewed = pd.Series(False, index=frame.index)
    for code, start, old, new in UNIT_CHANGES:
        mask = symbols.eq(code) & dates.ge(start)
        factor.loc[mask] *= old / new
        if old == new:
            reviewed |= symbols.eq(code) & dates.eq(start)
    frame["ML_Fator_Unidade"] = factor
    # O antigo SHOP11 foi substituído por GRAV11. Não interpretar como
    # cota do FII a série de mesmo nome que passa a indicar milhares de R$.
    invalid = symbols.eq("SHOP11") & dates.ge("2026-08-31")
    comparable = frame[price] / factor
    ratio = comparable / comparable.groupby(symbols).shift()
    # Triagem de descontinuidade, jamais inferência de um fator ou winsorização.
    unresolved = (ratio.ge(4) | ratio.le(0.25)) & ~reviewed & ~invalid
    if unresolved.any():
        logging.getLogger(__name__).warning(
            "ML: revisar transições de unidade em quarentena: %s",
            frame.loc[unresolved, [ticker, day]].to_dict("records"),
        )
    frame["ML_Preco_Invalido"] = invalid
    frame["ML_Quebra_Pendente"] = unresolved
    frame["ML_Segmento"] = (unresolved | invalid).groupby(symbols).cumsum()


def add_targets(frame, ticker, day, price, horizons):
    """Primeira coleta da classe em ou após D+h. Não troca a saída por ativo."""
    result = frame.sort_values([ticker, day]).reset_index(drop=True)
    if "ML_Fator_Unidade" not in result:
        mark_price_units(result, ticker, day, price)
    calendar = pd.DatetimeIndex(result[day].unique()).sort_values()
    keys = pd.MultiIndex.from_frame(result[[ticker, day]])
    for horizon in horizons:
        target = result[day] + np.timedelta64(int(horizon), "D")
        ix = calendar.get_indexer(target, method="backfill")
        end = pd.Series(calendar.take(ix, fill_value=pd.NaT), index=result.index)
        # Coleta semanal. Além de seis dias de espera seria outra semana.
        end = end.where((end - target).dt.days.le(6))
        destination = keys.get_indexer(pd.MultiIndex.from_arrays([result[ticker], end]))
        future = result.reindex(destination).reset_index(drop=True)
        same_unit = result.ML_Segmento.eq(future.ML_Segmento)
        comparable = same_unit & ~result.ML_Preco_Invalido & future.ML_Preco_Invalido.eq(False)
        multiplier = result.ML_Fator_Unidade / future.ML_Fator_Unidade
        adjusted = (future[price] / result[price]) * multiplier - 1
        result[f"Preco_Futuro_{horizon}d"] = future[price]
        result[f"Data_Futura_{horizon}d"] = future[day]
        result[f"ML_Multiplicador_{horizon}d"] = multiplier.where(comparable)
        result[f"Retorno_Futuro_{horizon}d"] = adjusted.where(comparable & np.isfinite(adjusted))
    return result.sort_values([day, ticker]).reset_index(drop=True)

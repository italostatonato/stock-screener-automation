"""Controles de cálculo do DY, em separado do piloto principal."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

from research.radar import fiis, proventos as p, replay
from research.radar.replay import DATE, PRICE, rank
from src.config import load_config


def compound_panel():
    # Reusar as mesmas chaves e denominadores. Apenas o agregador mensal muda.
    docs, _ = p.read_archive(p.BASE / "g20.zip")
    simple = pd.read_parquet(p.BASE / "fiis.parquet")
    prices = pd.read_parquet(fiis.B3 / "prices.parquet",
                             columns=["Data", "Ticker", "ISIN", "DISMES", "ESPECI", PRICE])
    prices["Data"] = prices.Data.dt.strftime("%Y-%m-%d")
    sessions = sorted(prices.Data.unique())
    panel = p.evaluate(simple.drop(columns=["vinculo", "bruto", "motivo", "alerta", "defasado",
                                            "restrito", "natureza_dy"]),
                       "fiis", docs, prices.groupby("ISIN", sort=False),
                       dict(zip(sessions[1:], sessions)), {}, compound=True)
    if not panel.bruto.isna().equals(simple.bruto.isna()):
        raise ValueError("Comparação com populações diferentes")
    if (panel.bruto + 1e-12 < simple.bruto).any():
        raise ValueError("Composição inferior à soma de valores positivos")
    panel["simples"] = simple.bruto
    return panel


def alternatives(cls, left, right):
    if cls == "fiis":
        yield "media_mensal", right.simples
        yield "composto_dividido_por_12", right.bruto
        yield "arredonda_acumulado_primeiro", (right.bruto * 12).round(4) / 12
    else:
        yield "ultimo_pregao", right.bruto
        yield "preco_da_coleta", right.bruto * right["Preço"] / left["Preço"].where(left["Preço"].gt(0))


def measure(panel, cls, cfg):
    key, factor = p.ID[cls], p.Y[cls]
    observations = []
    for day, block in panel.groupby(DATE):
        if not (replay.LAKE / day).exists() or (cls == "acoes" and day < "2026-08-26"):
            continue
        old, _ = replay.load_frame(day, cls, None, cfg)
        if old is None:
            continue
        left = old[old[key].isin(block[key]) & ~old[key].duplicated(False)].reset_index(drop=True)
        right = block.set_index(key, verify_integrity=True).loc[left[key]].reset_index()
        variants = dict(alternatives(cls, left, right))
        valid = pd.DataFrame(variants).notna().all(axis=1) & left[factor].notna()
        actual = left.loc[valid, factor]
        original = rank(left[valid], cls, cfg)
        for name, estimate in variants.items():
            # No lake, os percentuais de texto têm duas casas antes da normalização.
            value = estimate[valid].round(4)
            changed = rank(left[valid].assign(**{factor: value}), cls, cfg)
            err = 100 * (value - actual).abs()
            observations.append(dict(data=day, classe=cls, hipotese=name, pares=len(actual),
                                     iguais=err.le(1e-6).sum(), erro_pp=err.mean(),
                                     erro_mediano_pp=err.median(), p95_pp=err.quantile(.95),
                                     elegiveis_originais=len(original[2]), elegiveis=len(changed[2]),
                                     filtro_muda=len(set(original[2][key]) ^ set(changed[2][key])),
                                     **replay.compare(original, changed, cls)))
    return observations


def main():
    logging.getLogger("src.filters").setLevel(logging.ERROR)
    cfg = load_config()
    fund = compound_panel()
    rows = measure(fund, "fiis", cfg)
    rows += measure(pd.read_parquet(p.BASE / "acoes.parquet"), "acoes", cfg)
    pd.DataFrame(rows).to_csv(p.OUTPUT / "proventos_hipoteses.csv", index=False, float_format="%.9g")
    print("controles", len(rows), flush=True)
    # Hipótese exploratória com a precisão de exibição. Nunca sobrescreve carteiras.
    fund["bruto"] = fund.bruto.round(4)
    fund[fiis.YIELD] = fund.bruto
    result = pd.DataFrame(p.parity(fund, "fiis", cfg))
    result.to_csv(p.OUTPUT / "proventos_paridade_composto.csv", index=False, float_format="%.9g")
    weekly = []
    for day, df in fund[fund.segunda].groupby(DATE):
        top, _, eligible = rank(df, "fiis", cfg)
        weekly.append(dict(data=day, dy=df.bruto.count(), elegiveis=len(eligible),
                           top=len(top), corte=top.Score.iloc[19] if len(top) >= 20 else np.nan))
    pd.DataFrame(weekly).to_csv(p.OUTPUT / "proventos_semanas_composto.csv", index=False)
    print("semanas", len(weekly))


if __name__ == "__main__":
    main()

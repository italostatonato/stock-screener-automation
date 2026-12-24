"""Sensibilidade a devoluções de capital. As variantes nunca alimentam o backfill."""
from __future__ import annotations

from collections import defaultdict
import logging

import numpy as np
import pandas as pd

from research.radar import proventos as p, replay
from research.radar.replay import DATE, PRICE, rank
from src.config import load_config


def reclassify(doc, old, new, scale=1.):
    """Hipótese de mensuração apenas. O original permanece inalterado."""
    return {**doc, "proventos": [
        {**row, "tipo": new, "valor": row["valor"] * scale}
        if row["tipo"] == old else row for row in doc["proventos"]
    ]}


def estimate(day, cls, block, docs, prices):
    key = p.ID[cls]
    start, end = p.bounds(day, cls == "acoes")
    results = defaultdict(list)
    for row in block.to_dict("records"):
        ticker = row[key]
        doc = docs.get(ticker)
        if cls == "acoes":
            if not doc:
                continue
            changed = reclassify(doc, "REST CAP DIN", "DIV")
            for label, variant, cutoff in [
                ("div_jcp", doc, end),
                ("caixa_com_restituicao", changed, end),
                ("caixa_antes_do_fechamento", changed, row["dia_preco"]),
                ("caixa_mais_rendimentos", reclassify(changed, "REND", "DIV"), end),
            ]:
                amount, _ = p.stock_amount(variant, start, cutoff, row["dia_preco"], row["ISIN"])
                results[label].append((ticker, amount / row["Preço"]))
        else:
            if not doc and ticker.endswith("11B"):
                doc = docs.get(ticker[:-1])
            if not doc:
                continue
            doc = p.supplement(doc, row["ISIN"])
            for label, variant in [("rendimento", doc),
                                   ("caixa_com_amortizacao", reclassify(doc, "AMORT", "REND"))]:
                value, _ = p.fund_mean(variant, start, end, prices[row["ISIN"]], day, compound=True)
                results[label].append((ticker, value))
    return pd.DataFrame({k: dict(samples) for k, samples in results.items()})


def compare(cls, cfg, docs, prices):
    key, factor = p.ID[cls], p.Y[cls]
    panel = pd.read_parquet(p.BASE / f"{cls}.parquet")
    for day, group in panel[panel.bruto.notna()].groupby(DATE):
        if not (replay.LAKE / day).exists() or (cls == "acoes" and day < "2026-08-26"):
            continue
        old, _ = replay.load_frame(day, cls, None, cfg)
        left = old.loc[~old[key].duplicated(False)].set_index(key)
        variants = estimate(day, cls, group, docs, prices)
        matched = variants.join(left[[factor]], how="inner").dropna()
        source = left.loc[matched.index].rename_axis(key).reset_index()
        base = rank(source, cls, cfg)
        origin = matched[factor].round(4)
        primary = matched.iloc[:, 0].round(4)
        for name in variants:
            values = matched[name].round(4)
            altered = values.ne(primary)
            trial = rank(source.assign(**{factor: values.to_numpy()}), cls, cfg)
            yield dict(data=day, classe=cls, hipotese=name, pares=len(values),
                       iguais=values.eq(origin).sum(), afetados=altered.sum(),
                       acertos_novos=(altered & values.eq(origin)).sum(),
                       acertos_perdidos=(altered & primary.eq(origin)).sum(),
                       erro_medio_pp=100 * (values - origin).abs().mean(),
                       filtros_alterados=len(set(base[2][key]) ^ set(trial[2][key])),
                       **replay.compare(base, trial, cls))


def main():
    logging.getLogger("src.filters").setLevel(logging.ERROR)
    cfg = load_config()
    docs, _ = p.read_archive(p.BASE / "g20.zip")
    prices = pd.read_parquet(p.fiis.B3 / "prices.parquet", columns=["ISIN", "Data", "Ticker", PRICE])
    prices = prices[prices.Data.ge("2025-07-01")].drop_duplicates(["ISIN", "Data"], keep=False)
    by_isin = {k: dict(zip(v.Data.dt.strftime("%Y-%m-%d"), v[PRICE]))
               for k, v in prices.groupby("ISIN")}
    rows = [row for cls in p.START for row in compare(cls, cfg, docs, by_isin)]
    pd.DataFrame(rows).to_csv(p.OUTPUT / "proventos_naturezas.csv", index=False, float_format="%.9g")


if __name__ == "__main__":
    main()

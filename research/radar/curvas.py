"""Sensibilidade sobre datas comuns do lake. Saídas não publicáveis nem investíveis."""
import json
from pathlib import Path

import pandas as pd

from src.backtest_engine import run_portfolio_backtest
from research.radar.replay import CACHE, LAKE, PRICE, ID


def simulate(root):
    replay = pd.read_parquet(root / "recalculado.parquet")
    yahoo = pd.read_parquet("data/backtest/adjusted_prices.parquet")
    # A coluna é o contrato do motor. B3 permanece explicitamente sem ajuste.
    b3 = pd.read_parquet(CACHE / "b3/prices.parquet", columns=["Ticker", "Data", PRICE],
                         filters=[("Data", ">=", pd.Timestamp("2026-07-01"))])
    b3 = b3.rename(columns={PRICE: "Adjusted_Close"}).assign(Fonte="B3_SEM_AJUSTE")
    out = []
    for cls, key in ID.items():
        original = []
        for path in sorted(LAKE.glob(f"*/top_{cls}.parquet")):
            top = pd.read_parquet(path)
            if len(top) == 20 and top[key].nunique() == 20:
                original.append(pd.DataFrame(dict(Ticker=top[key], Data_Carteira=path.parent.name)))
        old = pd.concat(original, ignore_index=True)
        for source, prices in [("B3_SEM_AJUSTE", b3), ("YAHOO_AJUSTADO", yahoo)]:
            end = pd.Timestamp(prices.Data.max())
            dates = set(d for d in old.Data_Carteira if pd.Timestamp(d) < end)
            df = replay[replay.classe.eq(cls) & replay.data.isin(dates)]
            if set(df.data) != dates or not df.groupby("data").ticker.nunique().eq(20).all():
                raise ValueError("Datas ou composição incompletas")
            newer = df.rename(columns={"data": "Data_Carteira", "ticker": "Ticker"})
            for scenario, frame in [("OBSERVADO", old[old.Data_Carteira.isin(dates)]),
                                    ("RECALCULO_COLETA", newer)]:
                kind = "ACAO" if cls == "acoes" else "FII"
                benchmark = {"IBOV": "^BVSP"} if cls == "acoes" else {"IFIX_PROXY": "XFIX11"}
                periods, curve, stats = run_portfolio_backtest(
                    frame.assign(Tipo=kind), prices, kind, end_date=end,
                    benchmark_tickers=benchmark if source == "YAHOO_AJUSTADO" else None,
                )
                stats.pop("metodologia")
                meta = dict(classe=cls, serie=scenario, precos=source, sinais=len(dates),
                            natureza="SIMULACAO_RETROSPECTIVA", publicavel=False)
                for what, data in [("periodos", periods), ("curva", curve)]:
                    data.assign(**meta).to_parquet(root / f"{what}_{cls}_{scenario}_{source}.parquet",
                                                  index=False)
                out.append(dict(**meta, **stats))
    (root / "sensibilidade.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8")


if __name__ == "__main__":
    simulate(CACHE / "confronto/0000_9999")

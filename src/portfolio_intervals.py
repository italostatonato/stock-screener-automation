"""Variação observada nas coletas originais, sem preencher saídas ausentes."""
from pathlib import Path

import pandas as pd

from .ml_events import mark_price_units


def observed_intervals(data_dir, cutoff):
    root = Path(data_dir)
    source = root / "backtest/carteiras_historicas.parquet"
    if not source.exists():
        return {}
    portfolios = pd.read_parquet(source)
    if not {"Data_Carteira", "Tipo", "Ticker"}.issubset(portfolios.columns):
        return {}
    portfolios["Data_Carteira"] = pd.to_datetime(portfolios.Data_Carteira).dt.strftime("%Y-%m-%d")
    groups = portfolios.groupby(["Tipo", "Data_Carteira"]).Ticker.agg(list).to_dict()
    days = sorted(day for kind, day in groups
                  if kind == "ACAO" and ("FII", day) in groups and day <= cutoff)
    result = {}
    for kind, cls, ticker, price in [
        ("ACAO", "acoes", "Ação", "Preço"),
        ("FII", "fiis", "FUNDOS", "PREÇO ATUAL (R$)"),
    ]:
        path = root / f"ml/historico_{cls}.parquet"
        if not path.exists():
            return {}
        q = pd.read_parquet(path)
        if not {"Data_Execucao", ticker, price}.issubset(q.columns):
            return {}
        q["Data_Execucao"] = pd.to_datetime(q.Data_Execucao).dt.strftime("%Y-%m-%d")
        q = q[q.Data_Execucao <= cutoff].drop_duplicates([ticker, "Data_Execucao"], keep="last")
        q = q.sort_values([ticker, "Data_Execucao"]).reset_index(drop=True)
        q[price] = pd.to_numeric(q[price], errors="coerce")
        mark_price_units(q, ticker, "Data_Execucao", price)
        q["price"] = q[price].where(~q.ML_Preco_Invalido & q[price].gt(0)) / q.ML_Fator_Unidade
        matrix = q.pivot(index=ticker, columns="Data_Execucao", values="price")
        segments = q.pivot(index=ticker, columns="Data_Execucao", values="ML_Segmento")
        rows = []
        for a, b in zip(days, days[1:]):
            names = sorted(set(groups[kind, a]))
            values = matrix.reindex(index=names, columns=[a, b])
            units = segments.reindex(index=names, columns=[a, b])
            returns = (values[b] / values[a] - 1).where(units[a].eq(units[b]))
            valid = int(returns.count())
            row = dict(inicio=a, fim=b, cobertura=valid,
                       retorno=round(returns.mean(), 12) if valid == len(names) == 20 else None)
            if row["retorno"] is None:
                row["falhas"] = list(returns[returns.isna()].index) or ["composição incompleta"]
            rows.append(row)
        result[cls] = rows
    return result

"""Mesma carteira e janela para desempenho histórico, agregado e campeões."""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.ml_horizons import predictions_for_horizon


MODEL_SCORE_COLUMNS = {
    "score_top": "Score Top",
    "score_ridge": "Ridge",
    "score_random_forest": "Random Forest",
    "score_extra_trees": "Extra Trees",
    "score_xgboost": "XGBoost",
    "score_lightgbm": "LightGBM",
    "score_catboost": "CatBoost",
    "score_ensemble": "Ensemble",
}
MIN_WINDOWS = 3
KEY = ["Data_Execucao", "Ticker"]
AUDIT = {"versao": 1, "previsoes_originais": True, "metrica": "variacao_preco",
         "ajuste_unidade": True, "janelas_completas": True}


def windows(predictions, dataset, tipo, ticker_col, horizon=7, top_n=20, as_of=None):
    """Fixa o Top antes de consultar o resultado. Não substitui ativos faltantes."""
    value, day = f"Retorno_Futuro_{horizon}d", f"Data_Futura_{horizon}d"
    factor = f"ML_Multiplicador_{horizon}d"
    if not {"Data_Execucao", ticker_col, value, day}.issubset(dataset):
        return [], {}
    if not {"Data_Execucao", "Ticker", "score_top"}.issubset(predictions):
        return [], {}
    pred = predictions_for_horizon(predictions, horizon)
    pred = pred[[*KEY, *[c for c in MODEL_SCORE_COLUMNS if c in pred]]].copy()
    liquidity = "Volume Diário Médio (3 meses)" if tipo == "ACAO" else "LIQUIDEZ DIÁRIA (R$)"
    fields = ["Data_Execucao", ticker_col, value, day, *[c for c in (liquidity, factor) if c in dataset]]
    actual = dataset[fields].rename(columns={ticker_col: "Ticker"})
    for frame in (pred, actual):
        frame["Data_Execucao"] = pd.to_datetime(frame["Data_Execucao"], errors="coerce").dt.normalize()
        frame["Ticker"] = frame["Ticker"].astype("string").str.strip().str.upper()
        frame.dropna(subset=KEY, inplace=True)
        frame.drop_duplicates(KEY, keep="last", inplace=True)
    actual[day] = pd.to_datetime(actual[day], errors="coerce").dt.normalize()
    actual[value] = pd.to_numeric(actual[value], errors="coerce").astype("float64")
    samples = pred.merge(actual, on=KEY, how="left", validate="one_to_one")
    if as_of is not None:
        samples = samples[samples.Data_Execucao.le(pd.Timestamp(as_of))]
    records, portfolios = [], {}
    for date, group in samples.groupby("Data_Execucao", sort=True):
        reference = date.date().isoformat()
        baseline = {}
        for column, model in MODEL_SCORE_COLUMNS.items():
            if column not in group:
                continue
            score = pd.to_numeric(group[column], errors="coerce").astype("float64")
            scored = group.assign(_score=score).loc[np.isfinite(score)]
            top = scored.sort_values(["_score", "Ticker"], ascending=[False, True]).head(top_n)
            if len(top) < top_n:
                continue
            assets = [{"ticker": t, "score": round(float(s), 2)}
                      for t, s in zip(top.Ticker, top["_score"])]
            portfolios[reference, model] = assets
            if top[day].isna().any() or top[day].nunique() != 1 or not np.isfinite(top[value]).all():
                continue
            end = top[day].iloc[0]
            if not horizon <= (end - date).days <= horizon + 6:
                continue
            result = end.date().isoformat()
            if as_of is not None and result > as_of:
                continue
            # O IC mede a seção transversal com preço na mesma saída do Top.
            valid = scored.loc[scored[day].eq(end) & np.isfinite(scored[value])]
            ic = valid[["_score", value]].corr(method="spearman").iloc[0, 1]
            mean = float(top[value].mean())
            if column == "score_top":
                baseline[result] = mean
            records.append({
                "Data_Referencia": reference, "Data_Resultado": result, "Tipo": tipo,
                "Modelo": model, "Horizonte": f"{horizon}d",
                "Ativos_Avaliados": len(valid), "Ativos_Previstos": len(scored),
                "Ativos_Top20": len(top),
                "Ativos_Sem_Liquidez_Top20": (int(top[liquidity].le(0).sum()) if liquidity in top else None),
                "Ativos_Ajustados_Top20": (int(top[factor].ne(1).sum()) if factor in top else None),
                "Retorno_Top20": mean, "Hit_Rate_Top20": float(top[value].gt(0).mean()),
                "Spearman_IC": float(ic) if pd.notna(ic) else None,
                "Alpha_vs_Score_Top": mean - baseline[result] if result in baseline else None,
                "_assets": [dict(asset, retorno=float(v)) for asset, v in zip(assets, top[value])],
            })
    records.sort(key=lambda r: (r["Data_Referencia"], r["Modelo"]))
    return records, portfolios


def history(records):
    return [{k: v for k, v in row.items() if k != "_assets"} for row in records]


def summarize(records):
    if not records:
        return pd.DataFrame()
    result = pd.DataFrame(records).groupby(["Tipo", "Modelo", "Horizonte"], as_index=False).agg(
        Janelas_Validas=("Data_Referencia", "size"),
        Janelas_Alpha=("Alpha_vs_Score_Top", "count"),
        Retorno_Medio_Top20=("Retorno_Top20", "mean"),
        Hit_Rate_Top20=("Hit_Rate_Top20", "mean"),
        Spearman_IC=("Spearman_IC", "mean"),
        Alpha_vs_Score_Top=("Alpha_vs_Score_Top", "mean"),
    )
    result["Status"] = np.where(result.Janelas_Validas.ge(MIN_WINDOWS), "Ativo", "Aquecendo")
    return result


def champion(records, portfolios, as_of):
    """Compara apenas janelas comuns aos modelos e à referência."""
    if not as_of:
        return {}
    realized = {}
    for row in records:
        key = (row["Data_Referencia"], row["Data_Resultado"])
        if key[1] <= as_of:
            realized.setdefault(row["Modelo"], {})[key] = row
    baseline = realized.get("Score Top", {})
    candidates = {m: r for m, r in realized.items()
                  if m != "Score Top" and len(r.keys() & baseline.keys()) >= MIN_WINDOWS}
    if not candidates:
        return {}
    common = sorted(set(baseline).intersection(*candidates.values()))
    if len(common) < MIN_WINDOWS:
        return {}
    alphas = {m: float(np.median([r[k]["Alpha_vs_Score_Top"] for k in common]))
              for m, r in candidates.items()}
    leader = min(alphas, key=lambda m: (-alphas[m], m))
    start, end = common[-1]
    last = realized[leader][start, end]
    assets = portfolios.get((as_of, leader))
    return {
        "modelo": leader, "janelas_validas": len(common), "alpha_mediano": alphas[leader],
        "atual": {"data_previsao": as_of, "ativos": assets} if assets else None,
        "realizada": {"data_previsao": start, "data_resultado": end,
                      "retorno": last["Retorno_Top20"], "ativos": last["_assets"],
                      "retorno_score_top": baseline[start, end]["Retorno_Top20"]},
    }

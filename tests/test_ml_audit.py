"""Regressão de unidade, composição fixa da carteira e revisões do dashboard."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.dataset_builder import _add_basic_features, _add_future_returns
from src.ml_confidence import build_ml_confidence_summary
from src.ml_metrics import summarize, windows
from src.ml_models import _feature_columns, SPECS


def targets(ticker, dates, prices, horizons=(7,)):
    frame = pd.DataFrame({"Ação": ticker, "Data_Execucao": pd.to_datetime(dates), "Preço": prices})
    args = ("Ação", "Data_Execucao", "Preço")
    return _add_future_returns(_add_basic_features(frame, *args), *args, horizons)


@pytest.mark.parametrize("ticker,entry,exit_,factor", [
    ("SEQL3", .04, 6.25, 150),
    ("TCSA3", .57, 5.42, 10),
])
def test_prices_reconciled_at_first_post_event_snapshot(ticker, entry, exit_, factor):
    frame = targets([ticker] * 3, ["2026-11-02", "2026-11-09", "2026-11-16"], [entry, exit_, exit_])
    expected = exit_ / (factor * entry) - 1
    assert frame.loc[0, "Preço"] == entry
    assert frame.loc[0, "Preco_Futuro_7d"] == exit_
    assert frame.loc[0, "Retorno_Futuro_7d"] == pytest.approx(expected)
    assert frame.loc[1, "Retorno_Desde_Snapshot_Anterior"] == pytest.approx(expected)
    assert frame.loc[1, "Retorno_Futuro_7d"] == pytest.approx(0)
    assert pd.isna(frame.loc[2, "Retorno_Futuro_7d"])
    features = _feature_columns(frame, SPECS["acoes"], "Retorno_Futuro_7d")
    assert not any(c.startswith(("ML_", "Retorno_Futuro", "Data_Futura", "Preco_Futuro")) for c in features)


def test_forward_split_and_partial_reversal_apply_to_all_intervals():
    v = targets(["VVRI11"] * 3, ["2026-07-10", "2026-07-17", "2026-08-10"],
                [80, 8, 9], (7, 30))
    assert v.loc[0, "Retorno_Futuro_7d"] == pytest.approx(0)
    assert v.loc[0, "Retorno_Futuro_30d"] == pytest.approx(.125)
    c = targets(["CTAX3"] * 2, ["2026-07-27", "2026-08-03"], [.45, 1.5])
    assert c.loc[0, "Retorno_Futuro_7d"] == pytest.approx(0)


def test_unknown_unit_quarantines_crossings_without_capping_verified_losses():
    d = targets(["TEST3"] * 3, ["2027-01-04", "2027-01-11", "2027-01-18"], [1, 150, 151], (7, 14))
    assert d.loc[1, "ML_Quebra_Pendente"]
    assert d.loc[0, ["Retorno_Futuro_7d", "Retorno_Futuro_14d"]].isna().all()
    assert pd.isna(d.loc[1, "Retorno_Desde_Snapshot_Anterior"])
    assert d.loc[1, "Retorno_Futuro_7d"] == pytest.approx(151 / 150 - 1)
    genuine = targets(["PDGR3"] * 2, ["2026-10-12", "2026-10-19"], [1.2, .25])
    assert genuine.loc[0, "Retorno_Futuro_7d"] == pytest.approx(.25 / 1.2 - 1)
    stale = targets(["SHOP11"] * 2, ["2026-08-24", "2026-08-31"], [36.5, 2802.97])
    assert pd.isna(stale.loc[0, "Retorno_Futuro_7d"])


def test_missing_security_on_result_day_must_not_use_later_snapshot():
    d = targets(["A", "B", "B", "A"], ["2026-01-01", "2026-01-01", "2026-01-08", "2026-01-09"],
                [10, 20, 21, 11])
    assert pd.isna(d.loc[0, "Retorno_Futuro_7d"])
    assert d.loc[1, "Retorno_Futuro_7d"] == pytest.approx(.05)


def test_no_replacement_by_survivor_and_no_lookahead():
    symbols = [f"T{i:02d}" for i in range(21)]
    pred = pd.DataFrame({"Data_Execucao": "2026-01-01", "Horizonte": "7d", "Ticker": symbols,
                         "score_top": 1., "score_ridge": range(21)})
    actual = pd.DataFrame({"Data_Execucao": "2026-01-01", "Data_Futura_7d": "2026-01-08",
                           "Ação": symbols, "Retorno_Futuro_7d": pd.Series([pd.NA] + [.1]*20, dtype="Float64")})
    assert not windows(pred, actual, "ACAO", "Ação", as_of="2026-01-07")[0]
    rows, assets = windows(pred, actual, "ACAO", "Ação", as_of="2026-01-08")
    assert assets["2026-01-01", "Score Top"][0]["ticker"] == symbols[0]
    assert len(rows) == 1 and rows[0]["Modelo"] == "Ridge"
    assert rows[0]["Alpha_vs_Score_Top"] is None
    assert summarize(rows).iloc[0].Janelas_Alpha == 0
    actual.loc[1, "Data_Futura_7d"] = "2026-01-09"
    assert not windows(pred, actual, "ACAO", "Ação", as_of="2026-01-09")[0]


def test_confidence_cannot_read_later_dates_or_mature_with_one_window(tmp_path):
    (tmp_path / "index.json").write_text('["2027-01-01", "2026-01-01"]')
    s = build_ml_confidence_summary(
        [{"Modelo": "Ridge", "Horizonte": "7d", "Janelas_Validas": 1, "Hit_Rate_Top20": 1.}],
        tmp_path, horizon_days=7, as_of="2026-01-08",
    )
    assert s["ultimo_snapshot"] == "2026-01-01"
    assert s["confiabilidade_preditiva_pct"] == 0


def test_overlay_integrity_and_observed_prediction_ranking():
    docs = Path("docs/data")
    audit = docs / "ml-audit"
    index = json.loads((audit / "index.json").read_text(encoding="utf8"))
    for day in index:
        patch = json.loads((audit / f"{day}.json").read_text(encoding="utf8"))
        assert set(patch) == {"data", "modelos_ml"} and patch["data"] == day
        corrected = patch["modelos_ml"]
        assert corrected["confiabilidade"]["ultimo_snapshot"] == day
        assert all(r["Data_Resultado"] <= day and r["Ativos_Top20"] == 20
                   for r in corrected["performance_historica"])
        if "ranking" in corrected:
            original = json.loads((docs / f"{day}.json").read_text(encoding="utf8"))["modelos_ml"]
            for cls in ("acoes", "fiis"):
                def immutable(records):
                    return [{k: v for k, v in row.items() if k == "Ticker" or k.startswith(("score_", "retorno_esperado_7d"))}
                            for row in records]
                assert immutable(original["ranking"][cls]) == immutable(corrected["ranking"][cls])
        if day >= "2026-11-09":
            ref = {r["Modelo"]: r for r in corrected["performance_historica"]
                   if r["Tipo"] == "ACAO" and r["Data_Referencia"] == "2026-11-02"}
            for name, original in [("LightGBM", 8.236349766126844), ("Random Forest", 8.238286689722113),
                                   ("XGBoost", 8.2048703561779), ("CatBoost", 8.224633672731263)]:
                delta = (6.25 / .04 * (1 - 1/150) + 5.42 / .57 * (1 - 1/10)) / 20
                assert ref[name]["Ativos_Ajustados_Top20"] == 2
                np.testing.assert_allclose(ref[name]["Retorno_Top20"], original - delta)


def test_fasa3_first_new_unit_and_five_models():
    q = targets(["FASA3"] * 2, ["2026-11-23", "2026-11-30"], [.22, 5.77])
    assert q.loc[0, "Retorno_Futuro_7d"] == pytest.approx(5.77/(37*.22)-1)
    payload = json.loads(Path("docs/data/ml-audit/2026-12-21.json").read_bytes())
    affected = {r["Modelo"] for r in payload["modelos_ml"]["performance_historica"]
                if r["Data_Referencia"] == "2026-11-23" and r["Tipo"] == "ACAO"
                and r["Ativos_Ajustados_Top20"]}
    assert affected == {"Ensemble", "CatBoost", "LightGBM", "Random Forest", "XGBoost"}

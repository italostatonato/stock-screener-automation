"""Reconstrói apenas derivados de ML. Por padrão escreve só no cache ignorado.

python -m scripts.rebuild_ml_audit
python -m scripts.rebuild_ml_audit --simulate
python -m scripts.rebuild_ml_audit --apply
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile

import pandas as pd

from src.dataset_builder import build_ml_dataset
from src.exporter import _apply_ml_prediction_guardrails, _mark_immature_ml_performance, _ordered_performance
from src.ml_confidence import add_confidence_to_performance_records, build_ml_confidence_summary
from src.ml_metrics import AUDIT, champion, history, summarize, windows

CLASSES = {
    "acoes": ("ACAO", "Ação", "Preço"),
    "fiis": ("FII", "FUNDOS", "PREÇO ATUAL (R$)"),
}
ML = Path("data/ml")
DOCS = Path("docs/data")
CACHE = Path(".radar-cache/ml-audit")
END = "2026-12-21"


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n",
                    encoding="utf-8", newline="\n")


def replace(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if source.read_bytes() == destination.read_bytes():
            return
        digest = sha256(destination.read_bytes()).hexdigest()
        backup = CACHE / "originais" / digest / destination.name
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            copyfile(destination, backup)
        if sha256(backup.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Falha ao preservar {destination}")
    with NamedTemporaryFile(dir=destination.parent, delete=False) as temp:
        temp.write(source.read_bytes())
    Path(temp.name).replace(destination)


def overlay(d, original, samples, portfolios):
    rows = [r for r in samples if r["Data_Resultado"] <= d]
    performance = _ordered_performance(summarize(rows))
    confidence = build_ml_confidence_summary(performance, DOCS, horizon_days=7, as_of=d)
    performance = _mark_immature_ml_performance(add_confidence_to_performance_records(performance, confidence))
    model = {
        "auditoria": AUDIT.copy(),
        "performance_historica": history(rows),
        "performance": performance, "confiabilidade": confidence,
        "carteiras_campeas": {
            key: champion([r for r in rows if r["Tipo"] == cls], portfolios[key], d)
            for key, (cls, _, _) in CLASSES.items()
        },
    }
    # O ranking permanece o emitido. Só recalcular campos de exibição quando
    # mudarem as janelas disponíveis para a projeção, sem reordenar ativos.
    ranking = original.get("ranking", {})
    if any("janelas_validas_modelo" in r for group in ranking.values() for r in group):
        refreshed = {key: _apply_ml_prediction_guardrails(group, performance)
                     for key, group in ranking.items()}
        if ranking != refreshed:
            model["ranking"] = refreshed
    return {"data": d, "modelos_ml": model}


def simulate(key, dataset, predictions):
    """Experimento isolado no último dia. Sem append ao registro de previsões."""
    from src.ml_models import SPECS, _train_predict_models
    from src.ml_metrics import MODEL_SCORE_COLUMNS

    forecast = _train_predict_models(dataset, SPECS[key], 7)
    forecast.to_parquet(CACHE / f"simulacao_{key}.parquet", index=False)
    observed = predictions.loc[predictions.Data_Execucao.eq(END) & predictions.Horizonte.eq("7d")]
    print(key, "comparação retrospectiva, interseção Top 20")
    for col, name in MODEL_SCORE_COLUMNS.items():
        if forecast[col].notna().sum() >= 20 and observed[col].notna().sum() >= 20:
            print(name, len(set(forecast.nlargest(20, col).Ticker) & set(observed.nlargest(20, col).Ticker)))


def rebuild(apply=False, simulate_latest=False):
    dates = sorted(json.loads((DOCS / "index.json").read_text(encoding="utf-8")))
    if not dates or dates[-1] != END:
        raise ValueError("Regeneração desta auditoria requer o índice da revisão de 21/12/2026.")
    staged = CACHE / "regenerated"
    samples, portfolios, outputs = [], {}, []
    for key, (cls, ticker, price) in CLASSES.items():
        dataset_path = ML / f"dataset_{key}.parquet"
        dataset = build_ml_dataset(str(ML / f"historico_{key}.parquet"), str(staged / dataset_path),
                                   ticker, "Data_Execucao", price, key)
        pred = pd.read_parquet(ML / f"model_predictions_{key}.parquet")
        if dataset.Data_Execucao.max() != pd.Timestamp(END) or pd.to_datetime(pred.Data_Execucao).max() != pd.Timestamp(END):
            raise ValueError(f"Datas de {key} não correspondem a {END}")
        rows, portfolios[key] = windows(pred, dataset, cls, ticker, as_of=END)
        if not rows:
            raise ValueError(f"Sem janelas para {key}")
        if simulate_latest:
            simulate(key, dataset, pred)
        samples.extend(rows)
        outputs.append(dataset_path)
        print(key, len(dataset), "linhas,", len(rows), "janelas-modelo")
    performance = ML / "model_performance.parquet"
    summarize(samples).to_parquet(staged / performance, index=False)
    outputs.append(performance)
    # Evidência local da composição completa. Não replica preços ou brutos nos overlays.
    dump(CACHE / "carteiras.json", samples)
    index = []
    for d in dates:
        source = json.loads((DOCS / f"{d}.json").read_text(encoding="utf-8"))
        original = source.get("modelos_ml") or {}
        if original.get("horizonte_principal") != "7d":
            continue
        if not original.get("performance_historica") and not any(
            r.get("Janelas_Validas", 0) > 0 for r in original.get("performance", [])
        ):
            continue
        if source.get("data") != d:
            raise ValueError(f"Snapshot inválido para {d}")
        path = DOCS / "ml-audit" / f"{d}.json"
        correction = overlay(d, original, samples, portfolios)
        dump(staged / path, correction)
        outputs.append(path)
        index.append(d)
    if not index or index[-1] != END:
        raise ValueError("A última coleta precisa constar da auditoria.")
    index_path = DOCS / "ml-audit" / "index.json"
    dump(staged / index_path, index)
    outputs.append(index_path)
    if apply:
        for path in outputs:
            replace(staged / path, path)
    print(len(index), "sobreposições", "aplicadas" if apply else "em cache")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--simulate", action="store_true")
    args = parser.parse_args()
    rebuild(args.apply, args.simulate)

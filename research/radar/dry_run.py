"""Executa o pipeline de produção com entradas congeladas em diretório descartável."""
from contextlib import chdir
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd
import yaml

import main as production
from scripts.dashboard_release import latest_snapshot

ROOT = Path(__file__).resolve().parents[2]


def dry_run(date, *, experiment=None):
    snapshot = ROOT / "data/lake/snapshots" / date
    old = json.loads((ROOT / f"docs/data/{date}.json").read_bytes())
    expected = old if experiment is None else experiment["expected"]

    def load(prefix):
        if experiment is not None:
            return experiment["inputs"][prefix].copy()
        frame = pd.read_parquet(snapshot / (prefix + "_universe.parquet"))
        return frame.drop(columns=["Score", "Status", "Data_Execucao"])

    def series(records):
        frame = pd.DataFrame(records, columns=["data", "valor"])
        frame["data"] = pd.to_datetime(frame.data)
        return frame

    market = dict(old["indicadores"])
    for k in ["ipca_12m", "selic", "igpm"]:
        market[k] = series(market[k])
    benchmarks = {k: series(v) for k, v in old["benchmarks"].items()}
    cache = ROOT / ".radar-cache"
    cache.mkdir(exist_ok=True)
    cfg = yaml.safe_load((ROOT / "config.yaml").read_bytes())
    cfg["paths"]["onedrive_output_dir"] = ""
    for value in cfg["paths"].values():
        if Path(value).anchor or ".." in Path(value).parts:
            raise ValueError("Dry run exige caminhos relativos isolados")
    with TemporaryDirectory(dir=cache) as tmp, chdir(tmp):
        Path("config.yaml").write_text(yaml.safe_dump(cfg), encoding="utf8")
        with (patch.dict("os.environ", SCREENER_RAW_ARCHIVE_DIR="", SCREENER_EXCEL_OUTPUT_DIR=""),
              patch.object(production, "setup_logging"),
              patch.object(production, "current_run_date", return_value=date),
              patch.object(production, "scrape_fundsexplorer", return_value=load("fii")),
              patch.object(production, "scrape_acoes", return_value=load("acoes")),
              patch.object(production, "get_market_indicators", return_value=market),
              patch.object(production, "get_benchmarks", return_value=benchmarks),
              patch.object(production, "run_backtest", return_value={"disponivel": False}),
              patch.object(production, "run_ml_pipeline"),
              patch.object(production, "deliver_excel")):
            production.main()
        day, payload = latest_snapshot(Path("docs/data"))
        if day.isoformat() != date:
            raise ValueError("Data do JSON inesperada")
        for cls, key in (("acoes", "Ação"), ("fiis", "FUNDOS")):
            def ordered(data):
                return [(r[key], r["score"]) for r in data[cls]]
            if ordered(payload) != ordered(expected):
                raise ValueError(f"Diferença no ranking de {cls}")
        if set(payload["kpis"]) != set(expected["kpis"]) or any(
            not np.isclose(val, expected["kpis"][k], rtol=0, atol=1e-8)
            for k, val in payload["kpis"].items()
        ):
            raise ValueError("KPI divergente")
        with pd.ExcelFile(f"data/output/Top20_Ranking_{date}.xlsx") as book:
            if len([s for s in book.sheet_names if "Base Completa" in s]) != 2:
                raise ValueError("Planilha incompleta")
        print(date, "Excel, lake, JSON, dois rankings e", len(payload["kpis"]), "KPIs conferidos")
        return payload["kpis"]


if __name__ == "__main__":
    dry_run("2026-12-21")

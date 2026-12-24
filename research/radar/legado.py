"""Identifica qual das versões históricas do repositório reproduz os FIIs sintéticos."""
import importlib.util
import logging
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

import pandas as pd
import yaml

from src.filters import select_top_fiis
from src.scorer import score_fiis

SNAPSHOTS = Path("data/point_in_time/snapshots")
CACHE = Path(".radar-cache")
REVISIONS = ("84b84f8a1dbe64089f9523c9c823283d12aaf4d9", "fec31d2")


def historic(rev, directory):
    def read(path):
        return subprocess.check_output(["git", "show", f"{rev}:{path}"])

    def load(name):
        path = directory / f"{rev}-{name}.py"
        path.write_bytes(read(f"src/{name}.py"))
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    return (load("scorer").score_fiis, load("filters").select_top_fiis,
            yaml.safe_load(read("config.yaml")))


def main():
    logging.basicConfig(level=logging.ERROR)
    CACHE.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=CACHE) as folder:
        versions = {rev[:7]: historic(rev, Path(folder)) for rev in REVISIONS}
    versions["atual"] = (score_fiis, select_top_fiis, yaml.safe_load(Path("config.yaml").read_bytes()))
    records = []
    for folder in sorted(SNAPSHOTS.glob("????-??-??")):
        original = pd.read_parquet(folder / "top_fiis.parquet")
        frame = pd.read_parquet(folder / "fii_universe.parquet").drop(columns=["Score", "Status"])
        item = dict(data=folder.name, origem=len(original))
        for key, (score, select, cfg) in versions.items():
            top, _ = select(frame.assign(Score=score(frame)), cfg)
            item[key + "_n"] = len(top)
            item[key + "_confere"] = (list(zip(top.FUNDOS, top.Score)) ==
                                       list(zip(original.FUNDOS, original.Score)))
            item[key + "_comuns"] = len(set(top.FUNDOS) & set(original.FUNDOS))
        records.append(item)
    result = pd.DataFrame(records)
    result.to_csv(CACHE / "legado.csv", index=False)
    print(result.sum(numeric_only=True))


if __name__ == "__main__":
    main()

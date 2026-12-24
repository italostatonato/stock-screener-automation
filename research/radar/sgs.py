"""Sondagem de séries econômicas por década e reconciliação com o último JSON."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import time

import pandas as pd
import requests

from src.benchmark import BCB_SGS_URL, _acumular_base100, _serie_to_records

CACHE = Path(".radar-cache/sgs")
SERIES = {12: "CDI", 433: "IPCA", 189: "IGPM", 432: "selic", 13522: "ipca_12m"}
CUT = "2026-12-21"


def fetch(url, params, path):
    for attempt in range(3):
        try:
            time.sleep(0.55 + attempt * 2)
            resp = requests.get(url, params=params, timeout=(8, 35))
            if resp.status_code in (404, 406):
                return f"HTTP {resp.status_code}"
            resp.raise_for_status()
            raw = resp.json()
            if not isinstance(raw, list):
                raise ValueError("resposta não tabular")
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(resp.content)
            tmp.replace(path)
            return "ok"
        except (requests.RequestException, ValueError) as exc:
            reason = str(exc)[:100]
    return reason


def reconcile(code, data, payload):
    section = "benchmarks" if code in (12, 433, 189) else "indicadores"
    saved = payload[section][SERIES[code]]
    if not saved:
        return {"n_site": 0}
    dates = {v["data"]: v["valor"] for v in saved}
    data = data[data.data.between(min(dates), max(dates))]
    if section == "benchmarks":
        data = _acumular_base100(data)
    replay = {v["data"]: v["valor"] for v in _serie_to_records(data)}
    return dict(n_site=len(dates), n_intervalo=len(replay),
                comuns=len(dates.keys() & replay.keys()),
                iguais=sum(replay.get(k) == v for k, v in dates.items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    rows, results = [], []
    payload = json.loads(Path(f"docs/data/{CUT}.json").read_text(encoding="utf8"))
    for code, name in SERIES.items():
        frames = []
        url = BCB_SGS_URL.format(codigo=code)
        for year in range(1978, 2027, 10):
            end = min(pd.Timestamp(year + 9, 12, 31), pd.Timestamp(CUT))
            params = dict(formato="json", dataInicial=f"01/01/{year}",
                          dataFinal=end.strftime("%d/%m/%Y"))
            path = CACHE / f"{code}-{year}-{CUT}.json"
            row = dict(sgs=code, serie=name, **params)
            rows.append(row)
            if not path.exists():
                row["status"] = fetch(url, params, path) if args.download else "sem cache"
                if not path.exists():
                    print(code, year, row["status"], flush=True)
                    continue
            data = pd.DataFrame(json.loads(path.read_bytes()), columns=["data", "valor"])
            data["data"] = pd.to_datetime(data.data, format="%d/%m/%Y")
            data["valor"] = pd.to_numeric(data.valor, errors="coerce")
            if data.data.duplicated().any() or not data.data.between(f"{year}-01-01", end).all():
                raise ValueError(path)
            row.update(status="ok", sha256=sha256(path.read_bytes()).hexdigest(),
                       n=len(data), nulos=int(data.valor.isna().sum()),
                       inicio=data.data.min(), fim=data.data.max())
            if len(data):
                frames.append(data)
            print(code, year, len(data), flush=True)
        if frames:
            series = pd.concat(frames).sort_values("data")
            results.append(dict(sgs=code, serie=name, **reconcile(code, series, payload)))
    pd.DataFrame(rows).to_csv(CACHE / "sgs_fontes.csv", index=False)
    pd.DataFrame(results).to_csv(CACHE / "sgs_comparacao.csv", index=False)


if __name__ == "__main__":
    main()

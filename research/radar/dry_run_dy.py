"""Compara os dois lados de troca_so_dy pelo main() em pastas temporárias."""
from __future__ import annotations

import pandas as pd

from research.radar import proventos as p, replay
from research.radar.dry_run import ROOT, dry_run
from src.exporter import _calc_kpis


def scenario(day, replace_dy):
    inputs, expected, results = {}, {}, {}
    cfg = p.load_config()
    for cls, prefix in [("acoes", "acoes"), ("fiis", "fii")]:
        key, indicator = p.ID[cls], p.Y[cls]
        observed, _ = replay.load_frame(day, cls, None, cfg)
        candidate = pd.read_parquet(ROOT / p.BASE / f"{cls}.parquet", columns=[p.DATE, key, "bruto"])
        dy = candidate[candidate[p.DATE].eq(day)].set_index(key, verify_integrity=True).bruto
        common = observed[key].isin(dy.index) & ~observed[key].duplicated(False)
        frame = observed.loc[common].drop(columns=["Score", "Status", p.DATE]).reset_index(drop=True)
        if replace_dy:
            frame[indicator] = frame[key].map(dy)
        inputs[prefix] = frame.copy()
        top, base, _ = replay.rank(frame, cls, cfg)
        if len(top) != 20:
            raise ValueError("A comparação exige vinte posições")
        results[cls] = top, base
        expected[cls] = top[[key, "Score"]].rename(columns={"Score": "score"}).to_dict("records")
    f, a = results["fiis"], results["acoes"]
    expected["kpis"] = _calc_kpis(f[0], a[0], f[1], a[1])
    return dry_run(day, experiment=dict(inputs=inputs, expected=expected))


def main():
    day = "2026-12-21"
    observed = scenario(day, False)
    replaced = scenario(day, True)
    if observed["dy_medio_fiis_mercado"] != replaced["dy_medio_fiis_mercado"]:
        raise ValueError("O DY mensal de mercado dos FIIs deveria ficar inalterado")
    pd.DataFrame({"controle": observed, "troca_so_dy": replaced}).to_csv(
        ROOT / p.OUTPUT / "proventos_kpis.csv", index_label="indicador")


if __name__ == "__main__":
    main()

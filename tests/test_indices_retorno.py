"""Auditoria offline da lacuna do IMOB no acervo observado até 21/12/2026."""

from collections import defaultdict
import json
from pathlib import Path


DATA = Path(__file__).resolve().parents[1] / "docs" / "data"
CORTE = "2026-12-21"


def _imob():
    readings = defaultdict(list)
    sessions = set()
    dates = json.loads((DATA / "index.json").read_bytes())
    for snapshot in sorted(d for d in dates if d <= CORTE):
        data = json.loads((DATA / f"{snapshot}.json").read_bytes())
        benchmarks = data.get("benchmarks", {})
        sessions.update(row["data"] for row in benchmarks.get("IBOV", []))
        points = benchmarks.get("IMOB", [])
        assert len(points) <= 1
        for row in points:
            assert row["data"] <= snapshot
            readings[row["data"]].append((snapshot, row["valor"]))
    return readings, sessions


def test_imob_arquivo_nao_forma_serie_de_fechamentos():
    readings, sessions = _imob()
    assert (min(readings), max(readings)) == ("2026-06-26", "2026-08-28")
    assert len(readings) == 40
    assert sum(map(len, readings.values())) == 48
    conflicts = {d for d, rows in readings.items() if len({v for _, v in rows}) > 1}
    assert conflicts == {
        "2026-06-29", "2026-07-01", "2026-07-07", "2026-07-09",
        "2026-07-13", "2026-07-27", "2026-08-03", "2026-08-18",
    }
    for d in conflicts:
        assert readings[d][0][0] == d < readings[d][1][0]
    # Datas independentes dentro do acervo. Não depende de ZIPs no runner.
    in_window = {d for d in sessions if min(readings) <= d <= max(readings)}
    assert readings.keys() <= in_window
    assert in_window - readings.keys() == {
        "2026-06-30", "2026-07-08", "2026-07-10", "2026-07-31",
        "2026-08-14", "2026-08-25",
    }


def test_imob_intersecao_com_intervalos_recalculados():
    readings, _ = _imob()
    payload = json.loads((DATA / "historico" / "retornos.json").read_bytes())
    periods = [(row["inicio"], row["fim"]) for row in payload["fiis"]
               if row["inicio"] >= "2017-11-06" and row["fim"] <= CORTE]
    dates = {d for period in periods for d in period}
    unique = {d for d, rows in readings.items() if len(rows) == 1}
    assert (len(periods), len(dates)) == (476, 477)
    assert len(dates & readings.keys()) == 9
    assert len(dates & unique) == 5
    assert sum(a in unique and b in unique for a, b in periods) == 2

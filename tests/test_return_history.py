from pathlib import Path
import hashlib
import json
import subprocess

import pytest

from research.radar.retornos import interval_return
from research.radar.referencias import overnight
from src.portfolio_intervals import observed_intervals

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "docs/data/historico"


def test_confirmed_events_and_invalid_prices():
    assert interval_return(40, 10, [4]) == 0
    assert interval_return(10, 11, [1.2, .5]) == pytest.approx(-.34)
    assert interval_return(4, None, []) is None
    assert interval_return(4, 0, []) is None
    assert interval_return(4, 9, [None]) is None
    assert float(dict(overnight({"a": "1", "b": "2"}))["b"]) == 1.01


def test_release_has_strict_complete_weeks():
    raw = (PUBLIC / "simulacao.json").read_bytes()
    ranks = json.loads(raw)
    returns = json.loads((PUBLIC / "retornos.json").read_bytes())
    assert returns["ranking_sha256"] == hashlib.sha256(raw).hexdigest()
    assert returns["metodo"] == ranks["metodo"]
    indices = json.loads((PUBLIC / "indices.json").read_bytes())["series"]
    for cls, complete in [("acoes", 276), ("fiis", 471)]:
        weeks = returns[cls]
        assert [r["sinal"] for r in weeks] == sorted(ranks[cls])[:-1]
        assert sum(r["retorno"] is not None for r in weeks) == complete
        assert all(w["fim"] == v["inicio"] for w, v in zip(weeks, weeks[1:]))
        for w in weeks:
            assert w["sinal"] <= w["inicio"] < w["fim"]
            assert (w["retorno"] is None) == (w["cobertura"] < 20)
        dates = {w[k] for w in weeks for k in ("inicio", "fim")}
        for key in ("IBOV", "IFIX", "CDI"):
            assert dates <= {p["data"] for p in indices[key] if p["valor"] > 0}


def test_observed_prices_no_forward_fill():
    expected = json.loads((PUBLIC / "observados.json").read_bytes())
    assert observed_intervals(ROOT / "data", "2026-12-21") == expected
    assert [w["falhas"] for w in expected["fiis"] if w.get("falhas")] == [["RBRR11"]]


def test_mixed_and_hybrid_separate_resets_and_gaps():
    subprocess.run(["node", "-e", """
      const assert=require('node:assert/strict'), engine=require('./docs/assets/psyche/retornos.js');
      const rows=[{start:'a',end:'b',ok:true,a:.1,f:0},{start:'b',end:'c',ok:true,a:-.1,f:0},
                  {start:'c',end:'d',ok:false},{start:'d',end:'e',ok:true,a:.2,f:0}];
      const spans=k=>engine.calculate(rows,k,{},{acoes_top20:.5,fiis_top20:.5,cdi:0,ivvb11:0},[],d=>d);
      const h=spans('hibrida'), m=spans('misto');
      assert.equal(h.length,2);
      assert.equal(h[1].points[0].values[0],0);
      assert.ok(Math.abs(h[0].points.at(-1).values[0]+.5)<1e-8);
      assert.ok(Math.abs(m[0].points.at(-1).values[0]+.25)<1e-8);
    """], cwd=ROOT, check=True)

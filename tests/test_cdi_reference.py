"""Calendar and public/private linkage for the weekly DI comparator."""
from datetime import date, datetime
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from src import benchmark
from src.cdi_reference import URL, business, update_cdi, validate_archive, window

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "docs/data"
CERT = ROOT / "config-data/raw-archive-recipient.pem"
DAY = "2026-12-28"
RECEIVED = datetime.fromisoformat(DAY + "T14:12:00+00:00")
QUERY = URL + "14/12/2026&dataFinal=28/12/2026"


def fixture(tmp_path):
    docs = tmp_path / "docs/data"
    (docs / "historico").mkdir(parents=True)
    snap = json.loads((PUBLIC / f"{DAY}.json").read_bytes())
    (docs / f"{DAY}.json").write_text(json.dumps(snap))
    (docs / "index.json").write_text(json.dumps([DAY]))
    path = docs / "historico/indices.json"
    series = json.loads((PUBLIC / "historico/indices.json").read_bytes())
    series["series"]["CDI"] = [p for p in series["series"]["CDI"] if p["data"] < DAY]
    series["metadados"]["CDI"].pop("atualizacoes", None)
    path.write_text(json.dumps(series))
    return docs, tmp_path / "archive", path


def evidence():
    return [dict(data=f"{day}/12/2026", valor="0.050788") for day in [14, 15, 16, 17, 18, 21, 22, 23, 24]]


def test_raw_obtained_once_and_reconciled(tmp_path, monkeypatch):
    docs, root, path = fixture(tmp_path)
    original = json.loads(path.read_bytes())
    # This intentionally extreme end-date observation is NOT part of [21, 28).
    body = json.dumps(evidence() + [dict(data="28/12/2026", valor="9.000000")]).encode()
    calls = []

    class Clock(datetime):
        @classmethod
        def today(cls):
            return cls(2026, 12, 28)

        @classmethod
        def now(cls, tz=None):
            return RECEIVED

    def fetch(url, timeout):
        calls.append(url)
        return SimpleNamespace(raise_for_status=lambda: None, content=body, json=lambda: json.loads(body))

    monkeypatch.setattr(benchmark, "datetime", Clock)
    monkeypatch.setattr(benchmark, "BCB_SERIES", {"CDI": 12})
    monkeypatch.setattr(benchmark, "YAHOO_TICKERS", {})
    monkeypatch.setattr(benchmark.requests, "get", fetch)
    monkeypatch.setenv("GITHUB_RUN_ID", "987654")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    series = benchmark.get_benchmarks()
    raw = series["CDI"].attrs.pop("sgs12")
    assert raw == (calls[0], RECEIVED, body) and len(calls) == 1
    assert "4 taxas" in update_cdi(docs, DAY, raw, root, CERT)
    contents = json.loads(path.read_bytes())
    assert contents["series"]["CDI"].pop() == {"data": DAY, "valor": 224.098505487}
    assert contents["series"] == original["series"]
    record, = contents["metadados"]["CDI"]["atualizacoes"]
    assert record["modo"] == "coleta" and record["ultima_taxa"] == "2026-12-24"
    assert record["sha256"] == sha256(body).hexdigest()
    saved = path.read_bytes()
    assert b"9.000000" not in saved
    envelope = root / DAY / "987654-2/sgs12.zip.cms"
    assert body not in envelope.read_bytes()
    assert update_cdi(docs, DAY, raw, root, CERT) == "já registrado"
    assert path.read_bytes() == saved
    validate_archive(docs, root, DAY)
    envelope.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="divergente"):
        validate_archive(docs, root, DAY)


@pytest.mark.parametrize("fault", ["missing", "duplicate", "holiday", "unit", "revision", "conflict",
                                   "provider", "older", "later", "no_source", "no_snapshot", "wrong_date"])
def test_no_partial_write(tmp_path, fault):
    docs, root, path = fixture(tmp_path)
    before = path.read_bytes()
    rows = evidence()
    if fault == "missing":
        rows.pop(-1)
    if fault == "duplicate":
        rows.append(rows[0])
    if fault == "holiday":
        rows.append(dict(data="25/12/2026", valor="0.050788"))
    if fault == "unit":
        rows[-1]["valor"] = "NaN"
    if fault == "revision":
        rows[0]["valor"] = "0.050888"
    if fault == "conflict":
        rows[-1]["valor"] = "0.060788"
    query = QUERY.replace("sgs.12/", "sgs.11/") if fault == "provider" else QUERY
    when = RECEIVED.replace(day={"older": 27, "later": 29}.get(fault, 28))
    raw = None if fault == "no_source" else (query, when, json.dumps(rows).encode())
    if fault == "no_snapshot":
        (docs / f"{DAY}.json").write_text(json.dumps({"data": DAY, "benchmarks": {"CDI": []}}))
    if fault == "wrong_date":
        (docs / "index.json").write_text('["2026-12-21"]')
    with pytest.raises(ValueError):
        update_cdi(docs, DAY, raw, root, CERT)
    assert path.read_bytes() == before
    assert not root.exists()


def test_financial_calendar_not_equity_calendar(tmp_path):
    assert update_cdi(tmp_path, "2026-11-02", None, tmp_path, CERT) == "sem dia útil financeiro"
    assert [d.day for d in window(date(2026,12,21), date(2026,12,28))] == [21,22,23,24]
    assert [d.day for d in window(date(2026,12,28), date(2027,1,4))] == [28,29,30,31]
    assert not business(date(2027, 2, 9))
    with pytest.raises(ValueError, match="calendário"):
        business(date(2030,1,2))


def test_real_initial_release_and_original_observations():
    data = json.loads((PUBLIC / "historico/indices.json").read_bytes())
    first = data["metadados"]["CDI"]["atualizacoes"][0]
    assert first["fim"] == DAY and first["modo"] == "reconciliacao_posterior"
    assert first["ultima_taxa"] == "2026-12-24" and first["taxas"] == 4
    assert first["sha256"] == "5c3820d88c561e76ab93e05e2973ce5296d19ef0402a016ca4f730bd8d843e79"
    for name in ("IBOV", "IFIX", "CDI"):
        pairs = {row["data"]:row["valor"] for row in data["series"][name]}
        assert "2026-11-02" not in pairs
        if name == "CDI":
            assert pairs[DAY]/pairs["2026-12-21"] == pytest.approx((1+.050788/100)**4, rel=1e-11)
        else:
            assert DAY not in pairs
    validate_archive(PUBLIC, ROOT/"data/reference-archive", json.loads((PUBLIC/"index.json").read_bytes())[0])

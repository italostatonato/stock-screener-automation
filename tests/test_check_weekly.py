from datetime import date
import json
import pytest
from scripts.check_weekly import check, runs_since
from scripts.dashboard_release import snapshot_digest


def fixture(tmp_path, day="2026-12-21"):
    folder = tmp_path / "docs/data"
    folder.mkdir(parents=True)
    payload = {"data": day, "fiis": [1], "acoes": [1]}
    (folder / "index.json").write_text(json.dumps([day]))
    (folder / (day+".json")).write_text(json.dumps(payload))
    return folder, payload


@pytest.mark.parametrize("events,recover,count", [
    ([], True, 1), ([], False, 0), ([("schedule", "queued")], True, 0),
    ([("schedule", "in_progress")], True, 0), ([("schedule", "completed")], True, 1),
    ([("workflow_dispatch", "completed")], True, 0), ([("push", "completed")], True, 1),
])
def test_missing_even_if_green(tmp_path, events, recover, count):
    folder, _ = fixture(tmp_path)
    sent = []

    def query(start):
        assert start == "2026-12-28T03:00:00Z"
        return [dict(event=e, id=1, status=s, conclusion="success") for e, s in events]
    with pytest.raises(ValueError, match="ausente"):
        check(date(2026,12,28), recover, folder, query, lambda *arg: sent.append(arg))
    assert sent == [("dispatches", {"ref":"main","inputs":{"publish_only":"false"}})] * count


def test_pagination_includes_new_sha_and_queue():
    def fetch(url):
        assert "branch=main" in url
        return {"total_count": 101, "workflow_runs": ([dict(id=i) for i in range(100)]
                if "&page=1&" in url else [dict(id=200, status="queued")])}
    assert runs_since("2026-12-28T03:00:00Z",fetch)[-1]["status"] == "queued"


def test_envelopes_sites_and_partial_write(tmp_path):
    today = date(2026,12,28)
    folder, payload = fixture(tmp_path, str(today))
    raw = tmp_path / "data/raw-archive" / str(today) / "1-1"
    raw.mkdir(parents=True)
    with pytest.raises(ValueError, match="envelopes"):
        check(today, True, folder)
    for cls in ("acoes","fiis"):
        (raw / (cls+".zip.cms")).write_bytes(b"envelope")

    def fetch(url):
        if url.endswith("publication.json"):
            return dict(snapshot=str(today), commit="abc", snapshot_sha256=snapshot_digest(payload))
        return [str(today)] if url.endswith("index.json") else payload

    check(today, True, folder, fetch=fetch)
    with pytest.raises(ValueError, match="divergente"):
        check(today, True, folder, fetch=lambda url: ["2026-12-21"] if url.endswith("index.json") else fetch(url))
    (folder/"index.json").write_text('["2026-12-21"]')
    (folder/"2026-12-21.json").write_text(json.dumps(dict(payload,data="2026-12-21")))
    with pytest.raises(ValueError, match="parcial"):
        check(today, True, folder, lambda _: [])

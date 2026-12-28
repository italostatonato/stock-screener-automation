"""Vigia independente. Consulta somente metadados, pares CMS e publicações."""
import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.dashboard_release import (DATA_DIR, ORIGINS, TIMEZONE, latest_snapshot,
                                       monday, public_json, snapshot_digest)

WORKFLOW = "run_screener.yml"


def action(path, body=None):
    repo = os.environ["GITHUB_REPOSITORY"]
    url = f"https://api.github.com/repos/{repo}/actions/workflows/{WORKFLOW}/{path}"
    req = Request(url, data=json.dumps(body).encode() if body is not None else None,
                  headers={"Authorization": "Bearer " + os.environ["GH_TOKEN"],
                           "Content-Type": "application/json", "Accept": "application/vnd.github+json"})
    with urlopen(req, timeout=30) as response:
        return json.loads(response.read() or b"{}")


def runs_since(start, fetch=action):
    runs = []
    for page in range(1, 11):
        params = urlencode(dict(branch="main", created=f">={start}", page=page, per_page=100))
        result = fetch("runs?" + params)
        runs.extend(result["workflow_runs"])
        if len(runs) >= result["total_count"]:
            if len({r["id"] for r in runs}) != result["total_count"]:
                raise ValueError("Fila alterada durante a leitura")
            return runs
    raise ValueError("Consulta incompleta da fila")


def verify_envelopes(raw, day):
    valid = []
    for folder in (raw / str(day)).glob("*"):
        files = list(folder.glob("*.zip.cms"))
        if (sorted(p.name for p in files) == ["acoes.zip.cms", "fiis.zip.cms"]
                and all(p.stat().st_size for p in files)):
            valid.append(folder.name)
    if len(valid) != 1:
        raise ValueError(f"Esperado um par de envelopes de {day}, encontrados {len(valid)}")
    return valid[0]


def verify_sites(day, payload, fetch=public_json):
    markers = []
    for origin in ORIGINS:
        url = f"{origin}/data"
        marker = fetch(f"{url}/publication.json")
        if (not marker["commit"] or marker["snapshot"] != str(day)
                or fetch(f"{url}/index.json")[0] != str(day)
                or marker["snapshot_sha256"] != snapshot_digest(payload)
                or snapshot_digest(fetch(f"{url}/{day}.json")) != marker["snapshot_sha256"]):
            raise ValueError(f"Publicação atrasada ou divergente em {origin}")
        markers.append(marker)
    if markers[0] != markers[1]:
        raise ValueError("Revisões públicas divergentes")


def recovery_allowed(runs):
    # Uma tentativa extra no máximo. O plano semanal sob o lock da main é a guarda final.
    return not any(r["status"] != "completed" or r["event"] == "workflow_dispatch" for r in runs)


def check(today, recover=False, directory=DATA_DIR, query=runs_since, dispatch=action, fetch=public_json):
    day, payload = latest_snapshot(directory)
    raw = directory.parents[1] / "data/raw-archive"
    first = monday(today)
    if day > today:
        raise ValueError("Snapshot futuro")
    if day >= first:
        run = verify_envelopes(raw, day)
        verify_sites(day, payload, fetch)
        print(f"Coleta {day}, envelopes {run} e dois endereços conferidos")
        return
    start = datetime.combine(first, datetime.min.time(), TIMEZONE).astimezone(timezone.utc)
    runs = query(start.strftime("%Y-%m-%dT%H:%M:%SZ"))
    activity = [(r["id"], r["event"], r["status"], r["conclusion"]) for r in runs]
    print(f"Última coleta {day}. Execuções da main na semana {first} = {activity}")
    for offset in range((today-first).days+1):
        d = str(first + timedelta(days=offset))
        if (raw / d).exists() or (directory / (d + ".json")).exists():
            raise ValueError("Há evidência de gravação parcial. Conferir antes de repetir.")
    if recover and recovery_allowed(runs):
        dispatch("dispatches", {"ref": "main", "inputs": {"publish_only": "false"}})
        print("Solicitada recuperação. Conferir o commit e os envelopes da nova execução.")
    raise ValueError("Coleta semanal ainda ausente. Uma solicitação não comprova a coleta.")


if __name__ == "__main__":
    check(datetime.now(TIMEZONE).date(), recover="--recover" in sys.argv)

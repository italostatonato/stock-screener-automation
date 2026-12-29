from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
import pytest
import yaml

from scripts import psyche15_shadow as s

DAY = date(2027, 1, 4)
REAL = date(2026, 12, 28)
GHA = s.ROOT / ".github/workflows"
OPENSSL = pytest.mark.skipif(not shutil.which("openssl"), reason="OpenSSL exigido")


def test_dates_are_not_interchangeable():
    am = s.clock(DAY, "2027-01-04T13:07:00Z", "2027-01-04T13:21:00Z")
    assert am["pregao_preco_esperado"] == "2026-12-30"
    assert am["pregao_preco_comprovado"] is None
    assert am["corte_avisos_exclusivo"] == "2027-01-04T00:00:00-03:00"
    for start in ("2027-01-04T13:07:00Z", "2027-01-04T21:07:00Z", "2027-01-04T01:07:00Z"):
        late = s.clock(DAY, start, "2027-01-04T21:11:00Z")
        assert late["pregao_preco_esperado"] is None and late["janela"] != am["janela"]
    with pytest.raises(ValueError):
        s.clock(DAY, "2027-01-04T10:07", "2027-01-04T11:00")


def test_workflow_plan_runs_only_for_exact_pair(tmp_path):
    config = yaml.safe_load((GHA/"diagnostico_cvm.yml").read_text(encoding="utf8"))
    steps = config["jobs"]["cvm"]["steps"]
    code = next(step["run"] for step in steps if step.get("id") == "plan")
    code = code.split("<<'PY'\n")[1].split("\nPY")[0]
    # CI já inclui um par observado de dezembro e o índice pode avançar no futuro.
    code = code.replace("day, _ = latest_snapshot(DATA_DIR)", "day = '2026-12-28'")
    env = dict(os.environ, GITHUB_EVENT_NAME="workflow_run", RUN="52354416384",
               GITHUB_STEP_SUMMARY=str(tmp_path/"summary"))
    for attempt, active in (("1", "true"), ("999", "false")):
        out = tmp_path/attempt
        subprocess.run([sys.executable, "-c", code], cwd=s.ROOT,
                       env=dict(env, ATTEMPT=attempt, GITHUB_OUTPUT=str(out)), check=True)
        assert f"active={active}" in out.read_text()
    assert "não avaliado" in (tmp_path/"summary").read_text(encoding="utf8")
    weekly = yaml.safe_load((GHA/"run_screener.yml").read_text(encoding="utf8"))
    jobs = weekly["jobs"]["screener"]["steps"]
    assert sum("python -u main.py" in step.get("run", "") for step in jobs) == 1
    assert all("main.py" not in step.get("run", "") for step in steps)
    for step in [*steps, next(x for x in jobs if x.get("id")=="evidencias")]:
        if "upload-artifact" in step.get("uses", ""):
            assert "always()" in step["if"]
            assert step["with"]["path"].endswith(".zip.cms")
            assert "github.run_attempt" in step["with"]["name"]
            assert "github.run_id" in step["with"]["name"]


def panel():
    return pd.DataFrame(dict(data=[str(REAL)], ticker=["TEST3"], id=["12345678000170"], isin=[None],
                             qualidade=[.12], solidez=[.2], valor=[np.nan], dy=[np.nan]))


def test_cross_requires_real_inputs_and_no_null_to_zero():
    frame, counts = s.cross(REAL, "acoes", panel(), None, set(), set())
    assert counts["qualidade_e_solidez"] == 1
    assert counts["quatro_fatores"] == 0 and counts["selecionados"] is None
    assert frame.dy.isna().all() and frame.valor.isna().all()
    for p in [panel().assign(dy=0), panel().assign(valor=1), panel().assign(data=str(DAY))]:
        with pytest.raises(ValueError):
            s.cross(REAL, "acoes", p, None, None, None)


def test_ipe_current_year_absence_and_older_error(monkeypatch):
    buf = BytesIO()
    data = pd.DataFrame([dict(CNPJ_Companhia="12.345.678/0001-70", Categoria="Relatório Proventos",
                              Versao=2, Data_Entrega="2026-11-23", Data_Referencia="2026-11-19",
                              Assunto=None, Protocolo_Entrega=None, Tipo_Apresentacao="AP - Apresentação")])
    with ZipFile(buf, "w") as z:
        z.writestr("ipe_cia_aberta_2026.csv", data.to_csv(sep=";", index=False).encode("latin1"))

    def fake(kind, key, day, logs):
        if key == 2027:
            logs.append({"http":404})
            raise ValueError("404")
        return buf
    monkeypatch.setattr(s.cvm, "fetch", fake)
    originals = {}
    stats, ids, _ = s._ipe(DAY, originals, [])
    assert stats["anos_ausentes"] == [2027] and stats["versao_maior_1"] == 1
    assert stats["dy_verificado"] is None and ids == {"12345678000170"}
    assert originals["ipe-2026.zip"] == buf.getvalue()
    with pytest.raises(ValueError):
        s._ipe(date(2028, 1, 4), {}, [])


@OPENSSL
@pytest.mark.parametrize("phase", ["sombra", "lake"])
def test_private_report_even_if_upstream_failed(tmp_path, monkeypatch, phase):
    cert, key = tmp_path/"test.pem", tmp_path/"test.key"
    subprocess.run(["openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-subj", "/CN=Temporary", "-days", "1", "-keyout", str(key), "-out", str(cert)],
                   check=True, capture_output=True)
    monkeypatch.setattr(s.cvm, "RECIPIENT", cert)
    monkeypatch.setenv("GITHUB_RUN_ID", "1234")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")

    def unavailable(*args, **kwargs):
        raise ValueError("pii-must-never-be-logged")

    monkeypatch.setattr(s.cvm, "audit", unavailable)
    monkeypatch.setattr(s, "_ipe", unavailable)
    root = tmp_path/"private"
    report, files = s.execute(REAL, root, phase, run="52354416384", attempt="1",
                              weekly_ok=phase!="lake")
    assert report["erros"] and not report["pronto"] and not report["point_in_time"]
    assert report["ranking"] is None and report["retentativa"]
    assert report["origem"]["run"] == "52354416384"
    assert report["readiness"]["datas"] and len(files)==2
    if phase == "sombra":
        assert report["classes"]["fiis"]["quatro_fatores"] is None
        assert "ipe/ValueError" in report["erros"]
    for name, proof in files.items():
        path = root/name
        assert path.parent.name == "1234-2" and path.name.endswith(".zip.cms")
        assert proof["sha256"] == sha256(path.read_bytes()).hexdigest()
        assert b"diagnostico.json" not in path.read_bytes()
        raw = subprocess.run(["openssl","cms","-decrypt","-binary","-inform","DER","-inkey",str(key),
                              "-in",str(path)],check=True,capture_output=True).stdout
        with ZipFile(BytesIO(raw)) as z:
            stored = z.read("diagnostico.json")
            assert b"pii-must-never-be-logged" not in stored
            assert json.loads(stored) == report
    assert len([f for f in root.rglob("*") if f.is_file()]) == 2
    with pytest.raises(FileExistsError):
        s.execute(REAL, root, phase, run="52354416384", attempt="1", weekly_ok=False)

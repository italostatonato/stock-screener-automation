"""Contrato da nova série. Cenários controlados não são gravados em docs/."""
from copy import deepcopy
from datetime import date
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from src.psyche15 import (KEYS, LIVE, VERSION, digest, fingerprint, screen,
                          validate_result)
from src.psyche15_store import collect
from scripts.dashboard_release import ORIGINS, publication_errors

ROOT = Path(__file__).resolve().parents[1]
DAY = "2026-12-28"


def candidates(n, day=DAY):
    return [dict(id=f"{i:014d}", ticker=f"TEST{i}", isin=f"BRTEST{i:06d}", data=day,
                 preco=10, liquidez=1000000, tamanho=400000000, valor=1, qualidade=.2,
                 solidez=.2, dy=.01, origem_dy="evento_regular", motivo="",
                 entrega="2026-11-10", referencia="2026-09-30", versao=1) for i in range(n)]


def test_base_before_joint_quartiles_and_exact_midrank():
    data = candidates(8)
    for i, r in enumerate(data):
        r.update(valor=i, qualidade=7-i, solidez=i)
    data += [dict(data[0], titulo="outra classe", ticker="TEST99", isin="BRTEST000099",
                  liquidez=600001, valor=1000)]
    data += [dict(data[2], dy=0, valor=-100), dict(data[2], qualidade=None)]
    trace = []
    res = screen(data, "acoes", DAY, trace=trace)
    validate_result(res, "acoes")
    assert res["completude"]["dy_zero"] == 1
    assert res["completude"]["simultanea"] == 10
    assert res["funil"]["base"] == 8
    assert res["fatores"]["valor"]["corte"] == res["fatores"]["qualidade"]["corte"] == 1.75
    assert res["fatores"]["solidez"]["corte"] == 5.25
    assert res["fatores"]["dy"]["empates"] == 8
    assert res["corte15"] is None
    assert [p["ticker"] for p in res["top"]] == ["TEST2", "TEST3", "TEST4", "TEST5"]
    assert res["top"][0]["percentis"] == [37.5, 75, 75, 56.25]
    assert res["top"][0]["score"] == 60.9375
    assert "score" not in trace[0]
    assert screen(data[::-1], "acoes", DAY) == res


def test_fii_direction_ties_and_fewer_than_fifteen():
    rows = candidates(5)
    for i, r in enumerate(rows):
        r.update(valor=[.5, .8, .9, 1, 1][i], solidez=.2, qualidade=.01*i, dy=.05)
    result = screen(rows, "fiis", DAY)
    assert result["fatores"]["valor"]["corte"] == 1
    assert result["fatores"]["valor"]["empates"] == 2
    assert result["funil"]["aprovados"] == 4
    assert next(r for r in result["top"] if r["ticker"] == "TEST1")["percentis"][0] == 80
    assert screen([dict(r, dy=0) for r in rows], "fiis", DAY)["top"] == []
    full = screen(candidates(18), "fiis", DAY)
    assert [r["ticker"] for r in full["top"]] == sorted(r["ticker"] for r in candidates(18))[:15]
    assert full["corte15"] == full["top"][14]["score"]
    broken = deepcopy(full)
    broken["top"][0]["score"] += 1
    with pytest.raises(ValueError):
        validate_result(broken, "fiis")


def inputs(folder, day, zero=False):
    folder.mkdir(exist_ok=True)
    session = "2026-12-23" if day == DAY else "2026-12-30"
    manifest = dict(tipo=LIVE, versao=VERSION, metodo=fingerprint(), data=day,
                    instante=day+"T10:07:00-03:00", ultimo_pregao=session, sha256_calendario="f"*64)
    for key, n in [("acoes", 15), ("fiis", 12)]:
        rows = candidates(n, day)
        for r in rows:
            r.update(pregao="2026-12-23" if day == DAY else "2026-12-30",
                     vigente_ate=day, negocios=10, sha256_documento="a"*64,
                     sha256_eventos="b"*64, eventos_conferidos=True, proventos_12m=.1)
            if key == "fiis":
                r.update(ativo=500000000, pl=400000000, vpa=10, fator_vpa=1,
                         caixa_4t=80000000, grupo="fii", caixa_reconciliado=True,
                         trimestres_consecutivos=4, entrega_tri="2026-11-10")
            else:
                r.update(dl=100000000, pl=500000000, ebit=500000000,
                         capital_investido=2500000000, grupo="nao_financeira")
        if key == "fiis" and zero:
            for r in rows:
                r.update(dy=0, proventos_12m=0, origem_dy="zero_confirmado")
        for r in rows:
            r["consulta_eventos"] = dict(id=r["id"], ticker=r["ticker"], isin=r["isin"],
                consulta=day+"T10:06:00-03:00", status="ok", escopo="todos_os_avisos",
                paginas_completas=True, vinculo_conferido=True, versoes_conferidas=True,
                inicio="2025-12-01", fim=session, sha256=r["sha256_eventos"], quantidade=int(r["dy"]>0))
        (folder/f"{key}.json").write_text(json.dumps(rows))
        manifest[key] = dict(fonte="controle", linhas=n, status="ok", sha256=digest(rows),
                             janela_dy_verificada=True, autorizacao_agregados=True, precos_validos=True)
    (folder/"manifesto.json").write_text(json.dumps(manifest))


def command(*args):
    return subprocess.run([sys.executable, *map(str, args)], check=True, cwd=ROOT, capture_output=True)


@pytest.mark.skipif(not shutil.which("openssl"), reason="OpenSSL necessário")
def test_two_collections_archive_health_release_and_missing_source(tmp_path, monkeypatch):
    import main
    root, src, vault = tmp_path/"data", tmp_path/"inputs", tmp_path/"vault"
    old = root/"historico"
    shutil.copytree(ROOT/"docs/data/historico", old)
    before = {p.name: p.read_bytes() for p in old.glob("*.json")}
    monkeypatch.delenv("GITHUB_RUN_ID", raising=False)
    monkeypatch.delenv("GITHUB_RUN_ATTEMPT", raising=False)
    target = root/"psyche15/coletas.json"
    args = ["--psyche15", str(src), "--dashboard", str(root), "--arquivo", str(vault)]
    for i, day in enumerate((DAY, "2027-01-04")):
        monkeypatch.setattr(main, "current_run_date", lambda: day)
        inputs(src, day, zero=bool(i))
        main.run_psyche15(args)
        record = target.read_bytes()
        main.run_psyche15(args)
        assert target.read_bytes() == record
        series = json.loads(record)
        assert len(series["datas"]) == i+1 and series["origem"] == LIVE
        r = series["datas"][day]
        assert len(r["acoes"]["top"]) == 15 and r["acoes"]["corte15"] is not None
        assert len(r["fiis"]["top"]) == (0 if i else 12)
        assert r["fiis"]["corte15"] is None
        assert r["fiis"]["completude"]["dy_zero"] == (12 if i else 0)
        command("scripts/healthcheck_data.py", "--read-only", "--psyche15", root)
        base = ("scripts/dashboard_release.py", "--data-dir", root, "--psyche15")
        command(*base, "validate", "--minimum-date", day)
        command(*base, "prepare", "--commit", "a"*40)
        marker = json.loads((root/"publication.json").read_bytes())
        mirrors = {origin+"/data/"+file: json.loads((root/file).read_bytes())
                   for file in ("publication.json", "psyche15/coletas.json") for origin in ORIGINS}
        assert not publication_errors(marker, mirrors.__getitem__)
        bad = mirrors[ORIGINS[1]+"/data/psyche15/coletas.json"]
        bad["datas"][day]["acoes"]["fatores"]["valor"]["corte"] = -1
        assert len(publication_errors(marker, mirrors.__getitem__)) == 1
    assert len(list(vault.rglob("*.cms"))) == 8
    assert all((old/file).read_bytes() == body for file, body in before.items())
    assert not (root/"psyche15/simulacao.json").exists()
    day = "2027-01-11"
    inputs(src, day)
    (src/"fiis.json").write_text("[]")
    with pytest.raises(ValueError, match="ausente"):
        main.run_psyche15(args)
    assert target.read_bytes() == record
    inputs(src, day)
    (src/"acoes.json").unlink()
    with pytest.raises(FileNotFoundError):
        main.run_psyche15(args)
    assert target.read_bytes() == record


def test_live_fail_closed():
    rows = candidates(12)
    for key in KEYS:
        with pytest.raises(ValueError, match="integralmente"):
            screen([dict(r, **{key: None}) for r in rows], "fiis", DAY, live=True)
    with pytest.raises(ValueError, match="entrega"):
        screen([dict(r, entrega=DAY) for r in rows], "acoes", DAY, live=True)
    with pytest.raises(ValueError, match="número"):
        screen([dict(rows[0], dy=float("inf"))], "fiis", DAY, live=True)


def test_primary_evidence_required(tmp_path):
    inputs(tmp_path, DAY)
    for cls in ["fiis", "acoes"]:
        rows = json.loads((tmp_path/f"{cls}.json").read_bytes())
        for key, v in [("negocios", 0), ("pregao", DAY), ("proventos_12m", .5),
                       ("eventos_conferidos", False), ("grupo", "banco"),
                       ("pl", -1), ("vigente_ate", "2026-12-01")]:
            with pytest.raises(ValueError):
                screen([dict(rows[0], **{key: v})], cls, DAY, live=True)


def test_consulta_de_eventos_tem_corte_identidade_e_completude(tmp_path):
    from src.psyche15_store import validate_receipts
    inputs(tmp_path, DAY)
    manifest = json.loads((tmp_path/"manifesto.json").read_bytes())
    rows = json.loads((tmp_path/"fiis.json").read_bytes())
    validate_receipts(manifest, rows)
    row = rows[0]
    for change in [dict(consulta=DAY+"T10:08:00-03:00"), dict(status="erro"), dict(quantidade=0),
                   dict(versoes_conferidas=False), dict(ticker="TEST19"), dict(fim="2026-12-22"),
                   dict(inicio="2026-01-01"), dict(sha256="1"*64)]:
        receipt = {**row["consulta_eventos"], **change}
        with pytest.raises(ValueError, match="eventos"):
            validate_receipts(manifest, [dict(row, consulta_eventos=receipt)])

from hashlib import sha256
import json

import pandas as pd
import pytest

from scripts import psyche15_readiness as r

DAY = "2026-12-21"


def frame(cls, day=DAY):
    row = {name: 2. for name in r.FIELDS[cls].values()}
    row.update({r.TICKER[cls]: "TEST11" if cls == "fiis" else "TEST3",
                "Data_Execucao": day, "Status": "Eliminado no filtro fixo"})
    row[r.FIELDS[cls]["liquidez"]] = 2_000_000
    row[r.FIELDS[cls]["tamanho"]] = 800_000_000
    return pd.DataFrame([row])


def snapshot(lake, day):
    folder = lake / day
    folder.mkdir(parents=True)
    entries = []
    for cls, name in r.FILES.items():
        data = frame(cls, day)
        data.to_parquet(folder / name, index=False)
        entries.append(dict(name=name, rows=len(data), columns=len(data.columns),
                            sha256=sha256((folder / name).read_bytes()).hexdigest()))
    manifest = dict(data_execucao=day, layer="lake_snapshot", files=entries)
    (folder / "manifest.json").write_text(json.dumps(manifest))
    return folder


def panel():
    return pd.DataFrame([dict(data=DAY, ticker="TEST11", isin="BRTESTCTF001", id="12345678000123",
                              motivo="", origem_dy="teste", referencia="2026-11-01",
                              entrega="2026-12-15", versao=1, preco=3., liquidez=2_000_000.,
                              tamanho=55_000_000., qualidade=.05, solidez=.2, valor=1., dy=.1,
                              dy_estrito=None, defasado_g20=True, vinculo_estrito=True)])


def test_weekly_needs_only_latest_partition_and_never_certifies(tmp_path):
    (tmp_path / "2026-12-14").mkdir()
    folder = snapshot(tmp_path, DAY)
    before = {p.name: p.read_bytes() for p in folder.iterdir()}
    report = r.audit(tmp_path, weekly=True, minimum=DAY)
    assert report["datas"] == [DAY] and not report["erros"]
    assert not report["pronto"] and not report["publicavel"]
    assert "TEST11" not in json.dumps(report)
    assert "comparacao" not in report["classes"]["fiis"]
    assert report["classes"]["acoes"]["total"]["pisos_nominais"] == 1
    assert "qualidade" in report["classes"]["fiis"]["total"]["campos_v2_sem_coluna"]
    assert {p.name: p.read_bytes() for p in folder.iterdir()} == before
    assert "particao_defasada" in r.audit(tmp_path, weekly=True, minimum="2026-12-28")["erros"]


def test_bad_hash_and_missing_panel_do_not_downgrade_to_prior_week(tmp_path):
    snapshot(tmp_path, "2026-12-14")
    latest = snapshot(tmp_path, DAY)
    (latest / r.FILES["fiis"]).write_bytes(b"invalid")
    result = r.audit(tmp_path, weekly=True, comparison=tmp_path / "not_found")
    assert result["datas"] == [DAY]
    assert "total" not in result["classes"]["fiis"]
    assert result["classes"]["acoes"]["total"]["linhas"] == 1
    assert len(result["erros"]) == 2
    assert "incompleto" in r.summary(result)


def test_legacy_zero_inverse_is_null_and_duplicate_tickers_are_never_paired():
    actions = frame("acoes")
    actions["EV/EBIT"] = 0.
    assert pd.isna(r.mapped(actions, "acoes").valor.iloc[0])
    assert r.summarize(actions, "acoes")["campos"]["EV/EBIT"]["zeros"] == 1
    funds = frame("fiis")
    duplicated = pd.concat([funds, funds], ignore_index=True)
    assert r.summarize(duplicated, "fiis")["linhas_ambiguas"] == 2
    assert r.compare(duplicated, "fiis", panel()) == {"datas": 0}
    assert r.compare(funds, "fiis", panel().assign(data="2026-12-14")) == {"datas": 0}


def test_strict_dividend_missing_removes_candidate_in_v2_not_in_legacy_counts():
    funds = frame("fiis")
    row = r.compare(funds, "fiis", panel())
    assert row["pares"] == row["dy_sem_estrito"] == row["dy_restrito_fii"]["so_defasagem"] == 1
    assert row["principal"]["base"] == 1 and row["estrito"]["base"] == 0
    assert row["campos"]["dy_estrito"]["sem_v2"] == 1
    assert row["campos"]["preco"]["acima_da_escala"] == 1
    assert "TEST11" not in json.dumps(row, allow_nan=False)


def test_optional_audit_hash_and_nonunique_key_fail_closed(tmp_path):
    folder = tmp_path / "auditoria"
    folder.mkdir()
    source = folder / "pre_score_fiis.parquet"
    panel().to_parquet(source)
    (folder / "hashes.json").write_text(json.dumps({source.name: "wrong"}))
    with pytest.raises(ValueError, match="hash_pre_score"):
        r.read_comparison(tmp_path, "fiis")
    pd.concat([panel(), panel()]).to_parquet(source)
    (folder / "hashes.json").write_text(json.dumps({source.name: sha256(source.read_bytes()).hexdigest()}))
    with pytest.raises(ValueError, match="painel_local"):
        r.read_comparison(tmp_path, "fiis")


def test_ci_summary_and_guarded_output(tmp_path, monkeypatch):
    folder = tmp_path / "lake"
    snapshot(folder, DAY)
    status = r.audit(folder)
    monkeypatch.setattr(r, "audit", lambda **kwargs: status)
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(tmp_path / "summary.md"))
    out = tmp_path / "weekly.json"
    assert r.main(["--weekly", "--json", str(out)]) == 0
    assert json.loads(out.read_bytes())["pronto"] is False
    assert DAY in (tmp_path / "summary.md").read_text(encoding="utf8")
    with pytest.raises(SystemExit):
        r.main(["--json", str(r.ROOT / "docs/data/psyche15/test.json")])
    status["erros"].append("particao_defasada")
    assert r.main([]) == 1

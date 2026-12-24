"""Controles do histórico publicado e da atualização semanal sem o cache de pesquisa."""
from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
import shutil

import pandas as pd
import pytest

from scripts import dashboard_release as release
from src import ranking_history as h
from src.config import load_config

SITE = Path("docs/data")
ARCHIVE = SITE / "historico"


def test_published_dates_sources_and_current_method():
    latest, snapshot = release.latest_snapshot(SITE)
    data = h.check_release(SITE, snapshot)
    assert data[h.TRIAL]["metodo"] == h.method(load_config())
    for cls, weeks, count in (("acoes", 279, 65), ("fiis", 477, 69)):
        trial = data[h.TRIAL][cls]
        archive = data[h.COLLECTION][cls]
        assert len(trial) == weeks
        assert len([d for d in archive if d <= h.END]) == count
        assert max(archive) == latest.isoformat()
        assert h.CONFLICTS[cls] not in archive
        assert archive[h.END]["top"] != trial[h.END]["top"]
        assert not any(k in archive for k in trial if k < "2026-06-21")
        table = pd.read_csv(f"research/radar/resultados/lacunas_semanas_{cls}.csv").set_index("data")
        for day, row in trial.items():
            ref = table.loc[day]
            assert row["top"][-1][1] == ref.corte
            assert row["dy"] == ref.dy_pisos_depois and row["pisos"] == ref.outros_pisos
            assert row["sensibilidade"] == ref.top_sensibilidade


def test_validacao_bloqueia_dados_brutos_posicoes_e_notas_invalidas():
    row = h.read(ARCHIVE / "simulacao.json")["acoes"][h.END]
    for change in (dict(precos=[]), dict(top=row["top"][1:]), dict(dy=0), dict(sensibilidade=21),
                   dict(top=list(reversed(row["top"]))), dict(top=[row["top"][0]] * 20),
                   dict(top=[["TEST3", float("nan")], *row["top"][1:]])):
        with pytest.raises(ValueError):
            h.validate_record(dict(row, **change), True)


def test_sem_calendario_ou_origem_correta_nao_publica():
    data = h.read(ARCHIVE / "simulacao.json")
    with pytest.raises(ValueError, match="Identidade"):
        h.validate(data, h.COLLECTION)
    del data["fiis"]["2020-03-23"]
    with pytest.raises(ValueError, match="Calendário"):
        h.validate(data, h.TRIAL)


def test_update_atomico_idempotente_em_ambas_as_classes(tmp_path):
    shutil.copytree(ARCHIVE, tmp_path / "historico")
    cfg = load_config()
    inputs = {}
    latest, payload = release.latest_snapshot(SITE)
    future = (latest + timedelta(days=7)).isoformat()
    payload["data"] = future
    for cls in h.KEYS:
        folder = Path("data/lake/snapshots") / latest.isoformat()
        name = "acoes" if cls == "acoes" else "fii"
        inputs[cls] = (pd.read_parquet(folder / f"top_{cls}.parquet"),
                       pd.read_parquet(folder / f"{name}_universe.parquet"),
                       "fundamentus" if cls == "acoes" else "fundsexplorer")
    path = tmp_path / "historico/coletas.json"
    old = h.read(path)
    original = path.read_bytes()
    bad = deepcopy(payload)
    bad["fiis"][0]["score"] = -1
    h.write(tmp_path / f"{future}.json", bad)
    with pytest.raises(ValueError, match="diverge"):
        h.append_collection(tmp_path, future, cfg, inputs)
    assert path.read_bytes() == original
    h.write(tmp_path / f"{future}.json", payload)
    h.append_collection(tmp_path, future, cfg, inputs)
    updated = path.read_bytes()
    h.append_collection(tmp_path, future, cfg, inputs)
    assert path.read_bytes() == updated
    both = h.read(path)
    for cls in h.KEYS:
        both[cls].pop(future)
    assert both == old
    assert (tmp_path / "historico/simulacao.json").read_bytes() == (ARCHIVE / "simulacao.json").read_bytes()
    cfg["filters"]["top_n"] = 15
    with pytest.raises(ValueError, match="regra"):
        h.append_collection(tmp_path, future, cfg, inputs)
    assert path.read_bytes() == updated


def test_release_detecta_cache_antigo_do_espelho_sem_alterar_snapshot():
    day, payload = release.latest_snapshot(SITE)
    files = h.check_release(SITE, payload)
    marker = dict(commit="0" * 40, snapshot=day.isoformat(), snapshot_sha256=release.snapshot_digest(payload),
                  history_sha256={h.FILES[k]: release.snapshot_digest(t) for k, t in files.items()})

    def fetch(url):
        root, name = url.split("/data/")
        if name == release.MARKER:
            return marker
        if root == release.ORIGINS[1] and name == "historico/simulacao.json":
            return {}
        return h.read(SITE / name)

    errors = release.publication_errors(marker, fetch)
    assert len(errors) == 1 and "simulacao.json" in errors[0] and release.ORIGINS[1] in errors[0]


def test_dados_recalculados_fora_do_indice_de_coletas():
    index = json.loads((SITE / "index.json").read_bytes())
    for day in index:
        assert len(day) == 10 and (SITE / f"{day}.json").is_file()
    assert not any((SITE / filename).exists() for filename in h.FILES.values())

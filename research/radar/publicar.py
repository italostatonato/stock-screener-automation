"""Reprocessa a projeção pública. Requer o cache privado só para a simulação."""
from __future__ import annotations

import argparse
from hashlib import sha256
import logging
from pathlib import Path

import pandas as pd

from research.radar import lacunas as l, replay
from src import ranking_history as h
from src.config import load_config


def collections(cfg, excel, existing):
    data = h.empty(h.COLLECTION, cfg)
    days = h.read(replay.SITE / "index.json")
    if days != sorted(set(days), reverse=True):
        raise ValueError("Índice de coletas fora de ordem ou duplicado")
    old = pd.read_csv(replay.SITE / "historico-recalculado-acoes.csv")
    for day in days:
        for cls, key in h.KEYS.items():
            if day == h.CONFLICTS[cls]:
                continue
            frame, path = replay.load_frame(day, cls, excel, cfg)
            if frame is None:
                if (day < "2026-07-04" and not excel and existing
                        and existing["metodo"] == data["metodo"] and day in existing[cls]):
                    # As planilhas de junho não estão no Git. Reter só o registro já publicado.
                    data[cls][day] = existing[cls][day]
                continue
            top, base, _ = replay.rank(frame, cls, cfg)
            source = "fundsexplorer" if cls == "fiis" else (
                "fundamentus" if "Fonte Dados" in frame and
                frame["Fonte Dados"].astype(str).str.contains("Fundamentus").all() else "legado")
            row = h.collection_row(cls, top, base, cfg, source)
            if path.suffix == ".xlsx":
                price = "Preço" if cls == "acoes" else replay.PRICE
                values = frame.drop_duplicates(key, keep=False).set_index(key)[price]
                records = h.read(replay.SITE / f"{day}.json")[cls]
                if len(records) != 20 or not all(abs(float(r[price]) - values.get(r[key], float("nan"))) < 1e-8
                                                  for r in records):
                    raise ValueError(f"Planilha de outra versão em {cls} {day}")
            elif day >= "2026-08-31":
                recorded = h.read(replay.SITE / f"{day}.json")[cls]
                if row["top"] != [[r[key], r["score"]] for r in recorded]:
                    raise ValueError(f"Ordem ou notas divergentes em {cls} {day}")
            if cls == "acoes" and day in old.data.values:
                reference = old.loc[old.data.eq(day)].sort_values("posicao")
                if row["top"] != reference[["ticker", "score_arredondado"]].values.tolist():
                    raise ValueError(f"Recálculo diverge do arquivo de ações em {day}")
            data[cls][day] = row
    for cls, n in (("acoes", 65), ("fiis", 69)):
        if sum(day <= h.END for day in data[cls]) != n:
            raise ValueError(f"Histórico incompleto de {cls}. Confira a pasta --excel")
    h.validate(data, h.COLLECTION, latest=h.read(replay.SITE / (days[0] + ".json")))
    return data


def simulation(cfg):
    data = h.empty(h.TRIAL, cfg)
    manifest = h.read(l.OUT / "proventos_manifesto.json")
    for path, expected in manifest["sha256"].items():
        if sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError(f"Insumo de outra versão em {path}")
    for cls, key in h.KEYS.items():
        summary = pd.read_csv(l.OUT / f"lacunas_semanas_{cls}.csv").set_index("data", verify_integrity=True)
        selected = pd.read_parquet(l.LOCAL / f"top_{cls}.parquet")
        panel = pd.read_parquet(l.LOCAL / f"{cls}.parquet")
        panel = panel[panel.segunda & panel[l.DAY].ge(h.START[cls])]
        if panel.duplicated([l.DAY, key]).any() or not panel.dia_preco.lt(panel[l.DAY]).all():
            raise ValueError("Universo ambíguo ou cotação fora da janela")
        for day, block in panel.groupby(l.DAY):
            ref = summary.loc[day]
            top = selected[selected[l.DAY].eq(day)].sort_values("posicao")
            ok = block.demais_pisos
            counts = (len(block), ok.sum(), block.loc[ok, "completo"].count())
            if counts != (ref.universo, ref.outros_pisos, ref.dy_pisos_depois):
                raise ValueError("Cobertura divergente")
            if (top.posicao.tolist() != list(range(1, 21)) or ref.top != 20
                    or top.Score.iloc[-1] != ref.corte or not top.simulacao_retrospectiva.all()):
                raise ValueError(f"Seleção semanal inválida em {cls} {day}")
            data[cls][day] = dict(universo=len(block), pisos=int(ref.outros_pisos),
                                  dy=int(ref.dy_pisos_depois), elegiveis=int(ref.elegiveis),
                                  sensibilidade=int(ref.top_sensibilidade),
                                  top=top[[key, "Score"]].values.tolist())
    h.validate(data, h.TRIAL)
    return data


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--excel", type=Path)
    cli.add_argument("--simulacao", action="store_true", help="Reler também os resultados privados do piloto")
    cli.add_argument("--gravar", action="store_true", help="Gravar apenas depois da validação das duas séries")
    args = cli.parse_args()
    logging.getLogger("src.filters").setLevel(logging.ERROR)
    root = replay.SITE / "historico"
    cfg = load_config()
    path = root / h.FILES[h.COLLECTION]
    existing = h.read(path) if path.is_file() else None
    data = collections(cfg, args.excel, existing)
    other = root / h.FILES[h.TRIAL]
    trial = simulation(cfg) if args.simulacao else h.read(other)
    h.validate(trial, h.TRIAL)
    if data["metodo"] != trial["metodo"]:
        raise ValueError("O método do ensaio não corresponde ao das coletas")
    for name, table in ((other, trial), (path, data)):
        print(name, {c: len(table[c]) for c in h.KEYS})
        if args.gravar:
            h.write(name, table)
        elif h.read(name) != table:
            raise ValueError(f"Conteúdo divergente em {name}")


if __name__ == "__main__":
    main()

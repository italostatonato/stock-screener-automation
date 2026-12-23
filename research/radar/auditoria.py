"""Contrasta capturas anteriores com o acervo versionado sem exportar microdados."""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from research.radar.acoes import archive, read_table
from research.radar.replay import CACHE, LAKE, digest


def audit(raw):
    rows = []
    for path in sorted((raw / "current_rules_replay").glob("*/snapshots/*/*.parquet")):
        now = LAKE / path.parent.name / path.name
        old = pd.read_parquet(path)
        new = pd.read_parquet(now)
        key = "FUNDOS" if "fii" in path.name else "Ação"
        fields = sorted(set(old.columns) & set(new.columns) - {key})
        a, b = [x.set_index(key).sort_index() for x in (old, new)]
        if not a.index.is_unique or not b.index.is_unique:
            raise ValueError(path.name)
        ai, bi = a.align(b, join="inner")
        diff = ai[fields].ne(bi[fields]) & ~(ai[fields].isna() & bi[fields].isna())
        rows.append(dict(data=path.parent.name, arquivo=path.name,
                         versao=path.parents[2].name, sha256=digest(path), atual=digest(now),
                         identico=old.equals(new), chaves_distintas=len(a.index.symmetric_difference(b.index)),
                         linhas_com_mudanca=diff.any(axis=1).sum(),
                         campos="|".join(diff.columns[diff.any()].tolist())))
    if not rows:
        raise ValueError("Sem capturas da investigação anterior")
    pd.DataFrame(rows).to_csv(CACHE / "capturas.csv", index=False)

    revisions = []
    for kind, year in (("dfp", 2023), ("dfp", 2024), ("itr", 2024)):
        source = raw / "historical_pilot_202501" / f"{kind}_cia_aberta_{year}.zip"
        current, _ = archive(kind, year, offline=True)
        with ZipFile(source) as a, ZipFile(current) as b:
            index, new = [read_table(z, kind, year).set_index("ID_DOC", verify_integrity=True)
                          for z in (a, b)]
            shared = index.index.intersection(new.index)
            changed = index.loc[shared, "DENOM_CIA"].ne(new.loc[shared, "DENOM_CIA"])
            revisions.append(dict(arquivo=source.name, anterior=digest(source), atual=digest(current),
                                  protocolos=len(index), comuns=len(shared), nomes_alterados=changed.sum()))
    pd.DataFrame(revisions).to_csv(CACHE / "protocolos.csv", index=False)


def lake():
    hashes = json.loads(Path("data/lake/manifest.json").read_bytes())
    rows = []
    for snap in hashes["snapshots"]:
        for item in snap["files"]:
            path = Path(item["path"])
            if digest(path) != item["sha256"]:
                raise ValueError(path)
            rows.append(path)
    print(len(rows), "hashes conferidos")
    envelopes = [dict(data=p.parents[1].name, run=p.parent.name, classe=p.name.split(".")[0],
                      sha256=digest(p), bytes=p.stat().st_size)
                 for p in sorted(Path("data/raw-archive").glob("*/*/*.zip.cms"))]
    pd.DataFrame(envelopes).to_csv(CACHE / "envelopes.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path)
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True)
    lake()
    if args.raw:
        audit(args.raw)

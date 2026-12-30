"""Auditoria local, somente leitura, dos insumos da curva observada do Top 20.

    python scripts/audit_return_inputs.py
    python scripts/audit_return_inputs.py --json

Em 28/12/2026 havia 62 datas comuns, 39 com composição histórica diferente
do ranking recalculado em cada classe. Em 06/07 coincidiam 2 ações e 5 FIIs.
Os três sinais exclusivos de FIIs em agosto não geram intervalos comuns.
Os 61 retornos de ações e 60 de FIIs foram conciliados, com RBRR11 sem
saída no outro intervalo. Esses números são exemplos, não limites do teste.

Código 1 se houver divergência a partir de 31/08/2026 (inclusive a última
entrada sem saída), falha nos preços, calendário ou curva publicada. Não
requer rede, cache de pesquisa ou acesso aos arquivos brutos criptografados.
"""
from __future__ import annotations

import argparse
from datetime import date
import json
import math
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.ml_events import mark_price_units
from src.ranking_history import COLLECTION, read, validate

START = "2026-08-31"
CLASSES = {"acoes": ("ACAO", "Ação", "Preço"), "fiis": ("FII", "FUNDOS", "PREÇO ATUAL (R$)")}


def check(condition, context):
    if not condition:
        raise ValueError(context)


def prices(root, cls, symbol, price):
    keys = [symbol, "Data_Execucao"]
    frame = pd.read_parquet(root / f"data/ml/historico_{cls}.parquet", columns=[*keys, price])
    frame["Data_Execucao"] = pd.to_datetime(frame.Data_Execucao).dt.strftime("%Y-%m-%d")
    check(not frame.duplicated(keys).any(), f"{cls} · preço duplicado")
    frame = frame.sort_values(keys).reset_index(drop=True)
    frame[price] = pd.to_numeric(frame[price], errors="coerce")
    mark_price_units(frame, symbol, "Data_Execucao", price)
    valid = frame[price].gt(0) & ~frame.ML_Preco_Invalido
    frame["comparavel"] = frame[price].where(valid) / frame.ML_Fator_Unidade
    return {(day, code): (raw, adjusted, segment) for code, day, raw, adjusted, segment in
            frame[[*keys, price, "comparavel", "ML_Segmento"]].itertuples(index=False, name=None)}


def same_price(a, b):
    return (not isinstance(a, bool) and not isinstance(b, bool) and a > 0 and b > 0
            and math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=0, abs_tol=1e-9))


def interval(names, quote, start, end):
    gains, missing = [], []
    for ticker in names:
        entry, exit_ = quote.get((start, ticker)), quote.get((end, ticker))
        if (not entry or not exit_ or entry[2] != exit_[2] or
                not all(math.isfinite(q[1]) and q[1] > 0 for q in (entry, exit_))):
            missing.append(ticker)
        else:
            gains.append(exit_[1] / entry[1] - 1)
    return (math.fsum(gains) / 20 if len(gains) == 20 else None), sorted(missing)


def audit(root=ROOT):
    public = root / "docs/data"
    index = read(public / "index.json")
    recent = {d for d in index if d >= START}
    check(recent and len(index) == len(set(index)), "Índice vazio ou repetido")
    for day in recent:
        check(date.fromisoformat(day).isoformat() == day, "Data não canônica no índice")
    latest = max(recent)
    rankings = read(public / "historico/coletas.json")
    validate(rankings, COLLECTION)
    snapshots = {day: read(public / f"{day}.json") for day in recent}
    curves = snapshots[latest]["carteira_vs"]["intervalos_observados"]
    book = pd.read_parquet(root / "data/backtest/carteiras_historicas.parquet")
    book["dia"] = pd.to_datetime(book.Data_Carteira).dt.strftime("%Y-%m-%d")
    groups = {(kind, day): frame.sort_values("Posicao") for (kind, day), frame in book.groupby(["Tipo", "dia"])}
    common = sorted(set.intersection(*({d for k, d in groups if k == kind} for kind, _, _ in CLASSES.values())))
    check(common and common[-1] == latest, "Carteiras não chegam à última coleta")
    report = dict(ultima=latest, datas_comuns=len(common), sinais_desde_3108=len(recent))
    for cls, (kind, symbol, price) in CLASSES.items():
        quote = prices(root, cls, symbol, price)
        days = {d for k, d in groups if k == kind}
        check(recent == {d for d in rankings[cls] if d >= START} == {d for d in days if d >= START}
              == {d for d, _ in quote if d >= START}, f"{cls} · calendários divergentes desde {START}")
        overlap, names = {}, {}
        for day in sorted(days):
            frame = groups[kind, day]
            where = f"{cls} · {day}"
            names[day] = set(frame.Ticker)
            check(frame.Posicao.tolist() == list(range(1, 21)) and len(names[day]) == 20,
                  f"{where} · carteira inválida")
            ranked = rankings[cls][day]["top"]
            if day >= START:
                snapshot = snapshots[day]
                check(snapshot["data"] == day and frame[["Ticker", "Score"]].values.tolist() == ranked
                      == [[r[symbol], r["score"]] for r in snapshot[cls]], f"{where} · ranking divergente")
                displayed = {r[symbol]: r[price] for r in snapshot[cls]}
            elif day in common:
                count = len(names[day].intersection(t for t, _ in ranked))
                if count != 20:
                    overlap[day] = count
            for ticker, entry in zip(frame.Ticker, frame.Preco_Entrada):
                check(same_price(entry, quote[day, ticker][0]) and
                      (day < START or same_price(entry, displayed[ticker])), f"{where} · preço de {ticker}")
        intervals = list(zip(common, common[1:]))
        check([(r["inicio"], r["fim"]) for r in curves[cls]] == intervals, f"{cls} · janelas divergentes")
        gaps, alternative = [], []
        for (a, b), row in zip(intervals, curves[cls]):
            value, missing = interval(names[a], quote, a, b)
            actual = row["retorno"]
            check(row["cobertura"] == 20-len(missing) and sorted(row.get("falhas", [])) == missing and
                  (actual is None if missing else type(actual) in (float, int) and abs(actual-value) <= 5.01e-13),
                  f"{cls} · {a} a {b} · retorno ou cobertura divergente")
            if missing:
                gaps.append(dict(inicio=a, fim=b, falhas=missing))
            elif a in overlap:
                other, _ = interval([t for t, _ in rankings[cls][a]["top"]], quote, a, b)
                if other is not None and abs(other-value) > 5.01e-13:
                    alternative.append(dict(inicio=a, diferenca_pp=(other-value)*100))
        report[cls] = dict(precos_conferidos=20*len(days), datas_exclusivas=sorted(days-set(common)),
                           divergencias_legadas=len(overlap), coincidencias_por_sinal=overlap,
                           retornos_distintos_com_ranking=len(alternative),
                           maior_diferenca=max(alternative, key=lambda r: abs(r["diferenca_pp"]), default=None),
                           retornos_completos=len(intervals)-len(gaps), lacunas=gaps)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        report = audit()
    except (KeyError, ValueError, TypeError, OSError, AttributeError) as exc:
        print(f"Falha na auditoria dos retornos · {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2))
    else:
        print(f"{report['datas_comuns']} datas comuns até {report['ultima']} · "
              f"{report['sinais_desde_3108']} sinais conciliados desde {START}")
        for cls in CLASSES:
            r = report[cls]
            print(f"{cls} · {r['precos_conferidos']} preços · {r['divergencias_legadas']} composições divergentes "
                  f"no legado comum · {r['retornos_completos']} retornos completos · {len(r['lacunas'])} lacunas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

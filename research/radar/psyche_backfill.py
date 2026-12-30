"""Backfill local segregado. Não dispara coleta, troca de fornecedor ou publicação."""
import argparse
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path

import pandas as pd

from research.radar import retornos, referencias
from src.psyche15 import DIRECTION, FIRST, KEYS, REQUIRED, TRIAL, digest, screen
from src.psyche15_store import BUNDLE, FILES, LIVE, health, series, validate, write

BASE = Path(".radar-cache/psyche15")
DAYS = list(pd.date_range(FIRST, "2026-12-21", freq="W-MON").strftime("%Y-%m-%d"))
PRIVATE = BASE / "auditoria"
ETF = {"BOVA11": "BRBOVACTF003", "XFIX11": "BRXFIXCTF004", "IVVB11": "BRIVVBCTF001"}


def calculate(name, frame, history):
    if (sorted(frame.data.unique()) != DAYS or frame.duplicated(["ticker", "data"]).any()
            or not REQUIRED.issubset(frame.columns)):
        raise ValueError("Insumos incompletos ou duplicados")
    summary, positions, details = [], [], []
    limited = sorted(REQUIRED | {"dy_estrito"})
    for day, block in frame.groupby("data"):
        clean = block[limited].astype(object).where(block[limited].notna(), None).to_dict("records")
        trace = []
        result = screen(clean, name, day, trace=trace)
        record = history["datas"].setdefault(day, {"auditoria": {}})
        record[name] = result
        record["auditoria"][name] = digest(clean)
        strict = screen([dict(r, dy=r["dy_estrito"]) for r in clean], name, day)
        record["auditoria"].setdefault("sensibilidade", {})[name] = {
            k: strict["funil"][k] for k in ("base", "aprovados", "selecionados")}
        row = dict(data=day, **result["funil"], corte15=result["corte15"],
                   base_estrita=strict["funil"]["base"], aprovados_estritos=strict["funil"]["aprovados"],
                   top_estrito=strict["funil"]["selecionados"])
        for k, n in result["completude"].items():
            row[f"obs_{k}"] = n
        for k, factor in result["fatores"].items():
            row[f"corte_{k}"] = factor["corte"]
            row[f"excluidos_{k}"] = factor["removidos"]
        summary.append(row)
        selected = {r["ticker"] for r in result["top"]}
        for r in trace:
            if r["ticker"] in selected:
                positions.append({"sinal": day, "codigo": r["ticker"], "ISIN": r["isin"]})
            details.append((day, r["ticker"], json.dumps(r["diagnostico"], ensure_ascii=False)))
    trace = pd.DataFrame(details, columns=["data", "ticker", "auditoria_v2"])
    expanded = frame.merge(trace, how="left", on=["data", "ticker"], validate="1:1")
    expanded.to_parquet(PRIVATE / f"pre_score_{name}.parquet", index=False)
    # Detalhes para inspeção local. Nunca entram no pacote projetado para Pages.
    selected = pd.DataFrame(positions, columns=["sinal", "codigo", "ISIN"])
    attributes = selected.merge(frame, left_on=["sinal", "codigo", "ISIN"],
                                right_on=["data", "ticker", "isin"], validate="1:1")
    fields = ["nome", "setor", "preco", "referencia", "entrega", "versao", "origem_dy", *KEYS]
    write(PRIVATE / f"fichas_{name}.json", {
        d: json.loads(g.set_index("ticker")[fields].to_json(orient="index", force_ascii=False,
                                                           date_format="iso", double_precision=14))
        for d, g in attributes.groupby("data")})
    table = pd.DataFrame(summary)
    table.to_csv(PRIVATE / f"{name}.csv", index=False)
    print(name, table[["candidatos", "base", "aprovados", "selecionados", "top_estrito"]].agg(
        ["min", "median", "max", "sum"]).to_dict(), flush=True)
    print("menos de 15", int(table.selecionados.lt(15).sum()), "zero", int(table.selecionados.eq(0).sum()))
    return selected


def benchmark_intervals(prices, weeks, factors):
    # Mesma execução, mesmo tipo de retorno (preço sem incluir caixa), sem proxy implícita.
    levels = {}
    for ticker, isin in ETF.items():
        q = prices.loc[(prices.Ticker == ticker) & (prices.ISIN == isin)]
        if any(code == isin for code, day in factors if day >= FIRST) or q[retornos.lac.p.PRICE].pct_change().abs().gt(.25).any():
            raise ValueError(f"Revisar evento {ticker}")
        levels[ticker] = dict(zip(q.Data.dt.strftime("%Y-%m-%d"), q[retornos.lac.p.PRICE]))
    rates = {}
    for r in json.loads((referencias.SGS / "12-2018-2026-12-21.json").read_bytes()):
        day = datetime.strptime(r["data"], "%d/%m/%Y").date().isoformat()
        rates[day] = r["valor"]
    # Taxa de 21/12 remunera até 22/12, data de execução confirmada pelo calendário B3.
    intervals = []
    sessions = set(prices.Data.dt.strftime("%Y-%m-%d"))
    for week in weeks:
        a, b = week["inicio"], week["fim"]
        refs = {}
        for key, values in levels.items():
            refs[key] = retornos.interval_return(values.get(a), values.get(b), [])
        if b > "2026-12-22" or any(d not in rates for d in sessions if a <= d < b):
            refs["CDI"] = None
        else:
            from math import prod
            refs["CDI"] = prod(1 + float(rates[d])/100 for d in rates if a <= d < b)-1
        intervals.append(dict(inicio=a, fim=b, **refs))
    return intervals


def build(directory):
    PRIVATE.mkdir(parents=True, exist_ok=True)
    shared = directory / BUNDLE
    history = series(TRIAL)
    holdings = {}
    for cls in DIRECTION:
        holdings[cls] = calculate(cls, pd.read_parquet(BASE / f"{cls}.parquet"), history)
    validate(history, TRIAL)
    q = pd.read_parquet(".radar-cache/b3/prices.parquet", columns=[
        "Data", "Ticker", "ISIN", "DISMES", "ESPECI", "QUATOT", retornos.lac.p.PRICE])
    q = q[(q.Data >= "2021-12-20") & (q.QUATOT > 0)].sort_values(["ISIN", "Data"])
    days = pd.DatetimeIndex(sorted(q.Data.unique()))
    docs, _ = retornos.lac.p.read_archive(retornos.lac.p.BASE / "g20.zip")
    factors = retornos.capital_events(docs)
    # FNET 608390 e 854757. Mudança de unidade, depois de código, sem incorporação.
    factors["BRNCHBCTF000", "2024-01-18"] = 9.
    factors["BRKEPLACNOR1", "2022-05-05"] = 3.
    curves = dict(origem=TRIAL, metodo=history["metodo"], sha256=digest(history), fimSinal=DAYS[-1])
    for cls, selected in holdings.items():
        subset = q[q.ISIN.isin([*selected.ISIN.unique(), "BRRZATCTF009", "BRFYTOCTF008"])]
        curves[cls] = retornos.simulate(selected, subset, days, factors, next_sessions=DAYS)
        print(cls, "semanas com retorno", sum(r["retorno"] is not None for r in curves[cls]))
        print("exceções", [(r["sinal"], r["falhas"]) for r in curves[cls] if r.get("falhas")][:30])
    curves["referencias"] = benchmark_intervals(q, curves["acoes"], factors)
    write(shared / FILES[TRIAL], history)
    write(shared / "retornos.json", curves)
    if not (shared / FILES[LIVE]).exists():
        write(shared / FILES[LIVE], series(LIVE))
    print(health(directory))
    files = [BASE / f"{c}.parquet" for c in DIRECTION] + [
        Path(".radar-cache/b3/prices.parquet"), Path(".radar-cache/proventos/g20.zip"),
        *PRIVATE.glob("pre_score_*.parquet"), *shared.glob("*.json")]
    write(PRIVATE / "hashes.json", {str(f): sha256(f.read_bytes()).hexdigest() for f in files})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data-dir", type=Path, default=BASE / "preview/data")
    build(parser.parse_args().data_dir)

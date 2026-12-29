"""Curvas públicas de preço. Executar com python -m research.radar.retornos.

Exige os insumos privados do backfill. Publica somente agregados, exceções
e fatores. Nenhum resultado deste módulo é entrada do ranking ou do ML.
"""
import hashlib
import json
import math
from pathlib import Path

import pandas as pd

from . import lacunas as lac

OUT = Path("docs/data/historico")
# Data-com inclusiva, frações teóricas. Ver RETORNOS.md.
EXTRA = {
    ("BRUNIPACNPB8", "2022-04-20"): 1.10,
    ("BRGGBRACNPR8", "2023-03-21"): 1.05,
    ("BRSLCEACNOR2", "2023-05-08"): 1.10,
    ("BRPOMOACNOR0", "2024-03-07"): 1.20,
    ("BRHGBSCTF000", "2018-04-26"): 10.,
    ("BRBCFFCTF000", "2023-11-28"): 8.,
}
# ER subsequente mantém a letra B, ou amortização sem mudar o número de cotas.
REVIEWED = {
    ("HGRE11", "2018-05-02"), ("HGBS11", "2018-05-02"),
    ("VGIR11", "2022-09-14"), ("BCFF11", "2023-12-08"),
    ("RBRX11", "2023-12-15"), ("HREC11", "2024-01-02"),
    ("BRCR11", "2024-04-15"),
}


def capital_events(archive):
    result = dict(EXTRA)
    for doc in archive.values():
        for event in doc["eventos"]:
            isin = event.get("isin")
            if not isin:
                continue
            key = (isin, event["dataCom"])
            factor = event.get("multiplicador")
            if (event["tipo"] not in {"BONIFICACAO", "DESDOBRAMENTO", "GRUPAMENTO"}
                    or event.get("isinEmitido") != isin or not factor
                    or not math.isfinite(factor) or factor <= 0):
                factor = None
            if key in result and result[key] != factor:
                factor = None
            result[key] = factor
    return result


def verified_selection(kind, published, top):
    signals = sorted(published)
    expected = pd.date_range(signals[0], signals[-1], freq="W-MON").strftime("%Y-%m-%d")
    if list(expected) != signals:
        raise ValueError("Descontinuidade nos sinais")
    data = top[top.Data_Execucao.isin(signals)].sort_values(["Data_Execucao", "posicao"])
    groups = data.groupby("Data_Execucao")
    ident = lac.p.ID[kind]
    for date in signals:
        g = groups.get_group(date)
        if (g.ISIN.nunique() != 20 or g[ident].nunique() != 20 or len(g) != 20
                or g[[ident, "Score"]].values.tolist() != published[date]["top"]
                or not g.simulacao_retrospectiva.all()):
            raise ValueError(f"Composição ou score divergente em {kind} {date}")
    return data.rename(columns={"Data_Execucao": "sinal", ident: "codigo"})


def interval_return(start, end, factors):
    if any(v is None or not math.isfinite(v) or v <= 0 for v in [start, end, *factors]):
        return None
    return end / start * math.prod(factors) - 1


def simulate(data, prices, days, factors, *, next_sessions=None):
    # D já usa dados anteriores ao dia civil do sinal. Feriados não têm preço.
    # Na versão 2 o calendário inclui até os sinais com seleção vazia.
    v2 = next_sessions is not None
    signals = list(next_sessions) if v2 else sorted(data.sinal.unique())
    entries = days.searchsorted(pd.DatetimeIndex(signals), side="right" if v2 else "left")
    if entries[-1] >= len(days) or (entries[1:] <= entries[:-1]).any():
        raise ValueError("Calendário sem sessão de execução")
    dates = days[entries]
    if ((dates - pd.DatetimeIndex(signals)).days > 4).any():
        raise ValueError("Revisar calendário B3")
    events = {}
    for (isin, day), factor in factors.items():
        events.setdefault(isin, {})[pd.Timestamp(day)] = factor
    rows = []
    lookup = prices.set_index(["ISIN", "Data"], verify_integrity=True)
    close = lookup[lac.p.PRICE].to_dict()
    tickers = lookup.Ticker.to_dict()
    before = prices.groupby("ISIN")[lac.p.PRICE].shift()
    changed = prices.DISMES.ne(prices.groupby("ISIN").DISMES.shift())
    flags = prices[changed & prices.ESPECI.str.contains(r"\bE[A-Z]*[GBX]", na=False)
                   | (prices[lac.p.PRICE] / before - 1).abs().ge(.5)]
    marks = set(zip(flags.ISIN, flags.Data))
    groups = dict(tuple(data.groupby("sinal")))
    for signal, a, b in zip(signals, dates, dates[1:]):
        g = groups.get(signal, data.iloc[:0])
        row = dict(sinal=signal, inicio=str(a.date()), fim=str(b.date()))
        values, missing, adjustments = [], [], []
        between = days[(days > a) & (days <= b)]
        for ticker, isin in zip(g.codigo, g.ISIN):
            start, end = (isin, a), (isin, b)
            if isin == "BRARCTCTF008" and a < pd.Timestamp("2023-01-26") <= b:
                end = ("BRRZATCTF009", b)
                adjustments.append("ARCT11 → RZAT11")
            if v2 and isin == "BRNCHBCTF000" and a < pd.Timestamp("2025-03-17") <= b:
                end = ("BRFYTOCTF008", b)
                adjustments.append("NCHB11 → FYTO11")
            if v2 and isin == "BRNCHBCTF000" and signal == "2025-03-17":
                # O sinal usa a última cotação de NCHB11. Ambas as execuções são de FYTO11.
                ticker, isin = "FYTO11", "BRFYTOCTF008"
                start, end = (isin, a), (isin, b)
                adjustments.append("NCHB11 → FYTO11")
            changes = {d: f for d, f in events.get(isin, {}).items() if a <= d < b}
            for day, factor in changes.items():
                if factor is not None:
                    adjustments.append(f"{ticker} {day.date()} ×{factor:g}" if float(factor).is_integer()
                                       else f"{ticker} {day.date()} ×{factor}")
            ex = {days[days.searchsorted(d, side="right")] for d in changes}
            unknown = any((isin, d) in marks and d not in ex
                          and (ticker, str(d.date())) not in REVIEWED for d in between)
            value = interval_return(close.get(start), close.get(end), list(changes.values()))
            if value is None or unknown or tickers.get(start) != ticker:
                missing.append(ticker)
            else:
                values.append(value)
        expected = len(g) if v2 else 20
        if v2:
            row["posicoes"] = expected
        row.update(cobertura=len(values), retorno=round(math.fsum(values)/expected, 12)
                   if expected and len(values) == expected else None)
        if missing:
            row["falhas"] = missing
        if adjustments:
            row["ajustes"] = adjustments
        rows.append(row)
    return rows


def run():
    raw = (OUT / "simulacao.json").read_bytes()
    published = json.loads(raw)
    if published["tipo"] != "SIMULACAO_RETROSPECTIVA":
        raise ValueError("Origem incompatível")
    result = dict(versao=1, tipo=published["tipo"], metodo=published["metodo"],
                  ranking_sha256=hashlib.sha256(raw).hexdigest())
    q = pd.read_parquet(".radar-cache/b3/prices.parquet", columns=[
        "Data", "Ticker", "ISIN", "DISMES", "ESPECI", "QUATOT", lac.p.PRICE])
    q = q[(q.Data >= "2017-11-01") & (q.QUATOT > 0)].sort_values(["ISIN", "Data"])
    days = pd.DatetimeIndex(sorted(q.Data.unique()))
    archive, _ = lac.p.read_archive(lac.p.BASE / "g20.zip")
    factors = capital_events(archive)
    for kind in ["acoes", "fiis"]:
        top = pd.read_parquet(lac.LOCAL / f"top_{kind}.parquet")
        data = verified_selection(kind, published[kind], top)
        valid = q.ISIN.isin([*data.ISIN.unique(), "BRRZATCTF009"])
        result[kind] = simulate(data, q[valid], days, factors)
        failed = [(d["sinal"], d["falhas"]) for d in result[kind] if "falhas" in d]
        print(kind, len(result[kind]), "lacunas", failed)
    dates = {w[k] for w in result["acoes"] for k in ("inicio", "fim")}
    etf = q[q.ISIN.eq("BRIVVBCTF001") & q.Ticker.eq("IVVB11")]
    if (etf[lac.p.PRICE].pct_change().abs().gt(.25).any()
            or any(key[0] == "BRIVVBCTF001" for key in factors)):
        raise ValueError("Revisar eventos de IVVB11 antes de atualizar")
    levels = etf.set_index("Data", verify_integrity=True)[lac.p.PRICE]
    result["ivvb11"] = [dict(data=str(d.date()), valor=round(100*v/levels.iloc[0], 9))
                        for d, v in levels.items() if str(d.date()) in dates and v > 0]
    tmp = OUT / "retornos.tmp"
    tmp.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":"),
                              allow_nan=False) + "\n", encoding="utf8", newline="\n")
    tmp.replace(OUT / "retornos.json")


if __name__ == "__main__":
    run()

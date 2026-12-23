"""Auditoria local COTAHIST. Sem escrita no lake, publicação ou ajustes de preços."""
from __future__ import annotations

import argparse
from hashlib import sha256
from io import BufferedReader
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.point_in_time import B3_COTAHIST_URL, _atomic_json, _atomic_parquet

CACHE = ROOT / ".radar-cache/b3"
RESULTS = ROOT / "research/radar/resultados"
LAKE = ROOT / "data/lake/snapshots"
PRICE = "PREÇO ATUAL (R$)"
VOL = "Volume_Financeiro"
CUTS = ["2016-11-07", "2016-11-10", "2016-11-17", "2017-10-17", "2017-12-29",
        "2018-01-16", "2018-01-23", "2018-01-31", "2018-12-20", "2019-12-20",
        "2020-03-23", "2020-03-31", "2020-05-29", "2020-11-30", "2025-01-31"]


def read_spot(archive: Path, year: int):
    """Lê apenas o mercado à vista e mantém moeda, fator, lote, código e distribuição."""
    rows = []
    with ZipFile(archive) as z:
        if len(z.infolist()) != 1 or z.infolist()[0].file_size > 2_000_000_000:
            raise ValueError("ZIP COTAHIST fora do limite de um arquivo de 2 GB")
        with BufferedReader(z.open(z.namelist()[0]), buffer_size=2**20) as f:
            header = f.readline()
            if not header.startswith(f"00COTAHIST.{year}".encode()):
                raise ValueError("Ano incorreto ou cabeçalho inválido")
            for n, raw in enumerate(f, 2):
                if raw.startswith(b"99"):
                    if raw[2:15] != header[2:15] or f.read(1):
                        raise ValueError("Trailer incorreto")
                    break
                if not raw.startswith(b"01"):
                    raise ValueError(f"Tipo de registro inesperado em {n}")
                if raw[24:27] != b"010":
                    continue
                line = raw.rstrip(b"\r\n")
                if len(line) != 245:
                    line = line.decode("utf8").encode("latin1")
                if len(line) != 245 or line[2:6] != str(year).encode():
                    raise ValueError(f"Registro inconsistente em {n}")
                rows.append((line[2:10], line[10:12], line[12:24], line[27:39],
                             line[39:49], line[52:56], int(line[108:121]), int(line[152:170]),
                             int(line[170:188]), int(line[210:217]), line[230:242], line[242:245]))
            else:
                raise ValueError("Trailer ausente")
    trailer = int(raw[31:42])
    if trailer != n and not (year >= 2025 and trailer == n - 2):
        raise ValueError(f"{archive}: {n} linhas, trailer {trailer}")
    if not rows:
        raise ValueError("Sem registros à vista")
    df = pd.DataFrame(rows, columns=["Data", "BDI", "Ticker", "NOMRES", "ESPECI", "Moeda",
                                     "PREULT", "QUATOT", "VOLTOT", "FATCOT", "ISIN", "DISMES"])
    for col in df.select_dtypes(include="object"):
        df[col] = df[col].astype("category").map(lambda x: x.decode("latin1").strip())
    df["Data"] = pd.to_datetime(df.Data.astype(str), format="%Y%m%d")
    # Os campos originais em centavos permanecem auditáveis, inclusive antes do Real.
    reais = df.Moeda.eq("R$") & (df.FATCOT > 0)
    df[PRICE] = (df.PREULT / 100 / df.FATCOT).where(reais & df.PREULT.gt(0))
    df[VOL] = (df.VOLTOT / 100).where(reais)
    return df, dict(geracao=header[23:31].decode(), registros=n, trailer=trailer)


def panel(prices, dates):
    """Diagnóstico conservador pelo pregão estritamente anterior, sem carregar defasados."""
    out = []
    prices = prices.sort_values("Data")
    sessions = pd.DatetimeIndex(prices.Data.unique())
    for date in sorted(set(dates)):
        i = sessions.searchsorted(pd.Timestamp(date))
        if not i or (pd.Timestamp(date) - sessions[i - 1]).days > 7:
            continue
        last = sessions[i - 1]
        left = prices.Data.searchsorted(last - pd.offsets.Day(120))
        right = prices.Data.searchsorted(last, side="right")
        market = prices.iloc[left:right]
        market = market.loc[~market.duplicated(["Data", "Ticker"], keep=False)]
        market = market.loc[market[PRICE].notna() & market.ISIN.str.fullmatch(r"BR[A-Z0-9]{10}")
                            & market.Data.ge("1995-05-15")]
        keys = ["Ticker", "ISIN"]
        seen = market.loc[market.Data.eq(last)].set_index(keys).copy()
        for name, delta in (("2m", pd.DateOffset(months=2)), ("3m", pd.DateOffset(months=3)),
                            ("30d", pd.offsets.Day(30)), ("120d", pd.offsets.Day(120))):
            if sessions[0] > last - delta:
                seen["volume_" + name] = seen["n_" + name] = np.nan
                seen[f"volume_{name}_pregoes"] = np.nan
                continue
            sample = market.loc[market.Data.gt(last - delta)]
            stats = sample.groupby(keys, observed=True)[VOL].agg(["mean", "count", "sum"])
            seen["volume_" + name] = stats["mean"]
            seen["n_" + name] = stats["count"]
            n = i - sessions.searchsorted(last - delta, side="right")
            seen[f"volume_{name}_pregoes"] = stats["sum"] / n
        ret = market.groupby(keys, observed=True)[PRICE].pct_change(fill_method=None)
        seen["VOLATILIDADE"] = (market.assign(ret=ret).groupby(keys, observed=True)
                               .ret.std() * np.sqrt(252) * 100)
        if sessions[0] > last - pd.offsets.Day(120):
            seen["VOLATILIDADE"] = np.nan
        seen["Data_Execucao"] = date
        out.append(seen.reset_index())
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def annual(year, local):
    url = B3_COTAHIST_URL.format(year=year)
    name = url.rsplit("/", 1)[1]
    path = CACHE / name
    if not path.exists() and local and (local / name).exists():
        path = local / name
    if not path.is_file():
        raise FileNotFoundError(f"{name}: informe --local com arquivos autorizados. Sem acesso à rede.")
    if path.stat().st_size > 300_000_000:
        raise ValueError("Arquivo ZIP maior que o limite de 300 MB")
    with path.open("rb") as f:
        digest = sha256()
        for block in iter(lambda: f.read(2**20), b""):
            digest.update(block)
        digest = digest.hexdigest()
    part = CACHE / f"{year}-{digest}.parquet"
    meta = part.with_suffix(".json")
    if part.exists() and meta.exists():
        record = json.loads(meta.read_text(encoding="utf8"))
        if record["sha256"] != digest or record["ano"] != year:
            raise ValueError("Índice do cache inconsistente")
        return pd.read_parquet(part), record
    df, record = read_spot(path, year)
    record.update(ano=year, url=url, bytes=path.stat().st_size, sha256=digest,
                  inicio=str(df.Data.min().date()), fim=str(df.Data.max().date()),
                  vista=len(df), pregoes=df.Data.nunique(), tickers=df.Ticker.nunique(),
                  moedas=sorted(df.Moeda.unique()), unitario_brl=int(df[PRICE].count()),
                  fator_nao_unitario=int(df.FATCOT.ne(1).sum()),
                  codigos_br12=int(df.ISIN.str.fullmatch(r"BR[A-Z0-9]{10}").sum()),
                  duplicados=int(df.duplicated(["Data", "Ticker"], keep=False).sum()))
    _atomic_parquet(df, part)
    _atomic_json(record, meta)
    return df, record


def inventory(df):
    """Contagens por classificação do arquivo, sem atribuir o universo do Radar."""
    brl = df.loc[df[PRICE].notna()]
    result = dict(primeiro_brl=str(brl.Data.min().date()) if len(brl) else None,
                  datas_fora_de_ordem=int(df.Data.diff().dt.days.lt(0).sum()))
    samples = {"bdi12": df.BDI.eq("12"), "on_pn_unt": df.ESPECI.str.startswith(("ON", "PN", "UNT"))}
    for name, keep in samples.items():
        cut = df[keep]
        counts = cut.groupby("Data").Ticker.nunique()
        complete = counts[counts.ge(20)]
        result[name] = dict(linhas=len(cut), tickers=cut.Ticker.nunique(),
                            inicio=str(cut.Data.min().date()) if len(cut) else None,
                            dias_20=len(complete),
                            primeiro_20=str(complete.index.min().date()) if len(complete) else None,
                            preco_brl=int(cut[PRICE].notna().sum()),
                            volume_brl=int(cut[VOL].notna().sum()))
    return result


def overlap(daily, prices, lake=LAKE):
    """Igualdade a 1e-8. Nenhuma data é escolhida por maximização da coincidência."""
    details = []
    config = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf8"))["filters"]
    tests = [
        ("acoes", "Ação", "Preço", "Volume Diário Médio (3 meses)", config["acoes"]["volume_min"]),
        ("fii", "FUNDOS", PRICE, "LIQUIDEZ DIÁRIA (R$)", config["liquidez_min"]),
    ]
    for (asset, key, price, volume, limit) in tests:
        for path in sorted(lake.glob(f"*/{asset}_universe.parquet")):
            date = path.parent.name
            orig = pd.read_parquet(path)
            market = daily[daily.Data_Execucao.eq(date)]
            if orig.empty or market.empty:
                continue
            regime = ("Funds Explorer" if asset == "fii" else
                      "Fundamentus" if "Fonte Dados" in orig and
                      orig["Fonte Dados"].str.startswith("Fundamentus").all() else "ações legado")
            orig = orig[[key, price, volume]].rename(columns={key: "Ticker", price: "p", volume: "v"})
            both = orig.merge(market, how="left", on="Ticker", validate="many_to_one")
            # D0 é controle ex post e jamais entra nos sinais, mesmo se tiver maior coincidência.
            current = prices.loc[prices.Data.eq(date), ["Ticker", PRICE]]
            current = current.loc[~current.Ticker.duplicated(keep=False)].set_index("Ticker")[PRICE]
            same_day = both.Ticker.map(current)
            rec = pd.DataFrame(dict(ticker=both.Ticker, data=date, regime=regime,
                                    pregao=str(market.Data.iloc[0].date()), n=1,
                                    preco_fonte=both.p.notna(), volume_fonte=both.v.notna(),
                                    volume_fonte_zero=both.v.eq(0), pareados=both[PRICE].notna(),
                                    preco_pares=both[PRICE].notna() & both.p.notna(),
                                    preco_igual=(both[PRICE] - both.p).abs().le(1e-8),
                                    d0_pareados=same_day.notna(),
                                    d0_igual=(same_day - both.p).abs().le(1e-8),
                                    bdi12=both.BDI.eq("12")))
            for window in ("2m", "3m", "30d", "120d"):
                for denom in ("", "_pregoes"):
                    label = window + denom
                    candidate = both["volume_" + label]
                    pair = candidate.notna() & both.v.notna()
                    gap = (candidate - both.v).abs()
                    rec[label + "_pares"] = pair
                    rec[label + "_igual"] = gap.le(1e-8)
                    rec[label + "_ate1pct"] = both.v.gt(0) & gap.le(both.v * 0.01)
                    rec[label + "_troca_piso"] = pair & (candidate.gt(limit) != both.v.gt(limit))
            details.append(rec)
    if not details:
        return pd.DataFrame(), pd.DataFrame()
    micro = pd.concat(details, ignore_index=True)
    counts = micro.drop(columns="ticker").groupby(["regime", "data", "pregao"]).sum().reset_index()
    return counts, micro


# Casos conferidos em fontes externas individualizadas em B3.md. Somente teste de sanidade.
EVENTS = [
    ("ITSA4", "2024-02-23", "dividendo", 1, 0.3005),
    ("ITSA4", "2024-06-21", "JCP bruto", 1, 0.0946),
    ("ITSA4", "2024-12-03", "bonificação", 1.05, 0),
    ("MGLU3", "2024-05-27", "grupamento", 0.1, 0),
    ("ALZR11", "2025-05-06", "desdobramento", 10, 0),
]


def event_checks(prices):
    cases = []
    for ticker, day, kind, factor, cash in EVENTS:
        series = prices.loc[prices.Ticker.eq(ticker)].sort_values("Data")
        prev, ex = series[series.Data.lt(day)], series[series.Data.eq(day)]
        if prev.empty or len(ex) != 1:
            continue
        a, b = prev.iloc[-1], ex.iloc[0]
        if a.ISIN != b.ISIN or a.DISMES == b.DISMES:
            raise ValueError(f"Conferir evento {ticker} {day}")
        cases.append(dict(ticker=ticker, data=day, tipo=kind,
                          retorno_preco_pct=round((b[PRICE] / a[PRICE] - 1) * 100, 5),
                          retorno_evento_pct=round(((factor*b[PRICE]+cash) / a[PRICE] - 1) * 100, 5)))
    return cases


def compare_foundation(prices, path):
    """Conferência em blocos do arquivo local da primeira reconstrução."""
    old = pd.read_parquet(path).sort_values(["Data", "Ticker"])
    left, right = old.Data.min(), old.Data.max()
    current = prices.loc[prices.Data.between(left, right)]
    fields = ["ISIN", "NOMRES", "ESPECI", "QUATOT", VOL, PRICE]
    metrics = dict(inicio=str(left.date()), fim=str(right.date()), linhas_antigas=len(old),
                   linhas_novas=len(current), sha256=sha256(path.read_bytes()).hexdigest(),
                   apenas_novas=0, apenas_antigas=0, fator_nao_unitario=0, preco_invalido=0,
                   preco_bruto_diverge=0, divergencias={k: 0 for k in fields})
    for y in range(left.year, right.year + 1):
        a = old.loc[old.Data.dt.year.eq(y)]
        b = current.loc[current.Data.dt.year.eq(y)]
        both = a.merge(b, how="outer", on=["Data", "Ticker"], suffixes=["_old", ""],
                       indicator=True, validate="one_to_one")
        metrics["apenas_antigas"] += int(both._merge.eq("left_only").sum())
        metrics["apenas_novas"] += int(both._merge.eq("right_only").sum())
        both = both[both._merge.eq("both")]
        metrics["fator_nao_unitario"] += int(both.FATCOT.ne(1).sum())
        metrics["preco_invalido"] += int(both[PRICE].isna().sum())
        metrics["preco_bruto_diverge"] += int((both[PRICE + "_old"] - both.PREULT/100)
                                             .abs().gt(1e-8).sum())
        for name in fields:
            x, y0 = both[name], both[name + "_old"]
            different = x.astype(object).ne(y0.astype(object)) & ~(x.isna() & y0.isna())
            metrics["divergencias"][name] += int(different.sum())
    return metrics


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true", help="Compatibilidade, sempre sem rede")
    ap.add_argument("--local", type=Path, help="Diretório de ZIPs anuais já arquivados")
    ap.add_argument("--foundation", type=Path, help="b3_cotahist.parquet legado a conferir")
    ap.add_argument("--start", type=int, default=1986)
    ap.add_argument("--end", type=int, default=2026)
    args = ap.parse_args()
    if args.end < args.start or args.start < 1986:
        ap.error("Intervalo inválido")
    records = []
    prices = []
    cases = []
    full = (args.start, args.end) == (1986, 2026)
    local = CACHE if full else CACHE / f"{args.start}-{args.end}"
    outputs = RESULTS if full else local / "resultados"
    for year in range(args.end, args.start - 1, -1):
        df, record = annual(year, args.local)
        record.update(inventory(df))
        print(year, record["vista"], record["pregoes"], flush=True)
        sample = df[df.Ticker.isin(["PAB 5", "PABY11", "FAMB11B", "FAMB11", "VVAR3", "VIIA3",
                                    "BHIA3", "BRML3", "BCFF11", "PETR4", "KNRI11", "HGLG11",
                                    "KNCR11", "EURO11", "VALE5", "VALE3", "MGLU3", "ALZR11"])]
        if not sample.empty:
            cases.append(sample[["Data", "Ticker", "ISIN", "BDI"]])
        if year >= 2016:
            prices.append(df)
        records.append(record)
    _atomic_json({"arquivos": records[::-1]}, outputs / "b3_arquivos.json")
    if cases:
        cases = pd.concat(cases, ignore_index=True)
        periods = cases.groupby(["Ticker", "ISIN", "BDI"], observed=True).Data.agg(["min", "max", "size"])
        periods.to_csv(outputs / "b3_casos.csv")
    if prices:
        market = pd.concat(prices[::-1], ignore_index=True).sort_values(["Data", "Ticker"])
        _atomic_parquet(market, local / "prices.parquet")
        dates = CUTS + [d.name for d in LAKE.iterdir() if d.is_dir()]
        daily = panel(market, dates)
        _atomic_parquet(daily, local / "painel.parquet")
        _atomic_json({"eventos": event_checks(market)}, outputs / "b3_eventos.json")
        counts, details = overlap(daily, market) if not daily.empty else (pd.DataFrame(), None)
        if not counts.empty:
            counts.to_csv(outputs / "b3_sobreposicao.csv", index=False)
            _atomic_parquet(details, local / "comparacao_ativo.parquet")
        if args.foundation:
            _atomic_json(compare_foundation(market, args.foundation), outputs / "b3_fundacao.json")


if __name__ == "__main__":
    main()

"""Teste local de insumos de FIIs. Nenhuma saída é um ranking publicável."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from src.cleaner import _parse_percent
from src.point_in_time import _atomic_json, _atomic_parquet, download_archive

CACHE = ROOT / ".radar-cache/fiis"
B3 = ROOT / ".radar-cache/b3"
RESULT = ROOT / "research/radar/resultados"
LAKE = ROOT / "data/lake/snapshots"
URL = "https://dados.cvm.gov.br/dados/"
PRICE = "PREÇO ATUAL (R$)"
VOLUME = "LIQUIDEZ DIÁRIA (R$)"
EQUITY = "PATRIMÔNIO LÍQUIDO"
YIELD = "DY (12M) MÉDIA"
RETURN = "RENTAB. PERÍODO"
KEY = ["CNPJ", "Data_Referencia", "Versao"]
ID = ["CNPJ", "ISIN"]
ALIAS = {"CNPJ_Fundo": "CNPJ", "CNPJ_Fundo_Classe": "CNPJ",
         "CNPJ_Classe": "CNPJ", "Numero_Cotistas": "NUM. COTISTAS",
         "Rentabilidade_Efetiva_Mes": RETURN, "Dividend_Yield_Mes": "DY_CVM",
         "Codigo_ISIN": "ISIN", "Patrimonio_Liquido": EQUITY,
         "Valor_Patrimonial_Cotas": "VPA", "Total_Numero_Cotistas": "NUM. COTISTAS",
         "Percentual_Dividend_Yield_Mes": "DY_CVM",
         "Percentual_Rentabilidade_Efetiva_Mes": RETURN,
         "Percentual_Despesas_Taxa_Administracao": "despesa_adm"}
MONTH = [EQUITY, "VPA", "NUM. COTISTAS", "DY_CVM", RETURN, "despesa_adm",
         "Cotas_Emitidas", "Percentual_Amortizacao_Cotas_Mes"]
QUARTER = ["Taxa_Administracao_Contabil", "Taxa_Desempenho_Contabil", "Rendimentos_Declarados"]


def archives(start, end):
    for year in range(start, end + 1):
        for period in ("mensal", "trimestral", "anual"):
            name = f"inf_{period}_fii_{year}.zip"
            yield period, name, URL + f"FII/DOC/INF_{period.upper()}/DADOS/{name}"
    for name in ("cad_fi_hist.zip", "registro_fundo_classe.zip"):
        yield "cad", name, URL + "FI/CAD/DADOS/" + name
    for month in pd.period_range("2025-05", "2026-11", freq="M"):
        if start <= month.year <= end:
            name = f"inf_mensal_fiagro_{month.strftime('%Y%m')}.zip"
            yield "fiagro", name, URL + "FIAGRO/DOC/INF_MENSAL/DADOS/" + name


def read_part(path, part, fields):
    """Lê apenas as colunas da análise, sem extrair arquivos com dados pessoais."""
    with ZipFile(path) as zipped:
        hits = [n for n in zipped.infolist() if part in n.filename and n.filename.endswith(".csv")]
        if len(hits) != 1 or hits[0].file_size > 200_000_000:
            raise ValueError(f"Membro inesperado em {path.name}: {part}")
        with zipped.open(hits[0]) as stream:
            data = pd.read_csv(stream, sep=";", encoding="latin1", low_memory=False,
                               dtype={"CNPJ_Classe": "string", "CNPJ_Fundo": "string",
                                      "CNPJ_Fundo_Classe": "string"},
                               usecols=lambda c: ALIAS.get(c, c) in fields).rename(columns=ALIAS)
    missing = set(fields) - set(data) - {"Tipo_Fundo_Classe"}
    if missing or data.columns.duplicated().any():
        raise ValueError(f"Layout inesperado em {path.name}/{part}: {sorted(missing)}")
    if "CNPJ" in data:
        data["CNPJ"] = data.CNPJ.str.replace(r"^(\d{2})(\d{3})(\d{3})(\d{4})(\d{2})$",
                                             r"\1.\2.\3/\4-\5", regex=True)
    return data


def join_report(general, detail):
    # O complemento não identifica se a linha é de Fundo ou Classe.
    # Uma junção muitos-para-muitos pode combinar entregas e PL de versões distintas.
    general = general.copy()
    general["ambiguo"] = general.duplicated(KEY, keep=False)
    duplicate = detail.duplicated(KEY, keep=False)
    combined = general.merge(detail.loc[~duplicate], how="left", on=KEY, validate="m:1", indicator=True)
    combined["ambiguo"] |= combined.pop("_merge").ne("both")
    combined.loc[combined.ambiguo, detail.columns.difference(KEY)] = np.nan
    return combined


def report(path, period):
    if period == "fiagro":
        df = read_part(path, path.stem, KEY + ["ISIN", "Data_Entrega", "Classe_Unica"] + MONTH)
        for col in ["DY_CVM", RETURN, "despesa_adm", "Percentual_Amortizacao_Cotas_Mes"]:
            df[col] = df[col] / 100  # hipótese de escala percentual específica do FIAGRO
        df["ambiguo"] = df.duplicated(KEY, keep=False)
        df.loc[df.ambiguo, MONTH] = np.nan
        return normalize(df, MONTH)
    general = read_part(path, "_geral_", KEY + ["Data_Entrega", "ISIN", "Tipo_Fundo_Classe",
                                                "Mandato", "Segmento_Atuacao"])
    fields = {"mensal": MONTH, "anual": ["Politica_Remuneracao"], "trimestral": QUARTER}[period]
    part = "_resultado_contabil_financeiro_" if period == "trimestral" else "_complemento_"
    detail = read_part(path, part, KEY + fields)
    combined = join_report(general, detail)
    combined = normalize(combined, fields)
    if period == "anual":
        combined = fee_hypothesis(combined)
    return combined


def normalize(combined, fields):
    for col in ["Data_Referencia", "Data_Entrega"]:
        combined[col] = pd.to_datetime(combined[col], errors="raise")
    combined["ISIN"] = combined.ISIN.astype("string").str.strip().str.upper()
    combined["ISIN"] = combined.ISIN.where(combined.ISIN.str.fullmatch(r"BR[A-Z0-9]{10}"))
    for col in fields:
        if col != "Politica_Remuneracao":
            combined[col] = pd.to_numeric(combined[col], errors="raise")
    return combined


def fee_hypothesis(annual):
    """Teste de extração isolado. Não alimenta a taxa contratual do Radar."""
    text = annual.pop("Politica_Remuneracao").astype("string").str.lower()
    percents = text.str.findall(r"(\d+(?:[.,]\d+)?)\s*%")
    annual["texto"] = text.notna()
    annual["performance"] = text.str.contains("performance|desempenho", na=False)
    annual["multiplas_taxas"] = percents.str.len().gt(1)
    simple = (percents.str.len().eq(1) & text.str.contains("administra", na=False)
              & ~annual.performance)
    number = percents.str[0].astype("string").str.replace(",", ".", regex=False)
    annual["adm_texto"] = pd.to_numeric(number.where(simple), errors="coerce").astype(float) / 100
    return annual


def coverage(df, period, name):
    versions = df.groupby(KEY[:2]).Versao.min()
    info = dict(arquivo=name, periodo=period, linhas=len(df), cnpjs=df.CNPJ.nunique(),
                ref_min=str(df.Data_Referencia.min().date()), ref_max=str(df.Data_Referencia.max().date()),
                entrega_min=str(df.Data_Entrega.min().date()), entrega_max=str(df.Data_Entrega.max().date()),
                chaves_sem_v1=int(versions.gt(1).sum()), chaves=len(versions),
                ambiguos=int(df.ambiguo.sum()))
    columns = {"mensal": MONTH, "fiagro": MONTH, "trimestral": QUARTER,
               "anual": ["texto", "performance", "multiplas_taxas", "adm_texto"]}[period]
    fields = []
    for col in ["CNPJ", "ISIN", "Versao", "Data_Entrega", *columns]:
        s = df[col]
        fields.append(dict(arquivo=name, campo=col, n=len(s), nulos=int(s.isna().sum()),
                           pct_nulos=round(100 * s.isna().mean(), 3), zeros=int(s.eq(0).sum()),
                           negativos=int(s.lt(0).sum()) if pd.api.types.is_numeric_dtype(s) else None))
    return info, fields


def available(df, signal):
    """Data_Entrega sem hora. Nunca usa o dia da entrega, meses em curso ou versões futuras."""
    cutoff = pd.Timestamp(signal).normalize()
    block = df.loc[df.Data_Entrega.lt(cutoff) &
                   (df.Data_Referencia + pd.offsets.MonthEnd(0)).lt(cutoff)].dropna(subset=KEY)
    block = block.sort_values(["CNPJ", "Data_Referencia", "Data_Entrega", "Versao"])
    return block.drop_duplicates(KEY[:2], keep="last").copy()


def month_closes(prices):
    # Exigimos negócio na última sessão de cada mês, sem carregar cotação antiga.
    month = prices.Data.dt.to_period("M")
    close = prices.loc[prices.Data.eq(prices.groupby(month).Data.transform("max")),
                       ["Data", "ISIN", PRICE]].copy()
    close["Data_Referencia"] = close.Data.dt.to_period("M").dt.to_timestamp()
    close = close.loc[close[PRICE].gt(0) & close.ISIN.notna()]
    close = close.drop_duplicates(["Data_Referencia", "ISIN"], keep=False)
    return close.drop(columns="Data").rename(columns={PRICE: "fechamento_mes"})


def monthly_asof(df, signal):
    d = available(df, signal)
    if d.ISIN.notna().sum() == 0:
        return d.iloc[:0]
    # Não usar lacunas, mudanças de ISIN ou 12 observações esparsas como 12 meses.
    d["mes"] = d.Data_Referencia.dt.year * 12 + d.Data_Referencia.dt.month
    grouped = d.groupby(ID, sort=False)
    last_vpa = grouped.VPA.shift().where(grouped.mes.diff().eq(1))
    last_close = grouped.fechamento_mes.shift().where(grouped.mes.diff().eq(1))
    d["rendimento_inferido"] = d.DY_CVM * last_vpa.where(last_vpa.gt(0))
    d["dy_preco"] = d.rendimento_inferido / d.fechamento_mes
    d["ret_preco"] = d.fechamento_mes / last_close * (1 + d.dy_preco) - 1
    consecutive = d.mes.sub(grouped.mes.shift(11)).eq(11)
    for source, dest in [("DY_CVM", YIELD), ("dy_preco", "dy_12m_preco")]:
        avg = grouped[source].rolling(12, min_periods=12).mean().droplevel(ID)
        d[dest] = avg.reindex(d.index).where(consecutive)
    latest = d.drop_duplicates("CNPJ", keep="last").dropna(subset=["ISIN"])
    return latest.loc[~latest.ambiguo].drop_duplicates("ISIN", keep=False)


def build_panel(monthly, annual, market):
    frames = []
    for signal, session in market.groupby("Data_Execucao", sort=True):
        cutoff = pd.Timestamp(signal)
        if not session.Data.lt(cutoff).all():
            raise ValueError("Pregão posterior ao corte permitido")
        fundamentals = monthly_asof(monthly, cutoff)
        if fundamentals.empty:
            continue
        policy = available(annual, cutoff).drop_duplicates("CNPJ", keep="last")
        policy = policy.loc[~policy.ambiguo, ID + ["adm_texto", "Data_Entrega"]]
        prices = session.drop_duplicates("ISIN", keep=False).drop_duplicates("Ticker", keep=False)
        prices = prices[["Ticker", "ISIN", PRICE, "Data", "volume_120d"]].rename(columns={
            "Ticker": "FUNDOS", "Data": "Pregao", "volume_120d": VOLUME})
        match = prices.merge(fundamentals, on="ISIN", validate="1:1")
        match = match.merge(policy.rename(columns={"Data_Entrega": "entrega_politica"}),
                            on=ID, how="left", validate="1:1")
        match["Data"] = cutoff
        match["P/VP"] = match[PRICE] / match.VPA.replace(0, np.nan)
        match["Natureza"] = "SIMULACAO_RETROSPECTIVA_COM_PROXIES"
        frames.append(match)
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).sort_values(["Data", "FUNDOS"])


def with_agro(panel, other):
    # Um ISIN em dois regimes com mesma competência ou CNPJs diferentes é ambíguo.
    union = pd.concat([panel.assign(Fonte="FII"), other.assign(Fonte="FIAGRO")],
                      ignore_index=True)
    keys = ["Data", "ISIN"]
    group = union.groupby(keys)
    keep = union.Data_Referencia.eq(group.Data_Referencia.transform("max"))
    same_entity = group.CNPJ.transform("nunique").eq(1)
    return union.loc[keep & same_entity].drop_duplicates(keys, keep=False).sort_values(["Data", "FUNDOS"])


def first_windows(monthly, prices):
    """Primeiras janelas parciais com fechamento D-1. Não aplica filtros nem faz ranking."""
    early = monthly.loc[monthly.Data_Referencia.lt("2018-06-01")]
    prices = prices.loc[prices.Data.between("2016-11-01", "2018-05-31")]
    sessions = sorted(prices.Data.unique())
    targets = {"PL_VPA": ["VPA", EQUITY], "DY_12_contiguos": [YIELD],
               "DY_12_preco": ["dy_12m_preco"]}
    found = {}
    for i, day in enumerate(sessions[1:]):
        if len(found) == 2 * len(targets):
            break
        if "PL_VPA_20" in found and pd.Timestamp(day) < pd.Timestamp("2017-09-01"):
            continue  # a primeira referência no arquivo é setembro de 2016
        d = monthly_asof(early, day)
        if d.empty:
            continue
        market = prices.loc[prices.Data.eq(sessions[i]) & prices[PRICE].gt(0)]
        market = market.drop_duplicates("ISIN", keep=False)
        candidates = d.merge(market, on="ISIN", validate="1:1")
        for label, cols in targets.items():
            n = len(candidates.dropna(subset=cols))
            for minimum in (1, 20):
                if n >= minimum:
                    found.setdefault(f"{label}_{minimum}", dict(sinal=str(pd.Timestamp(day).date()),
                                     pregao=str(pd.Timestamp(sessions[i]).date()), linhas=n))
    return found


def registry(monthly, panel):
    # Diagnóstico ex post. Jamais restringe os constituintes históricos.
    register = read_part(CACHE / "registro_fundo_classe.zip", "registro_fundo.csv",
                         ["CNPJ", "Data_Cancelamento", "Tipo_Fundo", "Situacao"])
    recent = register.loc[register.Tipo_Fundo.eq("FII")]
    inactive = recent.loc[recent.Data_Cancelamento.notna() & recent.Situacao.eq("Cancelado")]
    canceled = set(inactive.CNPJ)
    universe = set(monthly.CNPJ.dropna())
    collisions = monthly.groupby(["ISIN", "Data_Referencia"]).CNPJ.nunique()
    exclusive = canceled - set(recent.loc[~recent.Situacao.eq("Cancelado"), "CNPJ"])
    result = dict(cnpj_mensais=len(universe), cancelados_fii=inactive.CNPJ.nunique(),
                  nos_mensais=len(canceled & universe),
                  no_painel=len(canceled & set(panel.CNPJ)),
                  apenas_cancelados_no_painel=len(exclusive & set(panel.CNPJ)),
                  isin_mes_varios_cnpj=int(collisions.gt(1).sum()),
                  maximo_cnpj_isin_mes=int(collisions.max()))
    for part, col in [("taxa_adm", "TAXA_ADM"), ("taxa_perfm", "VL_TAXA_PERFM")]:
        hist = read_part(CACHE / "cad_fi_hist.zip", f"cad_fi_hist_{part}.csv", ["CNPJ_FUNDO", col])
        result[part] = dict(cnpjs=hist.CNPJ_FUNDO.nunique(),
                            nos_mensais=len(set(hist.CNPJ_FUNDO) & universe),
                            com_valor=len(set(hist.loc[hist[col].notna(), "CNPJ_FUNDO"]) & universe))
    return result


def original_vintage(folder, monthly):
    source = json.loads((ROOT / "data/point_in_time/source_manifest.json").read_text(encoding="utf8"))
    result, retained = [], []
    for item in source["sources"]["cvm_fii"]["files"]:
        path = folder / Path(item["path"]).name
        if sha256(path.read_bytes()).hexdigest() != item["sha256"]:
            raise ValueError(f"Arquivo diferente do manifesto anterior: {path.name}")
        raw = report(path, "mensal")
        cols = KEY + ["Data_Entrega"]
        archived = raw[cols].drop_duplicates()
        year = archived.Data_Referencia.dt.year.min()
        current = monthly.loc[monthly.Data_Referencia.dt.year.eq(year), cols].drop_duplicates()
        cmp = archived.merge(current, how="outer", indicator=True, on=cols)
        lost = cmp.loc[cmp._merge.eq("left_only"), cols]
        retained.append(raw.merge(lost, on=cols, validate="m:1").assign(sha256_anterior=item["sha256"]))
        result.append(dict(ano=int(year), arquivo_original=item["sha256"], chaves_antigas=len(archived),
                           ausentes_agora=int(cmp._merge.eq("left_only").sum()),
                           novas_ou_revisadas=int(cmp._merge.eq("right_only").sum())))
    return result, pd.concat(retained, ignore_index=True)


def lake():
    datasets = []
    for file in sorted(LAKE.glob("*/fii_universe.parquet")):
        obs = pd.read_parquet(file)
        for col in ["VARIAÇÃO PREÇO", "TAX. ADMINISTRAÇÃO", "TAX. PERFORMANCE", RETURN]:
            obs[col] = _parse_percent(obs[col])
        obs["Data"] = pd.Timestamp(file.parent.name)
        datasets.append(obs)
    return pd.concat(datasets, ignore_index=True)


def field_tests(obs, panel, closes):
    pairs = obs.merge(panel, on=["Data", "FUNDOS"], suffixes=("_lake", ""), validate="m:1")
    checks = []

    def check(name, ref, proxy, decimals):
        both = ref.notna() & proxy.notna()
        error = (ref - proxy).abs().loc[both]
        checks.append(dict(teste=name, n=len(ref), pares=int(both.sum()),
                           iguais=int(error.le(1e-8).sum()), casas=decimals,
                           iguais_arred=int((ref - proxy.round(decimals)).abs().le(1e-8).sum()),
                           mediana_abs=round(float(error.median()), 8) if len(error) else None))

    # Os dois primeiros diagnósticos usam apenas campos do próprio lake.
    check("DY_12_acum_div_12", obs[YIELD], obs["DY (12M) ACUMULADO"] / 12, 4)
    check("retorno_composto", obs[RETURN],
          (1 + obs["VARIAÇÃO PREÇO"]) * (1 + obs["DIVIDEND YIELD"]) - 1, 4)
    for col, precision in [(EQUITY, 2), ("NUM. COTISTAS", 0), ("VPA", 2), ("P/VP", 2),
                           (PRICE, 2), (VOLUME, 2), (RETURN, 4), (YIELD, 4)]:
        check(col, pairs[col + "_lake"], pairs[col], precision)
    check("DY_preco", pairs[YIELD + "_lake"], pairs.dy_12m_preco, 4)
    check("ret_preco", pairs[RETURN + "_lake"], pairs.ret_preco, 4)
    check("adm_texto", pairs["TAX. ADMINISTRAÇÃO"], pairs.adm_texto, 4)
    # Hipótese sobre a janela da variação de preço. Não realimenta a seleção.
    c = closes.sort_values(["ISIN", "Data_Referencia"]).copy()
    grouped = c.groupby("ISIN")
    idx = c.Data_Referencia.dt.to_period("M").astype(int)
    c["var"] = grouped.fechamento_mes.pct_change(fill_method=None).where(idx.groupby(c.ISIN).diff().eq(1))
    for month in ("2026-01-01", "2026-06-01"):
        july = pairs.loc[pairs.Data.eq("2026-07-04")].merge(
            c.loc[c.Data_Referencia.eq(month), ["ISIN", "var"]], on="ISIN", validate="m:1")
        check("variacao_04_jul_vs_" + month, july["VARIAÇÃO PREÇO"], july["var"], 4)
    return checks


def stale_equity(obs, panel, monthly):
    """Coincidência monetária com competências passadas, sem escolher valores para o sinal."""
    pairs = obs.merge(panel, on=["Data", "FUNDOS"], suffixes=("_lake", ""), validate="m:1")
    pairs = pairs.loc[(pairs[EQUITY + "_lake"] - pairs[EQUITY]).abs().gt(1e-8)].copy()
    pairs["centavos"] = (pairs[EQUITY + "_lake"] * 100).round()
    history = monthly.loc[~monthly.ambiguo & monthly[EQUITY].notna(),
                          ID + ["Data_Referencia", "Data_Entrega", EQUITY]].copy()
    history["centavos"] = (history[EQUITY] * 100).round()
    hits = pairs.merge(history, on=ID + ["centavos"], suffixes=("", "_anterior"))
    hits = hits.loc[hits.Data_Entrega_anterior.lt(hits.Data) &
                    hits.Data_Referencia_anterior.lt(hits.Data_Referencia)]
    hits = hits.sort_values("Data_Referencia_anterior").drop_duplicates(["Data", "FUNDOS"], keep="last")
    lag = (hits.Data_Referencia.dt.to_period("M").astype(int)
           - hits.Data_Referencia_anterior.dt.to_period("M").astype(int))
    return dict(divergentes=len(pairs), coincidencias_anteriores=len(hits),
                defasagem_3_meses_ou_mais=int(lag.ge(3).sum()))


def by_date(obs, panel, dates, label):
    rows = []
    for date in sorted(dates):
        d = pd.Timestamp(date)
        group = panel.loc[panel.Data.eq(d)]
        observed = obs.loc[obs.Data.eq(d)]
        pairs = observed.merge(group, on="FUNDOS", suffixes=("_obs", ""), validate="m:1")
        age = (d - (group.Data_Referencia + pd.offsets.MonthEnd(0))).dt.days
        rows.append(dict(data=date, cenario=label, pareados=len(group),
                         defasados_mais_90d=int(age.gt(90).sum()), dy12=group[YIELD].count(),
                         dy12_preco=group.dy_12m_preco.count(), adm_texto=group.adm_texto.count(),
                         vp_nao_positivo=int(group.VPA.le(0).sum()),
                         lake=len(observed) if len(observed) else None,
                         comuns=len(pairs) if len(observed) else None,
                         pl_igual=int((pairs[EQUITY] - pairs[EQUITY + "_obs"]).abs().le(1e-8).sum())
                         if len(observed) else None))
    return rows


def save(rows, filename):
    frame = pd.DataFrame(rows).convert_dtypes()
    frame.to_csv(RESULT / f"fiis_{filename}.csv", index=False, lineterminator="\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Busca apenas os ZIPs locais ausentes.")
    parser.add_argument("--vintage", type=Path, help="Pasta dos ZIPs do manifesto original 2021–26")
    args = parser.parse_args()
    RESULT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    inputs, inventories, fields = [], [], []
    tables = {"mensal": [], "anual": [], "fiagro": []}
    for period, name, url in archives(2016, 2026):
        path = CACHE / name
        if args.download and not path.exists():
            download_archive(url, path)
        digest = sha256(path.read_bytes()).hexdigest()
        inputs.append(dict(arquivo=name, url=url, sha256=digest, bytes=path.stat().st_size))
        if period != "cad":
            report_df = report(path, period)
            info, columns = coverage(report_df, period, name)
            inventories.append(info)
            fields.extend(columns)
            if period in tables:
                tables[period].append(report_df)
    monthly, annual, agro = [pd.concat(tables[k], ignore_index=True)
                             for k in ("mensal", "anual", "fiagro")]
    prices = pd.read_parquet(B3 / "prices.parquet", columns=["Data", "ISIN", PRICE])
    market = pd.read_parquet(B3 / "painel.parquet")
    closes = month_closes(prices)
    for name, df in (("mensal", monthly), ("fiagro", agro)):
        tables[name] = df.merge(closes, on=["Data_Referencia", "ISIN"], how="left", validate="m:1")
    panel = build_panel(tables["mensal"], annual, market)
    other = with_agro(panel, build_panel(tables["fiagro"], annual, market))
    _atomic_parquet(panel, CACHE / "painel.parquet")
    _atomic_parquet(other, CACHE / "painel_agro.parquet")
    observed = lake()
    dates = market.Data_Execucao.unique()
    rows = by_date(observed, panel, dates, "FII") + by_date(observed, other, dates, "FII+FIAGRO")
    if args.vintage:
        changes, retained = original_vintage(args.vintage, monthly)
        save(changes, "versoes")
        _atomic_parquet(retained, CACHE / "versoes_retidas.parquet")
        # Cenário suplementar. A disponibilidade de uma extração local antiga
        # nunca interfere nos resultados de quem só dispõe dos ZIPs públicos.
        merge = pd.concat([monthly, retained], ignore_index=True).merge(
            closes, on=["Data_Referencia", "ISIN"], how="left", validate="m:1")
        restored = build_panel(merge, annual, market)
        _atomic_parquet(restored, CACHE / "painel_retidas.parquet")
        save(by_date(observed, restored, dates, "FII+versoes_retidas"), "datas_retidas")
    save(rows, "datas")
    save(inventories, "inventario")
    save(fields, "campos")
    save(inputs, "arquivos")
    save(field_tests(observed, panel, closes), "comparacoes")
    summary = dict(cadastro=registry(monthly, panel), marcos=first_windows(tables["mensal"], prices),
                   diagnostico_pl=stale_equity(observed, panel, monthly))
    _atomic_json(summary, RESULT / "fiis_resumo.json")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

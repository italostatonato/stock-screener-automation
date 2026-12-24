"""Auditoria isolada dos arquivos de companhias abertas da CVM.

Executar a partir da raiz do projeto. Nunca escreve no lake ou no dashboard.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen
from zipfile import ZipFile

import pandas as pd

CACHE = Path(".radar-cache/acoes")
BASE = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC"
SAMPLES = {
    "fca": list(range(2010, 2027)),
    "ipe": list(range(2003, 2027)),
    "dfp": list(range(2010, 2027)),
    "itr": list(range(2011, 2027)),
    "fre": list(range(2010, 2027)),
}


def archive(kind: str, year: int, refresh: bool = False, offline: bool = False):
    """ZIPs imutáveis por hash, índice local substituído apenas após validação."""
    if kind not in SAMPLES or not 2003 <= year <= 2099:
        raise ValueError((kind, year))
    name = f"{kind}_cia_aberta_{year}"
    url = f"{BASE}/{kind.upper()}/DADOS/{name}.zip"
    CACHE.mkdir(parents=True, exist_ok=True)
    index = CACHE / f"{name}.json"
    if not refresh and index.exists():
        meta = json.loads(index.read_text())
        path = CACHE / f"{meta['sha256']}.zip"
        if meta["url"] != url or hashlib.sha256(path.read_bytes()).hexdigest() != meta["sha256"]:
            raise ValueError(f"Cache inconsistente em {index}")
        return path, meta
    if offline:
        raise FileNotFoundError(index)
    time.sleep(1)
    with urlopen(url, timeout=90) as response:
        data = response.read(64 * 1024**2 + 1)
        if len(data) > 64 * 1024**2 or response.geturl() != url:
            raise ValueError(f"Tamanho ou redirecionamento inesperado em {url}")
        meta = {"url": url, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                "modified": response.headers.get("Last-Modified"),
                "retrieved": datetime.now(timezone.utc).isoformat()}
    path = CACHE / f"{meta['sha256']}.zip"
    with NamedTemporaryFile(dir=CACHE, delete=False) as tmp:
        tmp.write(data)
    tmp_path = Path(tmp.name)
    try:
        with ZipFile(tmp_path) as z:
            if (sum(i.file_size for i in z.infolist()) > 1024**3
                    or f"{name}.csv" not in z.namelist() or z.testzip() is not None):
                raise ValueError(f"ZIP inválido em {url}")
        tmp_path.replace(path)
        tmp_path.write_text(json.dumps(meta))
        tmp_path.replace(index)
    finally:
        tmp_path.unlink(missing_ok=True)
    return path, meta


RESULTS = Path("research/radar/resultados")
KEY = ["CNPJ_CIA", "DT_REFER", "VERSAO"]
CNPJ = "CNPJ_CIA"
TABLES = {
    "BPA": {
        "1": ("Ativo", "Ativo Total"),
        "1.01.01": ("Caixa", "Caixa e Equivalentes de Caixa"),
        "1.01.02": ("Aplicacoes", "Aplicações Financeiras"),
    },
    "BPP": {
        "2.01.02": ("Fornecedores", "Fornecedores"),
        "2.01.04": ("Curto", "Empréstimos e Financiamentos"),
        "2.02.01": ("Longo", "Empréstimos e Financiamentos"),
        "2.03": ("Patrimonio", "Patrimônio Líquido Consolidado"),
        "2.03.09": ("Minoritarios", "Participação dos Acionistas Não Controladores"),
    },
    "DRE": {
        "3.01": ("Receita", "Receita de Venda de Bens e/ou Serviços"),
        "3.03": ("Bruto", "Resultado Bruto"),
        "3.04.01": ("Vendas", "Despesas com Vendas"),
        "3.04.02": ("Adm", "Despesas Gerais e Administrativas"),
        "3.05": ("ResultadoOperacional", "Resultado Antes do Resultado Financeiro e dos Tributos"),
        "3.11": ("Resultado", "Lucro/Prejuízo Consolidado do Período"),
        "3.11.01": ("Controladora", "Atribuído a Sócios da Empresa Controladora"),
    },
    "DVA": {
        "7.04.01": ("Depreciacao", "Depreciação, Amortização e Exaustão"),
    },
}
FLOW = [name for table in ("DRE", "DVA") for name, _ in TABLES[table].values()]
FCA_JOIN = [*KEY, "ID_DOC"]


def read_table(z, kind, year, table="", **kwargs):
    file = f"{kind}_cia_aberta_{table + '_' if table else ''}{year}.csv"
    with z.open(file) as fd:
        return pd.read_csv(fd, sep=";", encoding="latin1", dtype=str, **kwargs)


def latest(index, day):
    """Último protocolo então conhecido. Selecionar ANTES de cruzar o conteúdo."""
    valid = index.DT_RECEB.lt(day) & index.DT_REFER.le(day) & index[CNPJ].notna()
    return (index[valid].sort_values(["DT_REFER", "DT_RECEB", "VERSAO", "ID_DOC"])
            .drop_duplicates(CNPJ, keep="last"))


def fca_assets(z, year):
    data = read_table(z, "fca", year, "valor_mobiliario").rename(columns={
        "CNPJ_Companhia": CNPJ, "Data_Referencia": "DT_REFER", "Versao": "VERSAO",
        "ID_Documento": "ID_DOC",
    })
    classes = ["Ações Ordinárias", "Ações Preferenciais", "Units"]
    data = data[data.Mercado.eq("Bolsa") & data.Valor_Mobiliario.isin(classes)].copy()
    data["VERSAO"] = pd.to_numeric(data["VERSAO"])
    data["Ação"] = data.Codigo_Negociacao.str.strip().str.upper()
    return data


def fca_asof(index, contents, day):
    valid = latest(index[index.DT_REFER.ge(str(int(day[:4]) - 1))], day)
    f = valid.merge(contents, on=FCA_JOIN, validate="one_to_many")
    keep = f["Ação"].str.fullmatch(r"[A-Z]{4}\d{1,2}", na=False)
    for suffix in ("Listagem", "Negociacao"):
        end = f[f"Data_Fim_{suffix}"]
        keep &= f[f"Data_Inicio_{suffix}"].le(day) & (end.isna() | end.ge(day))
    f = f[keep]
    # Não resolver códigos ambíguos escolhendo arbitrariamente uma empresa.
    f = f[~f.duplicated("Ação", keep=False)]
    return f[[*FCA_JOIN, "DT_RECEB", "Ação", "Valor_Mobiliario"]].rename(
        columns={c: "FCA_" + c for c in ("DT_REFER", "DT_RECEB", "ID_DOC", "VERSAO")}
    )


def accounts(raw, table, scope):
    """A conta 3.05 de um banco não representa o EBIT de uma indústria."""
    spec = TABLES[table].copy()
    if scope == "ind":
        if table == "DRE":
            spec["3.11"] = ("Resultado", "Lucro/Prejuízo do Período")
        if table == "BPP":
            spec["2.03"] = ("Patrimonio", "Patrimônio Líquido")
    d = raw[raw.CD_CONTA.isin(spec) & raw.MOEDA.eq("REAL")].copy()
    d = d[d.DS_CONTA.eq(d.CD_CONTA.map({k: v for k, (_, v) in spec.items()}))]
    d["VERSAO"] = pd.to_numeric(d.VERSAO)
    d["campo"] = d.CD_CONTA.map({k: v for k, (v, _) in spec.items()})
    d["reais"] = pd.to_numeric(d.VL_CONTA) * d.ESCALA_MOEDA.map({"MIL": 1000, "UNIDADE": 1})
    period = d.ORDEM_EXERC.eq("ÚLTIMO") & d.DT_FIM_EXERC.eq(d.DT_REFER)
    names = [n for n, _ in spec.values()]
    if table in ("DRE", "DVA"):
        # Somente exercícios iniciados em janeiro. Nunca somar trimestres
        # acumulados, ou subtrair o 3º trimestre isolado do DFP anual.
        prior = (pd.to_datetime(d.DT_REFER) - pd.DateOffset(years=1)).dt.strftime("%Y-%m-%d")
        comparative = d.ORDEM_EXERC.eq("PENÚLTIMO") & d.DT_FIM_EXERC.eq(prior)
        d.loc[comparative, "campo"] += "_prev"
        period |= comparative
        period &= d.DT_INI_EXERC.eq(d.DT_FIM_EXERC.str[:4] + "-01-01")
        names += [n + "_prev" for n in names]
    d = d[period].drop_duplicates([*KEY, "campo"], keep=False)
    return d.pivot(index=KEY, columns="campo", values="reais").reindex(columns=names)


def financials(z, kind, year, index):
    scopes = []
    for scope in ("con", "ind"):
        parts = []
        for table in TABLES:
            raw = read_table(z, kind, year, f"{table}_{scope}")
            parts.append(accounts(raw, table, scope))
        values = pd.concat(parts, axis=1)
        values["Escopo"] = scope
        if scope == "ind":
            values["Controladora"] = values.Resultado
            values["Controladora_prev"] = values.Resultado_prev
            values["PL"] = values.Patrimonio
        else:
            values["PL"] = values.Patrimonio - values.Minoritarios
        scopes.append(values)
    amounts = pd.concat(scopes)
    amounts = amounts[~amounts.index.duplicated(keep="first")].copy()
    capital = f"{kind}_cia_aberta_composicao_capital_{year}.csv" in z.namelist()
    if capital:
        cap = read_table(z, kind, year, "composicao_capital")
        cap["VERSAO"] = pd.to_numeric(cap.VERSAO)
        shares = pd.to_numeric(cap.QT_ACAO_TOTAL_CAP_INTEGR)
        cap["Acoes"] = shares.where(shares.gt(0))
        amounts = amounts.join(cap.drop_duplicates(KEY, keep=False).set_index(KEY).Acoes)
    else:
        amounts["Acoes"] = float("nan")
    # Nos CSVs de contas não há ID_DOC para distinguir dois documentos com
    # a mesma chave. Rejeitar ambas as cópias em vez de escolher pelo valor.
    amounts = amounts[~amounts.index.isin(index[index.duplicated(KEY, keep=False)].set_index(KEY).index)]
    return index.merge(amounts.reset_index(), on=KEY, how="left", validate="many_to_one"), capital


def ratio(n, d):
    return n / d.where(d.ne(0))


def _calendar_ttm(annual, interim, day, year):
    d = latest(annual[annual.DT_REFER.eq(f"{year-1}-12-31")], day)
    q = latest(interim[interim.DT_REFER.isin(
        [f"{year}-{period}" for period in ("03-31", "06-30", "09-30")])], day)
    df = d[[CNPJ, "DT_REFER", "DT_RECEB", "ID_DOC", "VERSAO", "Escopo", *FLOW]]
    df = df.rename(columns={c: "DFP_" + c for c in df if c != CNPJ})
    frame = pd.concat([d[~d[CNPJ].isin(q[CNPJ])], q], ignore_index=True).merge(
        df, on=CNPJ, how="left", validate="one_to_one")
    itr = frame.CATEG_DOC.eq("ITR")
    consistent = frame.Escopo.eq(frame.DFP_Escopo)
    for field in FLOW:
        ttm_value = frame["DFP_" + field] + frame[field] - frame[field + "_prev"]
        frame.loc[itr, field] = ttm_value.where(consistent)
    frame = frame.drop(columns=[name + "_prev" for name in FLOW] + ["DFP_" + name for name in FLOW])
    available = frame.Caixa + frame.Aplicacoes
    frame["DividaLiquida"] = frame.Curto + frame.Longo - available
    frame["EBIT"] = frame.Bruto + frame.Vendas + frame.Adm
    frame["EBITDA"] = frame.EBIT - frame.Depreciacao.where(frame.Depreciacao.le(0))
    frame["Margem Líquida"] = ratio(frame.Resultado, frame.Receita).round(4)
    frame["RPL"] = ratio(frame.Controladora, frame.PL).round(4)
    frame["ROInvC"] = ratio(frame.EBIT, frame.Ativo - frame.Fornecedores - available).round(4)
    return frame


def ttm(annual, interim, day):
    """Antes da nova DFP, admitir apenas o 3T anterior com a respectiva DFP."""
    year = int(day[:4])
    current = _calendar_ttm(annual, interim, day, year)
    if day[5:] > "03-31":
        return current
    previous = _calendar_ttm(annual, interim, day, year - 1)
    use = previous.DT_REFER.eq(f"{year-1}-09-30") & ~previous[CNPJ].isin(current[CNPJ])
    return pd.concat([current, previous[use]], ignore_index=True)


def com_preco(df):
    """Acrescenta hipóteses de múltiplos à mesma amostra com preço informado."""
    out = df.copy()
    value = out["Preço"] * out.Acoes
    # Valor por unit requer ainda a composição histórica da cesta.
    value = value.where(out["Valor_Mobiliario"].isin(["Ações Ordinárias", "Ações Preferenciais"]))
    out["Preço/VPA"] = ratio(value, out.PL).round(2)
    out["Market Cap Empresa"] = out["Preço/VPA"] * out.PL
    out["EV/EBITDA"] = ratio(value + out.DividaLiquida, out.EBITDA).round(2)
    out["Preço/Lucro"] = ratio(value, out.Controladora).round(2)
    out["EV/EBIT"] = ratio(value + out.DividaLiquida, out.EBIT).round(2)
    out["Passivo/Patrimônio Líquido"] = ratio(out.DividaLiquida, out.PL).round(2)
    out["Alavancagem Financeira"] = 1 + out["Passivo/Patrimônio Líquido"]
    out["ROA"] = ratio(ratio(value, out.Ativo).round(2), out["Preço/Lucro"])
    return out


def coverage(frame, dates):
    """Audita cadastro, cálculos e o erro contábil fixando apenas a cotação."""
    keys = ["Data_Execucao", "Ação"]
    if frame.duplicated(keys).any():
        raise ValueError("Associação de ticker ambígua")
    for col in ("FCA_DT_RECEB", "DT_RECEB", "DFP_DT_RECEB"):
        if not (frame[col].isna() | pd.to_datetime(frame[col]).lt(pd.to_datetime(frame.Data_Execucao))).all():
            raise ValueError(f"Recebimento indevido em {col}")
    cols = ["Ação", CNPJ, "ID_DOC", "Escopo", "PL", "Acoes", "Margem Líquida",
            "ROInvC", "RPL", "DividaLiquida", "EBITDA"]
    counts = frame.groupby("Data_Execucao")[cols].count().reindex(sorted(dates), fill_value=0)
    counts[CNPJ] = frame.groupby("Data_Execucao")[CNPJ].nunique().reindex(counts.index, fill_value=0)
    counts.to_csv(RESULTS / "acoes_cadastro.csv")
    rows = []
    for path in sorted(Path("data/lake/snapshots").glob("*/acoes_universe.parquet")):
        observed = pd.read_parquet(path)
        if "Fonte Dados" not in observed or observed.empty:
            continue
        if not observed["Fonte Dados"].str.contains("Fundamentus", na=False).all():
            continue
        observed = observed.drop_duplicates("Ação", keep=False).set_index("Ação")
        day = path.parent.name
        f = frame[frame.Data_Execucao.eq(day)].set_index("Ação")
        f["Preço"] = observed["Preço"]
        values = com_preco(f).reindex(observed.index)
        # Controle independente com a conta 3.05 em vez da hipótese do agregador.
        values["ROInvC_conta_305"] = ratio(
            values.ResultadoOperacional,
            values.Ativo - values.Fornecedores - values.Caixa - values.Aplicacoes,
        ).round(4)
        for col in ("Preço/VPA", "Market Cap Empresa", "EV/EBITDA", "Margem Líquida",
                    "ROInvC", "RPL", "ROInvC_conta_305", "Passivo/Patrimônio Líquido",
                    "Preço/Lucro", "EV/EBIT", "ROA"):
            original = observed[col.split("_")[0]]
            error = (original - values[col]).abs().dropna()
            rows.append(dict(data=day, campo=col, universo=len(observed), comuns=values[CNPJ].count(),
                             pares=len(error), iguais=error.le(1e-8).sum(),
                             nulos_candidato_pct=round(100 * values[col].isna().mean(), 3),
                             divergentes=error.gt(1e-8).sum(), erro_absoluto_medio=error.mean()))
    if rows:
        pd.DataFrame(rows).to_csv(RESULTS / "acoes_preco_fixo.csv", index=False)


def pilot(inputs):
    records = []
    tables = {"fca": [], "assets": [], "dfp": [], "itr": []}
    for (kind, year), (path, meta) in inputs.items():
        with ZipFile(path) as z:
            d = read_table(z, kind, year)
            row = {"fonte": kind, "ano": year, **meta, "linhas": len(d)}
            if kind == "ipe":
                row.update(cnpj=d.CNPJ_Companhia.nunique(), com_link=d.Link_Download.notna().sum(),
                           com_assunto=d.Assunto.notna().sum(), com_versao=d.Versao.notna().sum())
                row["assunto_possivel_evento"] = d.Assunto.str.contains(
                    "dividendo|jcp|juros sobre|bonifica|desdobramento|grupamento",
                    case=False, na=False).sum()
            else:
                d["VERSAO"] = pd.to_numeric(d.VERSAO)
                row.update(cnpj=d[CNPJ].nunique(), publicacoes_sem_dt=d.DT_RECEB.isna().sum(),
                           pares=d.drop_duplicates(KEY[:2]).shape[0])
                if kind == "fca":
                    a = fca_assets(z, year)
                    ticker = a["Ação"].str.fullmatch(r"[A-Z]{4}\d{1,2}", na=False)
                    row.update(bolsa=len(a), codigo=a["Ação"].notna().sum(), radar=ticker.sum(),
                               docs_bolsa=a.ID_DOC.nunique())
                    tables["fca"].append(d)
                    tables["assets"].append(a)
                elif kind in ("dfp", "itr"):
                    values, capital = financials(z, kind, year, d)
                    tables[kind].append(values)
                    row.update(capital=capital, docs_escopo=values.Escopo.notna().sum(),
                               docs_PL=values.PL.notna().sum(), docs_capital=values.Acoes.notna().sum(),
                               docs_receita=values.Receita.notna().sum(),
                               docs_depreciacao=values.Depreciacao.notna().sum())
                else:
                    for suffix, label in [("capital_social_desdobramento", "eventos"),
                                          ("distribuicao_dividendos_classe_acao", "proventos")]:
                        if f"fre_cia_aberta_{suffix}_{year}.csv" in z.namelist():
                            events = read_table(z, kind, year, suffix)
                            row[label] = len(events)
                            row[label + "_docs"] = events.ID_Documento.nunique()
                            if label == "proventos":
                                m = events.merge(d[["DT_RECEB", "ID_DOC"]], left_on="ID_Documento",
                                                 right_on="ID_DOC", validate="many_to_one")
                                date = pd.to_datetime(m.Data_Pagamento_Dividendo, errors="coerce")
                                lag = (pd.to_datetime(m.DT_RECEB) - date).dt.days
                                row["pagamentos_datados"] = lag.notna().sum()
                                row["pagamentos_anteriores_365d"] = lag.gt(365).sum()
                                row["defasagem_mediana_dias"] = lag.median()
            records.append(row)
            print(kind, year, "ok", flush=True)
    RESULTS.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(records).to_csv(RESULTS / "acoes_arquivos.csv", index=False)
    tables = {k: pd.concat(v, ignore_index=True) for k, v in tables.items()}
    frames = []
    dates = {"2018-01-22", "2018-01-23", "2018-01-24", "2018-01-31", "2020-03-23",
             "2020-03-31", "2020-05-29", "2020-11-30",
             "2025-01-31", *[f"{y}-12-20" for y in range(2018, 2027)]}
    dates.update(p.parent.name for p in Path("data/lake/snapshots").glob("*/acoes_universe.parquet"))
    dates.update(p.stem for p in Path("docs/data").glob("????-??-??.json"))
    for day in sorted(dates):
        assets = fca_asof(tables["fca"], tables["assets"], day)
        values = ttm(tables["dfp"], tables["itr"], day)
        candidates = assets.merge(values, on=CNPJ, how="left", validate="many_to_one")
        candidates["Data_Execucao"] = day
        frames.append(candidates)
    frame = pd.concat(frames, ignore_index=True)
    coverage(frame, dates)
    path = CACHE / "candidatos.parquet"
    frame.to_parquet(path.with_suffix(".tmp"), index=False)
    path.with_suffix(".tmp").replace(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--download-only", action="store_true")
    args = parser.parse_args()
    inputs = {}
    for kind, years in SAMPLES.items():
        for year in years:
            inputs[kind, year] = archive(kind, year, args.refresh, args.offline)
    if not args.download_only:
        pilot(inputs)

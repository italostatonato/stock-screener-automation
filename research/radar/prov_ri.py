"""Diagnóstico local de proventos dos emissores. Não alimenta o Radar."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import urlopen
from zipfile import ZipFile

import pandas as pd
from openpyxl import load_workbook

from research.radar.acoes import archive, read_table

RESULTS = Path("research/radar/resultados")
CACHE = Path(".radar-cache/prov-ri")
XLSX = ("https://filemanager-cdn.mziq.com/published/25fdf098-34f5-4608-b7fa-17d60b2de47d/"
        "811cfa32-d740-4e32-80c5-7bb1d1ab0cc7")
PETRO = "33.000.167/0001-01"
G20 = Path(".radar-cache/proventos/g20.zip")
PDFS = ("1034359", "1338441", "1593020")
TICKERS = {"BRPETRACNOR9": "PETR3", "BRPETRACNPR6": "PETR4", "BRVALEACNOR0": "VALE3"}


def g20(ticker):
    with ZipFile(G20) as z:
        path, = [p for p in z.namelist() if p.endswith(f"/dados/proventos/br/{ticker}.json")]
        return json.loads(z.read(path), parse_float=Decimal)["proventos"]


def cents11(value):
    return Decimal(str(value)).quantize(Decimal("0.00000000001"))


def compare(events, ticker, extra=False):
    """Respeita multiplicidade de parcelas com mesma data, tipo e valor."""
    keys = ("base", "pagamento", "tipo", "bruto") if extra else ("base", "pagamento", "bruto")
    def make_key(row):
        return tuple(cents11(row[k]) if k == "bruto" else row[k] for k in keys)

    actual = Counter(make_key(row) for row in events)
    expected = Counter(make_key(dict(base=r["dataCom"], pagamento=r.get("dataPag"),
                                     tipo=r["tipo"], bruto=r["valor"])) for r in g20(ticker))
    return sum((actual & expected).values())


def parse_report(text):
    """Duas variantes de layout da amostra. Só para a vista e datas explícitas."""
    body = " ".join(text.split())
    stamp = r"(\d{1,2}/\d{1,2}/\d{4}(?: \d{1,2}:\d{2}:\d{2} [AP]M)?)"
    header = re.search(r"Ultimo dia de negociação com Direitos " + stamp + " " + stamp, body)
    protocol = re.search(r"Protocolo Provento Versão Data Envio (\d+) (\d+) " + stamp, body)
    if not header or not protocol:
        raise ValueError("Cabeçalho ausente ou desconhecido")

    def date(value):
        if " " in value:
            return datetime.strptime(value, "%m/%d/%Y %I:%M:%S %p").date().isoformat()
        return datetime.strptime(value, "%d/%m/%Y").date().isoformat()

    approval, base = map(date, header.groups())
    sent = date(protocol[3])
    rows = []
    pieces = re.split(r"\b(BR[A-Z0-9]{7})\s*([A-Z0-9]{3})\b", body)
    for i in range(1, len(pieces), 3):
        isin = pieces[i] + pieces[i+1]
        info = re.match(r" (\d+[.,]\d{10})\s*(\d) [^/]*? (?:A Vista|V) (\d{2}/\d{2}/\d{4})\b", pieces[i+2])
        if isin not in TICKERS or not info:
            raise ValueError("Layout ou ISIN inesperado")
        raw = info[1].replace(",", ".") + info[2]
        rows.append(dict(isin=isin, ticker=TICKERS[isin], aprovado=approval, base=base,
                         pagamento=date(info[3]), bruto=Decimal(raw), envio=sent,
                         versao=int(protocol[2]), protocolo=protocol[1]))
    if not rows:
        raise ValueError("Relatório sem eventos reconhecidos")
    return rows


def pdf_reports(reports):
    from pypdf import PdfReader

    output = []
    for key in PDFS:
        path = CACHE / f"{key}.pdf"
        ix = reports[reports.Link_Download.str.contains(f"numProtocolo={key}&", regex=False)]
        if len(ix) != 1:
            raise ValueError("Link não identificado")
        rec = ix.iloc[0]
        text = "\n".join(page.extract_text() for page in PdfReader(path).pages)
        rows = parse_report(text)
        if any(str(e["versao"]) != rec.Versao for e in rows):
            raise ValueError("Versão divergente")
        for ticker in sorted(set(e["ticker"] for e in rows)):
            events = [e for e in rows if e["ticker"] == ticker]
            output.append(dict(url=rec.Link_Download, sha256=sha256(path.read_bytes()).hexdigest(),
                               ticker=ticker, referencia=rec.Data_Referencia, entrega=rec.Data_Entrega,
                               enviado=events[0]["envio"], versao=rec.Versao, linhas=len(events),
                               iguais_g20=compare(events, ticker)))
    pd.DataFrame(output).to_csv(RESULTS / "prov_ri_enet.csv", index=False)


def ipe():
    rows, frames = [], []
    for year in range(2019, 2027):
        path, meta = archive("ipe", year, offline=True)
        with ZipFile(path) as z:
            docs = read_table(z, "ipe", year)
        docs = docs[docs.Data_Entrega.ge("2019-05-01")]
        reports = docs[docs.Categoria.eq("Relatório Proventos")]
        frames.append(reports)
        # Há um ano 2925 no índice. Preservar o texto bruto para diagnóstico.
        reference = pd.to_datetime(reports.Data_Referencia, errors="coerce")
        lag = pd.to_datetime(reports.Data_Entrega) - reference
        rows.append(dict(ano=year, sha256=meta["sha256"], total=len(docs), relatorios=len(reports),
                         primeiro=reports.Data_Entrega.min(), ultimo=reports.Data_Entrega.max(),
                         cnpjs=reports.CNPJ_Companhia.nunique(), assuntos=reports.Assunto.count(),
                         versao_maior_1=pd.to_numeric(reports.Versao).gt(1).sum(),
                         referencia_invalida=reference.isna().sum(),
                         referencia_futura=lag.dt.days.lt(0).sum(),
                         apos_referencia=lag.dt.days.gt(0).sum(), max_dias=lag.dt.days.max()))
    reports = pd.concat(frames, ignore_index=True)
    reports.to_csv(CACHE / "indice.csv", index=False)
    pd.DataFrame(rows).to_csv(RESULTS / "prov_ri_ipe.csv", index=False)
    return reports


def parse_petro(data):
    """Lê em memória, sem guardar nem publicar planilha ou eventos."""
    book = load_workbook(BytesIO(data), read_only=True, data_only=True)
    tickers, events = {}, []
    try:
        for row in book.worksheets[0].values:
            for pos, cell in enumerate(row):
                for key in ("PETR3", "PETR4"):
                    if key in str(cell):
                        tickers[pos + 4] = key
            for i, code in tickers.items():
                if i+5 >= len(row) or not isinstance(row[i], datetime) or not isinstance(row[i+3], (float, int)):
                    continue
                events.append(dict(ticker=code, pagamento=row[i], anuncio=row[i+1], base=row[i+2],
                                   bruto=row[i+3], liquido=row[i+4], tipo=row[i+5]))
    finally:
        book.close()
    f = pd.DataFrame(events)
    if set(f.ticker) != {"PETR3", "PETR4"} or f.duplicated().any():
        raise ValueError("Verifique classes, duplicatas e distribuição em parcelas")
    for date in ["pagamento", "anuncio", "base"]:
        f[date] = pd.to_datetime(f[date], errors="coerce")
    return f


def trailing(events, date, price, by, field):
    """Hipótese retrospectiva, sem inferir que o valor final já era conhecido."""
    d = pd.Timestamp(date)
    keep = events.anuncio.lt(d) & events[by].ge(d - pd.DateOffset(years=1)) & events[by].lt(d)
    values = events.loc[keep, field]
    if not len(values) or values.isna().any() or not price > 0:
        return None
    return round(float(values.sum()) / price, 4)


def petro(reports):
    with urlopen(XLSX, timeout=30) as response:
        data = response.read(10_000_001)
    if len(data) > 10_000_000:
        raise ValueError("Arquivo muito grande")
    frame = parse_petro(data)
    print("SHA-256", sha256(data).hexdigest(), "bytes", len(data))
    matches = []
    audit = []
    for ticker, events in frame.groupby("ticker"):
        print(ticker, events.groupby(events.base.dt.year, dropna=False).size().to_dict(),
              "nulos", events.isna().sum().to_dict(), "tipos", events.tipo.value_counts().to_dict())
        print("limites", events.base.min(), events.base.max())
        sample = events[events.base.ge("2019-05-01")].copy()
        for col in ("base", "pagamento"):
            sample[col] = sample[col].dt.strftime("%Y-%m-%d")
        sample["tipo"] = sample.tipo.str.upper().str[:3]
        records = sample.to_dict(orient="records")
        amount_hits = compare(records, ticker)
        type_hits = compare(records, ticker, True)
        print("G20", ticker, len(records), amount_hits, type_hits)
        notices = events.loc[events.anuncio.ge("2022-10-07"), "anuncio"].dt.strftime("%Y-%m-%d")
        cvm = reports.loc[reports.CNPJ_Companhia.eq(PETRO), "Data_Referencia"]
        audit.append(dict(ticker=ticker, sha256=sha256(data).hexdigest(), url=XLSX,
                          linhas=len(events), desde_maio_2019=len(records), mesmas_datas_valor=amount_hits,
                          mesmas_datas_valor_tipo=type_hits, anuncios=notices.nunique(),
                          mesma_referencia_ipe=notices[notices.isin(cvm)].nunique()))
        print("anúncios distintos desde primeiro relatório", notices.nunique(),
              "com data de referência igual no IPE", notices[notices.isin(cvm)].nunique())
        for p in sorted(Path("data/lake/snapshots").glob("*/acoes_universe.parquet")):
            observed = pd.read_parquet(p)
            if "Fonte Dados" not in observed:
                continue
            subset = observed[(observed["Ação"] == ticker)
                              & observed["Fonte Dados"].str.contains("Fundamentus", na=False)]
            if len(subset) != 1:
                continue
            row = subset.iloc[0]
            for by in ("anuncio", "base", "pagamento"):
                for field in ("bruto", "liquido"):
                    value = trailing(events, p.parent.name, row["Preço"], by, field)
                    if value is None:
                        continue
                    error = abs(value - row["Dividend Yield"])
                    matches.append(dict(ticker=ticker, data=p.parent.name, janela=by,
                                        valor=field, igual=int(error < 1e-8), erro=error))
    tbl = pd.DataFrame(matches)
    pd.DataFrame(audit).to_csv(RESULTS / "prov_ri_cotejo.csv", index=False)
    tbl.to_parquet(CACHE / "erros.parquet", index=False)
    grouped = tbl.groupby(["ticker", "janela", "valor"])
    agg = grouped.agg(pares=("erro", "size"), iguais=("igual", "sum"), erro_medio=("erro", "mean"))
    print(agg)
    agg.to_csv(RESULTS / "prov_ri_petro.csv", float_format="%.9g")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--petro", action="store_true", help="Consulta pontual da planilha em memória")
    parser.add_argument("--pdf", action="store_true", help="Valida PDFs disponíveis localmente")
    args = parser.parse_args()
    CACHE.mkdir(exist_ok=True, parents=True)
    RESULTS.mkdir(exist_ok=True, parents=True)
    reports = ipe()
    if args.pdf:
        pdf_reports(reports)
    if args.petro:
        petro(reports)

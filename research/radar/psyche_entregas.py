"""Aceite PIT de FIIs. Lê XMLs individuais locais, sem robô de consulta ao Fundos.NET."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from time import sleep
from zipfile import ZipFile

from lxml import etree
import pandas as pd
import requests

from research.radar.fiis import report

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / ".radar-cache/psyche15/pit"
CVM = "https://dados.cvm.gov.br/dados/"
FNET = "https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id="
MENSAL, TRIM = "INFORM MENSAL", "INFO TRIM FII"
SAMPLES = [
    ("BRHGLGCTF004", ("202715", "207111")),
    ("BRBRCRCTF000", ("657590", "706511")),
    ("BRBRCRCTF000", ("860804", "863265")),
    ("BRBRCRCTF000", ("1294433", "1304875")),
    ("BRTORDCTF015", ("603365", "761615", "761618")),
    ("BRDVFFCTF006", ("758187", "759554")),
]
KEY = ["Sistema_Origem", "Tipo_Fundo_Classe", "CNPJ_Fundo_Classe", "ID_Subclasse",
       "Tipo_Documento", "Data_Inicio_Competencia", "Data_Fim_Competencia"]
NAME = re.compile(r"(\d{14})-IFP(\d{8})V(\d+)-(\d+)\.xml")
COLUMNS = set(KEY + ["Data_Hora_Entrega", "ID_Documento", "Tipo_Apresentacao", "Ativo"])


def sources():
    for year in range(2021, 2027):
        months = [""] if year < 2025 else [f"{m:02d}" for m in range(1, 13)]
        for m in months:
            yield CVM + "FI/DOC/ENTREGA/DADOS/" + ("" if m else "HIST/") + (
                f"fi_entrega_documento_{year}{m}.zip")
    for tipo, year in [("trimestral", 2021), ("trimestral", 2023), ("trimestral", 2024),
                       ("mensal", 2024), ("mensal", 2025), ("mensal", 2026)]:
        yield CVM + f"FII/DOC/INF_{tipo.upper()}/DADOS/inf_{tipo}_fii_{year}.zip"


def digest(path):
    value = sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            value.update(block)
    return value.hexdigest()


def save_info(path, url, **attributes):
    info = dict(url=url, coleta=datetime.now(timezone.utc).isoformat(),
                sha256=digest(path), **attributes)
    path.with_suffix(".meta").write_text(json.dumps(info), encoding="utf8")


def check(path, url):
    info = json.loads(path.with_suffix(".meta").read_bytes())
    if info["url"] != url or info["sha256"] != digest(path):
        raise ValueError(f"Origem ou hash divergente em {path.name}")
    return {**info, "bytes": path.stat().st_size}


def fetch_cvm(cache):
    for url in sources():
        path = cache / url.rsplit("/", 1)[-1]
        if path.exists():
            continue
        tmp = path.with_suffix(".part")
        with requests.get(url, timeout=(10, 90), stream=True) as response:
            response.raise_for_status()
            with tmp.open("wb") as out:
                for chunk in response.iter_content(1 << 19):
                    out.write(chunk)
            with ZipFile(tmp) as z:
                if not z.namelist():
                    raise ValueError(url)
            tmp.replace(path)
            save_info(path, url, modificado=response.headers.get("Last-Modified"))
        sleep(.75)


def import_xml(source, cache):
    """Importa anexo individual mantendo o nome original e recusando sobrescrita."""
    match = NAME.fullmatch(source.name)
    if not match or source.stat().st_size > 5_000_000:
        raise ValueError(f"Nome ou tamanho inesperado do anexo {source.name}")
    doc = str(int(match[4]))
    if doc not in {i for _, ids in SAMPLES for i in ids}:
        raise ValueError("Documento fora da amostra")
    path = cache / f"{doc}.xml"
    if path.exists():
        if check(path, FNET + doc)["sha256"] != digest(source):
            raise ValueError("Conflito com XML já arquivado")
        return
    path.write_bytes(source.read_bytes())
    save_info(path, FNET + doc, nome=source.name, metodo="importacao_local")


def tables(path):
    """Ignora a família de informes diários. Lê só FII nas tabelas periódicas."""
    with ZipFile(path) as z:
        for member in z.infolist():
            match = re.fullmatch(r"fi_entrega_documento_(\d{6})\.csv", member.filename)
            if not match:
                continue
            if member.file_size > 100_000_000 or not member.filename.startswith(path.stem):
                raise ValueError(member.filename)
            header, *lines = z.read(member).splitlines(keepends=True)
            selected = b"".join(line for line in lines if line.startswith(
                (b"CLASSES - FII;", b"F.I.I.;", b"FII;")))
            df = pd.read_csv(io.BytesIO(header + selected), sep=";", encoding="latin1",
                             dtype=str, keep_default_na=False)
            if set(df.columns) != COLUMNS or not df.CNPJ_Fundo_Classe.str.fullmatch(r"\d{1,14}").all():
                raise ValueError(f"Layout ou CNPJ inválido em {member.filename}")
            df["CNPJ_Fundo_Classe"] = df.CNPJ_Fundo_Classe.str.zfill(14)
            df["arquivo"] = member.filename
            yield match[1], df


def inventory(cache):
    frames = {}
    files = {}
    for url in sources():
        path = cache / url.rsplit("/", 1)[-1]
        files[path.name] = check(path, url)
        if path.name.startswith("fi_entrega_"):
            for month, frame in tables(path):
                if month in frames:
                    raise ValueError(f"Partição repetida {month}")
                frames[month] = frame
    if sorted(frames) != [m.strftime("%Y%m") for m in pd.period_range("2021-01", "2026-12", freq="M")]:
        raise ValueError("Inventário mensal incompleto")
    all_rows = pd.concat(frames.values(), ignore_index=True)
    all_rows.to_parquet(cache / "entregas.parquet", index=False)
    rows = all_rows.loc[all_rows.Sistema_Origem.eq("FNET") &
                        all_rows.Tipo_Documento.isin([MENSAL, TRIM])].copy()
    rows["mes"] = rows.arquivo.str[-10:-4]
    if (rows.ID_Documento.duplicated().any() or not rows.ID_Documento.str.fullmatch(r"\d+").all()
            or not rows.Ativo.isin(["S", "N"]).all()
            or not rows.Tipo_Apresentacao.isin(["Apresentação", "Reapresentação"]).all()
            or not rows.Data_Fim_Competencia.str[:7].str.replace("-", "").eq(rows.mes).all()):
        raise ValueError("ID, partição ou status de entrega inconsistentes")
    pd.to_datetime(rows.Data_Hora_Entrega, format="%Y-%m-%d %H:%M:%S.%f", errors="raise")
    rows = rows.sort_values("Data_Hora_Entrega")
    counts = {}
    by_month = {}
    for label, tipo in [("mensal", MENSAL), ("trimestral", TRIM)]:
        part = rows[rows.Tipo_Documento.eq(tipo)]
        groups = part.groupby(KEY, sort=False)
        counts[label] = dict(
            ids=len(part), chaves=groups.ngroups,
            cnpjs=part.CNPJ_Fundo_Classe.nunique(),
            reapresentacoes=int(part.Tipo_Apresentacao.eq("Reapresentação").sum()),
            inativos=int(part.Ativo.eq("N").sum()),
            chaves_com_multiplos_ids=int(groups.size().gt(1).sum()),
            primeira_ja_reapresentada=int(groups.Tipo_Apresentacao.first().eq("Reapresentação").sum()),
            ultimo_inativo=int(groups.Ativo.last().eq("N").sum()),
            mesmo_horario=int(part.duplicated(KEY + ["Data_Hora_Entrega"], keep=False).sum()),
            ultima_entrega=part.Data_Hora_Entrega.max(),
        )
        by_month[label] = part.groupby("mes").size().reindex(sorted(frames), fill_value=0).to_dict()
    loose = rows.groupby(["CNPJ_Fundo_Classe", "Tipo_Documento", "Data_Fim_Competencia"])
    return rows, dict(fontes=files, totais=counts, por_competencia=by_month,
                      chaves_cnpj_sem_tipo=loose.ngroups,
                      primeira_ja_reapresentada_sem_tipo=int(
                          loose.Tipo_Apresentacao.first().eq("Reapresentação").sum()),
                      chaves_com_fundo_e_classe=int(loose.Tipo_Fundo_Classe.nunique().gt(1).sum()))


def read_xml(blob, filename, row, isin):
    """O número da versão vem do anexo. A ordem das entregas não o substitui."""
    doc = row["ID_Documento"]
    name = NAME.fullmatch(filename)
    if (not name or name[1] != row["CNPJ_Fundo_Classe"] or str(int(name[4])) != doc
            or datetime.strptime(name[2], "%d%m%Y").date().isoformat() != row["Data_Hora_Entrega"][:10]):
        raise ValueError(f"Nome do anexo não confere com entrega {doc}")
    if not blob or len(blob) > 5_000_000:
        raise ValueError(f"Tamanho inválido em {doc}")
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    xml = etree.fromstring(blob, parser)
    if xml.getroottree().docinfo.doctype or xml.tag != "DadosEconomicoFinanceiros":
        raise ValueError("XML inesperado")
    general = xml.find("DadosGerais")
    if (general is None or general.findtext("CNPJFundo") != row["CNPJ_Fundo_Classe"]
            or general.findtext("CodigoISIN") != isin):
        raise ValueError(f"CNPJ ou ISIN não confere em {doc}")
    ref = date.fromisoformat(row["Data_Fim_Competencia"])
    monthly = row["Tipo_Documento"] == MENSAL
    quarter = f"{(ref.month+2)//3}/{ref.year}"
    expected = ref.isoformat() if monthly else quarter
    section = "InformeMensal" if monthly else "InformeTrimestral"
    if (row["Tipo_Documento"] not in (MENSAL, TRIM)
            or general.findtext("Competencia") != expected or len(xml.findall(section)) != 1):
        raise ValueError(f"Tipo ou competência não confere em {doc}")
    body = xml.find(section)
    if monthly:
        rent = body.find("Resumo/RentEfetivaMensal")
        values = {
            "PATRIMÔNIO LÍQUIDO": body.findtext("Resumo/PatrimonioLiquido"),
            "VPA": body.findtext("Resumo/ValorPatrCotas"),
            "NUM. COTISTAS": body.find("Cotistas").get("total"),
            "Cotas_Emitidas": body.findtext("Resumo/NumCotasEmitidas"),
            "despesa_adm": body.findtext("Resumo/DespesasTxAdministracao"),
            "RENTAB. PERÍODO": rent.get("total"),
            "DY_CVM": rent.findtext("DividendYieldMes"),
        }
    else:
        expenses = body.find("DemonstracoesContabilFinanc/OutrasReceitasDespesas")
        values = {
            "Rendimentos_Declarados": body.findtext("DistrResultadoAcumulado/RendimentosDeclarados"),
            "Taxa_Administracao_Contabil": expenses.find("TaxaAdministracao").get("contabil"),
            "Taxa_Desempenho_Contabil": expenses.find("TaxaDesempenho").get("contabil"),
        }
    if any(v is not None and not Decimal(v).is_finite() for v in values.values()):
        raise ValueError(f"Valor não finito em {doc}")
    return dict(versao=int(name[3]), arquivo=filename, sha256=sha256(blob).hexdigest(),
                isin=isin, competencia_xml=expected, encerramento_xml=general.findtext("DataEncerTrimestre"),
                campos=values)


def projection(cache, row, isin):
    doc = row["ID_Documento"]
    path = cache / f"{doc}.xml"
    event = dict(id=doc, entrega=row["Data_Hora_Entrega"], ativo_na_extracao=row["Ativo"],
                 apresentacao=row["Tipo_Apresentacao"], url=FNET + doc, conteudo=None)
    if path.exists():
        info = check(path, FNET + doc)
        filename = info["nome"].removeprefix('attachment; filename="').removesuffix('"')
        event["conteudo"] = read_xml(path.read_bytes(), filename, row, isin)
        event["captura_utc"] = info["coleta"]
        event["metodo"] = info.get("metodo", "download_individual")
        event["http"] = info.get("http")
    return event


def as_of(events, cutoff):
    """Corte exclusivo no relógio do arquivo. Nunca consulta o status ativo atual."""
    when = datetime.fromisoformat(cutoff)
    if when.tzinfo is not None:
        raise ValueError("O relógio da CVM não traz fuso documentado")
    known = sorted((e for e in events if datetime.fromisoformat(e["entrega"]) < when),
                   key=lambda e: e["entrega"])
    if not known:
        return {"estado": "sem_entrega_ate_corte"}
    if len({e["entrega"] for e in known}) < len(known):
        return {"estado": "entrega_ambigua"}
    latest = known[-1]
    evidence = dict(id=latest["id"], entrega=latest["entrega"])
    xml = latest["conteudo"]
    if xml is None:
        return dict(estado="versao_historica_ausente", **evidence)
    # Casos especiais de renumeração ou substituição requerem conferência manual.
    for i, event in enumerate(known):
        expected = "Apresentação" if i == 0 else "Reapresentação"
        if event["apresentacao"] != expected or (
                event["conteudo"] and event["conteudo"]["versao"] != i + 1):
            return dict(estado="cronologia_nao_comprovada", **evidence)
    return dict(estado="conteudo_recuperado", versao=xml["versao"], sha256=xml["sha256"],
                isin=xml["isin"], encerramento_xml=xml["encerramento_xml"],
                campos=xml["campos"].copy(), **evidence)


def consolidated(cache, row, isin, events):
    """Contraprova com o painel consolidado. Não usado em as_of."""
    month = row["Data_Fim_Competencia"][:7]
    kind = "mensal" if row["Tipo_Documento"] == MENSAL else "trimestral"
    name = f"inf_{kind}_fii_{month[:4]}.zip"
    data = report(cache / name, kind)
    hits = data.loc[data.CNPJ.str.replace(r"\D", "", regex=True).eq(row["CNPJ_Fundo_Classe"])
                    & data.ISIN.eq(isin)
                    & data.Data_Referencia.dt.strftime("%Y-%m").eq(month)]
    if len(hits) != 1 or hits.ambiguo.any():
        return dict(arquivo=name, estado="ausente_ou_ambiguo", linhas=len(hits))
    saved = hits.iloc[0]
    day = saved.Data_Entrega.date().isoformat()
    matches = []
    for e in events:
        xml = e["conteudo"]
        if not xml or e["entrega"][:10] != day or xml["versao"] != saved.Versao:
            continue
        equal = [key for key, value in xml["campos"].items()
                 if ((pd.isna(saved[key]) and value is None)
                     or (not pd.isna(saved[key]) and value is not None
                         and Decimal(str(saved[key])) == Decimal(value)))]
        matches.append(dict(id=e["id"], iguais=len(equal), campos=len(xml["campos"])))
    return dict(arquivo=name, linhas=1, referencia=saved.Data_Referencia.date().isoformat(),
                entrega=day, versao=int(saved.Versao), candidatos=matches)


def case(cache, rows, isin, ids):
    items = rows.loc[rows.ID_Documento.isin(ids)].sort_values("Data_Hora_Entrega")
    if tuple(items.ID_Documento) != ids or len(items[KEY].drop_duplicates()) != 1:
        raise ValueError(f"Identidade ou ordem de documentos divergente em {ids}")
    first = items.iloc[0]
    series = rows.loc[rows.CNPJ_Fundo_Classe.eq(first.CNPJ_Fundo_Classe)
                      & rows.Tipo_Documento.eq(first.Tipo_Documento)
                      & rows.Data_Fim_Competencia.eq(first.Data_Fim_Competencia)]
    if len(series) != len(ids):
        raise ValueError(f"Há outra versão ou classe a revisar em {ids}")
    events = [projection(cache, e, isin) for e in items.to_dict("records")]
    instants = [datetime.fromisoformat(e["entrega"]) for e in events]
    cutoffs = [instants[0].date() - timedelta(days=1)]
    for a, b in zip(instants, instants[1:]):
        # Se não houver dia civil intermediário, testar o instante entre entregas.
        cutoffs.append(a.date() + timedelta(days=1) if (b.date() - a.date()).days > 1
                       else a + (b - a) / 2)
    cutoffs.append(instants[-1].date() + timedelta(days=1))
    cuts = {c.isoformat(): as_of(events, c.isoformat()) for c in cutoffs}
    return dict(chave=first[KEY].to_dict(), particao=first.arquivo, eventos=events, cortes=cuts,
                consolidado=consolidated(cache, first, isin, events))


def build(cache):
    rows, result = inventory(cache)
    result["amostras"] = [case(cache, rows, isin, ids) for isin, ids in SAMPLES]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--download", action="store_true", help="Baixar apenas arquivos CVM ausentes")
    parser.add_argument("--importar", type=Path, nargs="+", default=[], help="Anexos XML locais")
    parser.add_argument("--saida", type=Path, help="Padrão: arquivo no cache local")
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    if args.download:
        fetch_cvm(args.cache)
    for source in args.importar:
        import_xml(source, args.cache)
    result = build(args.cache)
    output = args.saida or args.cache / "psyche_entregas.json"
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                      encoding="utf8", newline="\n")
    print(result["totais"])
    for sample in result["amostras"]:
        print(sample["particao"], [r["estado"] for r in sample["cortes"].values()])


if __name__ == "__main__":
    main()

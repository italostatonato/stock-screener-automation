"""Aferição local da cobertura de avisos FNET. Não consulta o gerenciador ou o XML.

Amostra dirigida. Os identificadores de VGIR11 foram localizados pela página de
proventos da Carteira3. Os documentos e seus protocolos foram conferidos na aba
Protocolo do visualizador público do Fundos.NET. Um protocolo atesta o recebimento
daquela versão. Não certifica que continua ativa, o início do acesso público,
ou que se conhecem todos os avisos do fundo. Status sem evidência fica nulo.

Para reproduzir, use os ZIPs de psyche_entregas no cache pit e o CSV 2026 de
https://dados.cvm.gov.br/dataset/fi-doc-eventual. Para cada ID já conhecido,
salve localmente o HTML da aba Protocolo e importe com --importar ID ARQUIVO.
Use --eventuais ARQUIVO para indicar o CSV. O comando sem opções lê o cache e
imprime o diagnóstico JSON. Não guarde páginas, contatos ou tokens no repositório.
Não percorra sequências de números nem automatize a consulta pública protegida.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re

from lxml import html
import pandas as pd

from research.radar import psyche_entregas as pit

CACHE = pit.CACHE.parent / "avisos"
FNET = "https://fnet.bmfbovespa.com.br/fnet/publico/visualizarProtocoloDocumentoCVM?idDocumento="
EVENTUAL = "https://dados.cvm.gov.br/dados/FI/DOC/EVENTUAL/DADOS/eventual_fi_2026.csv"
VGIR11 = (1081156, 1108690, 1133327, 1160301, 1189037, 1217947,
          1244240, 1285953, 1316161, 1347596, 1379870, 1407524)
AMOSTRA = VGIR11 + (1415158, 1417971, 1397211, 1397199, 1272055, 1414271)
TIPO = "Aviso aos Cotistas - Estruturado - Rendimentos e Amortizações"
NOME = re.compile(r"([0-9]{14})-ACE([0-9]{8})V([0-9]+)-([0-9]{9})")
FII = {"F.I.I.", "CLASSES - FII", "FII"}


def _id(value):
    if not re.fullmatch(r"[1-9][0-9]{0,8}", str(value)):
        raise ValueError("ID FNET inválido")
    return int(value)


def _time(value):
    return datetime.strptime(value, "%d/%m/%Y %H:%M").isoformat(timespec="minutes")


def ler_protocolo(id_documento, data: bytes) -> dict:
    """Confere uma ficha HTML pública por ID. Não pressupõe fuso, segundos ou vigência."""
    doc = _id(id_documento)
    if not data or len(data) > 250_000:
        raise ValueError("Tamanho inválido para protocolo")
    root = html.fromstring(data.decode("utf-8-sig"), parser=html.HTMLParser(no_network=True))
    sections = root.xpath('//*[@id="protocolo"]')
    if len(sections) != 1 or "O documento foi entregue para CVM e B3" not in sections[0].xpath("normalize-space(.)"):
        raise ValueError("Protocolo sem confirmação de entrega à CVM e B3")
    fields = {}
    for table in sections[0].xpath(".//table"):
        caption = table.xpath("normalize-space(caption)")
        for row in table.xpath(".//tr"):
            cells = [cell.xpath("normalize-space(.)") for cell in row.xpath("./td")]
            if len(cells) != 2 or (caption, cells[0]) in fields:
                raise ValueError("Layout ou campo ambíguo no protocolo")
            fields[caption, cells[0]] = cells[1]
    info, other = "Informações do Documento", "Informações Adicionais"
    try:
        fund = fields["Fundo", "CNPJ"]
        cls = fields.get(("Classe", "CNPJ"))
        name = fields[info, "Protocolo do Recebimento"]
        version = int(fields[info, "Versão"])
        category = fields[info, "Identificação do Documento"]
        ref = datetime.strptime(fields[other, "Data de Referência"], "%d/%m/%Y").date()
        delivered = _time(fields[other, "Data de Entrega"])
    except KeyError as exc:
        raise ValueError("Protocolo incompleto") from exc
    changed = fields.get((other, "Data da Reapresentação"))
    revised = _time(changed) if changed else None
    proof = NOME.fullmatch(name)
    if (not proof or category != TIPO or int(proof[4]) != doc or int(proof[3]) != version
            or version < 1 or datetime.strptime(proof[2], "%d%m%Y").date().isoformat() != delivered[:10]
            or not re.fullmatch(r"[0-9]{14}", fund) or proof[1] != (cls if cls is not None else fund)):
        raise ValueError("ID, CNPJ, tipo, versão ou data não conferem com o protocolo")
    if (version == 1 and revised) or (version > 1 and revised != delivered):
        raise ValueError("Cronologia da reapresentação inconclusiva")
    return dict(id_fnet=doc, protocolo=name, cnpj_fundo=fund, cnpj_classe=cls, referencia=ref.isoformat(),
                entrega=delivered, versao=version, reapresentacao=revised,
                primeira_entrega=delivered if version == 1 else None, status="entregue",
                vigente=None, divulgacao=None, url=FNET + str(doc), sha256=sha256(data).hexdigest())


def protocolo(id_documento, cache=CACHE) -> dict:
    """Vincula ID, metadados locais e bytes originais. Captura e entrega são distintas."""
    doc = _id(id_documento)
    path = Path(cache) / "protocolos" / f"{doc}.html"
    meta = json.loads(path.with_suffix(".meta").read_bytes())
    if path.stat().st_size > 250_000:
        raise ValueError("Tamanho de protocolo excedido")
    data = path.read_bytes()
    if (meta["id_fnet"] != doc or meta["url"] != FNET + str(doc)
            or meta["sha256"] != sha256(data).hexdigest() or meta["bytes"] != len(data)
            or datetime.fromisoformat(meta["captura"]).tzinfo is None):
        raise ValueError(f"Origem, hash ou captura divergente em {doc}")
    return dict(ler_protocolo(doc, data), captura=meta["captura"])


def importar(id_documento, source, cache=CACHE):
    """Importa uma única página obtida pelo usuário, sem sobrescrever o acervo."""
    doc = _id(id_documento)
    if Path(source).stat().st_size > 250_000:
        raise ValueError("Tamanho de protocolo excedido")
    data = Path(source).read_bytes()
    proof = ler_protocolo(doc, data)
    target = Path(cache) / "protocolos" / f"{doc}.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    meta = target.with_suffix(".meta")
    if not target.exists() and not meta.exists():
        with target.open("xb") as stream:
            stream.write(data)
        with meta.open("x", encoding="utf8") as stream:
            json.dump(dict(id_fnet=doc, url=proof["url"], sha256=proof["sha256"], bytes=len(data),
                           captura=datetime.now(timezone.utc).isoformat(), metodo="importacao_local"), stream)
    saved = protocolo(doc, cache)
    if proof["sha256"] != saved["sha256"]:
        raise ValueError("ID já arquivado com outro conteúdo, use uma nova pasta de captura")
    return saved


def _entregas(folder):
    """Relê todas as partições de documentos. Não se limita à seleção de informes do piloto."""
    frames, files = {}, {}
    for url in pit.sources():
        name = url.rsplit("/", 1)[-1]
        if not name.startswith("fi_entrega_documento_"):
            continue
        path = Path(folder) / name
        files[name] = pit.check(path, url)
        for month, df in pit.tables(path):
            if month in frames:
                raise ValueError(f"Partição duplicada em {month}")
            frames[month] = df
    months = {f"{year}{m:02}" for year in range(2021, 2027) for m in range(1, 13)}
    if len(files) != 28 or set(frames) != months:
        raise ValueError("Faltam tabelas de documentos de 2021 a 2026")
    rows = pd.concat(frames.values(), ignore_index=True)
    fnet = rows[rows.Sistema_Origem.eq("FNET")]
    # Controle positivo de reapresentação. Filtrar Ativo=S perderia a primeira.
    control = fnet[fnet.ID_Documento.isin(["1294433", "1304875"])].sort_values("Data_Hora_Entrega")
    if (control.ID_Documento.tolist() != ["1294433", "1304875"]
            or not control.CNPJ_Fundo_Classe.eq("08924783000101").all()
            or not control.Tipo_Documento.eq("INFORM MENSAL").all()):
        raise ValueError("Não foi possível localizar as duas entregas de BRCR11")
    summary = dict(
        zips=len(files), tabelas=len(frames), bytes=sum(item["bytes"] for item in files.values()),
        linhas_fii=len(rows), fii_fnet=len(fnet), tipos=dict(Counter(fnet.Tipo_Documento)),
        reapresentacoes=int(fnet.Tipo_Apresentacao.eq("Reapresentação").sum()),
        inativos_na_captura=int(fnet.Ativo.eq("N").sum()), ultima_entrega=fnet.Data_Hora_Entrega.max(),
        controle_mensal_brcr=control[["ID_Documento", "Data_Hora_Entrega", "Tipo_Apresentacao",
                                       "Ativo"]].to_dict("records"),
        fonte="https://dados.cvm.gov.br/dataset/fi-doc-entrega")
    return summary, set(fnet.ID_Documento)


def _eventuais(path):
    """Mantém o corte observável no CSV. AVISO MERCADO também inclui outras categorias."""
    path = Path(path)
    if path.with_suffix(".meta").exists():
        pit.check(path, EVENTUAL)
    df = pd.read_csv(path, sep=";", encoding="latin1", dtype=str, keep_default_na=False,
                     usecols=["TP_FUNDO_CLASSE", "CNPJ_FUNDO_CLASSE", "TP_DOC", "ID_DOC",
                              "LINK_ARQ", "DT_RECEB"])
    selected = df[df.TP_FUNDO_CLASSE.isin(FII)]
    fnet = selected[selected.LINK_ARQ.str.startswith(pit.FNET)]
    if not fnet.LINK_ARQ.eq(pit.FNET + fnet.ID_DOC).all():
        raise ValueError("URL e identificador divergentes no CSV de eventuais")
    # A carta de VGIR11 de 16/11/26 menciona a divulgação de 12/11.
    # COM 1387147 não é ACE 1379870 nem parcela adicional de rendimento.
    control = fnet[fnet.ID_DOC.eq("1387147")]
    if len(control) != 1 or control.CNPJ_FUNDO_CLASSE.item() != "29.852.732/0001-91":
        raise ValueError("Controle VGIR11 ausente ou ambíguo nos eventuais")
    summary = dict(linhas=len(df), linhas_fii=len(selected), fii_fnet=len(fnet),
                   avisos_mercado_fii=int(selected.TP_DOC.eq("AVISO MERCADO").sum()),
                   ultima_entrega=selected.DT_RECEB.max(), fonte=EVENTUAL,
                   controle_vgir=dict(id_fnet=1387147, tipo=control.TP_DOC.item(),
                                      entrega=control.DT_RECEB.item(), protocolo=FNET + "1387147"))
    return summary, set(fnet.ID_DOC)


def indice(cache=CACHE, pit_cache=pit.CACHE, eventuais=None):
    """Cobertura da amostra dirigida. Jamais converte índice vazio em ausência de provento."""
    registros = [protocolo(i, cache) for i in AMOSTRA]
    deliveries, ids = _entregas(pit_cache)
    other, extra = _eventuais(eventuais or Path(cache) / "eventual_fi_2026.csv")
    rows = []
    for r in registros:
        doc = str(r["id_fnet"])
        if not r["entrega"].startswith("2026-"):
            raise ValueError("Aviso fora da janela do CSV de 2026")
        rows.append(dict(id_fnet=r["id_fnet"], referencia=r["referencia"], versao=r["versao"],
                         entrega=r["entrega"], primeira_entrega=r["primeira_entrega"],
                         em_entregas=doc in ids, em_eventuais=doc in extra,
                         apos_corte_eventuais=r["entrega"][:10] > other["ultima_entrega"],
                         apos_corte_entregas=r["entrega"][:10] > deliveries["ultima_entrega"][:10]))
    return dict(
        entregas=deliveries, eventuais=other, amostra=rows,
        protocolos=len(rows), encontrados_entregas=sum(r["em_entregas"] for r in rows),
        encontrados_eventuais=sum(r["em_eventuais"] for r in rows),
        sem_primeira_entrega=[r["id_fnet"] for r in rows if not r["primeira_entrega"]],
        cobertura="amostra_dirigida_sem_inventario_exaustivo", permite_inferir_zero=False,
        limitacao="Entrega não certifica divulgação, vigência, completude ou ausência de eventos.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=CACHE)
    parser.add_argument("--pit-cache", type=Path, default=pit.CACHE)
    parser.add_argument("--eventuais", type=Path)
    parser.add_argument("--importar", nargs=2, metavar=("ID", "HTML"))
    args = parser.parse_args()
    if args.importar:
        row = importar(*args.importar, cache=args.cache)
        result = {k: row[k] for k in ("id_fnet", "versao", "entrega", "status")}
    else:
        result = indice(args.cache, args.pit_cache, args.eventuais)
    print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()

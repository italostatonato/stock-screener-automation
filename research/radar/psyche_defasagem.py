"""Diagnóstico privado do G20. Sem parâmetros lê só o lake e os arquivos locais.

python -m research.radar.psyche_defasagem --ativo VGIR11 --comparar-revisoes

Compara em memória dois ZIPs públicos fixados, sem executar conteúdo desses ZIPs.
O campo atualizado em scripts/proventos_br.mjs (linhas 771–786 e 805–822 da
revisão pinada) é regravado se a janela mudar. Não atesta nova consulta por ISIN.
https://github.com/iorb07-ica/g20-dados/blob/3cc81410b036e1f8ae5420eecf5521eedbd767a4/scripts/proventos_br.mjs#L771-L822
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZipFile

import pandas as pd
import requests

from . import proventos as p

CUT = "2026-12-21"
FIRST = "2026-08-31"
PRIVATE = Path(".radar-cache/psyche15/auditoria")
ARCHIVE = p.BASE / "g20.zip"
PANEL = PRIVATE / "pre_score_fiis.parquet"
# Últimos commits que alteravam dados/proventos/br antes do corte e da auditoria.
REVISIONS = {
    "2026-12-19T04:56:54Z": "e0ee39d087fa347e100f07d2d23afa6fd7fdc87f",
    "2026-12-26T05:37:36Z": "3446c1906b3a32304d31aa86f25be1d80626d9f1",
}


def cohorts(data):
    """As perdas são pré-filtros. As contagens de passagem referem-se à defasagem isolada."""
    lost = data[data.dy.notna() & data.dy_estrito.isna()]
    late, linked = lost.defasado_g20, lost.vinculo_estrito
    if (lost.duplicated(["data", "ticker"]).any() or late.isna().any() or linked.isna().any()
            or (~late & linked).any() or not lost.pregao.lt(lost.data).all()):
        raise ValueError("Chave, pregão ou motivo de perda do DY estrito inconsistente")
    target = lost.loc[late & linked]
    traces = [json.loads(a) for a in target.auditoria_v2]
    summary = dict(perdas=len(lost), apenas_defasagem=len(target),
                   apenas_vinculo=int((~late & ~linked).sum()), ambos=int((late & ~linked).sum()),
                   tickers_defasados=int(target.ticker.nunique()), fiagro=int(target.fiagro.sum()),
                   estavel_pos_g20=int(target.estavel_pos_g20.sum()), sem_veto=int(target.motivo.eq("").sum()),
                   base=sum("falhou" in t for t in traces), aprovados=sum("posicao" in t for t in traces),
                   top15=sum(t.get("posicao", 16) <= 15 for t in traces))
    return summary, target


def folder(revision):
    return f"g20-dados-{revision}/dados/proventos/br"


def member(revision, ticker):
    if not re.fullmatch(r"[A-Z0-9]{4,12}", ticker):
        raise ValueError("Código inválido")
    return f"{folder(revision)}/{ticker}.json"


def read_member(archive, path):
    if archive.getinfo(path).file_size > 5_000_000:
        raise ValueError("Arquivo G20 inesperado")
    return archive.read(path)


def observation(row, doc):
    """Uma alteração de arquivo e uma data de pagamento não são certificados de cobertura."""
    if (doc["ticker"], doc["isin"], doc["cnpj"], doc["atualizado"]) != (
            row.ticker, row.isin, row.id, row.atualizacao_g20):
        raise ValueError("Divergência de identidade ou revisão na janela")
    if not date.fromisoformat(doc["atualizado"]) < date.fromisoformat(row.pregao):
        raise ValueError("Arquivo classificado incorretamente como defasado")
    records = [e for e in doc["proventos"] if row.inicio_dy <= e["dataCom"] <= row.pregao
               and (e.get("aprovado") or "") < row.data]
    last = max((e for e in records if e["tipo"] == "REND"), key=lambda e: e["dataCom"], default=None)
    return dict(data=row.data, ticker=row.ticker, cnpj=row.id, isin=row.isin, pregao=row.pregao,
                arquivo=member(p.REV, row.ticker), atualizado=doc["atualizado"], consulta_comprovada=None,
                ultimo_rendimento=last, ultima_data_com=max((e["dataCom"] for e in records), default=None),
                avisos_falhos=doc.get("avisosFalhos"), avisos_ignorados=doc.get("avisosIgnorados"),
                inicio_dy=row.inicio_dy, eventos_rend=row.eventos_rend, dy=row.dy, dy_estrito=None,
                posicao_simulada=json.loads(row.auditoria_v2).get("posicao"))


def compare_archive(archive, revision, hashes):
    """Índice global, alteração por instrumento e verificação individual têm escopos diferentes."""
    index_name = folder(revision) + "/indice.json"
    index = json.loads(read_member(archive, index_name))
    counts = Counter(identicos=0, alterados=0, ausentes=0)
    for ticker, expected in hashes.items():
        try:
            raw = read_member(archive, member(revision, ticker))
        except KeyError:
            counts["ausentes"] += 1
            continue
        counts["identicos" if sha256(raw).hexdigest() == expected else "alterados"] += 1
    return dict(revisao=revision, indice_global=index["atualizado"], **counts)


def fetch(revision):
    """Somente revisões públicas enumeradas. Sem token, extração ou persistência."""
    if revision not in REVISIONS.values():
        raise ValueError("Revisão não autorizada no diagnóstico")
    url = "https://codeload.github.com/iorb07-ica/g20-dados/zip/" + revision
    copy = BytesIO()
    with requests.get(url, stream=True, timeout=(10, 60), allow_redirects=False) as response:
        if response.status_code != 200:
            raise ValueError(f"Resposta inesperada do arquivo G20 ({response.status_code})")
        for block in response.iter_content(65536):
            if copy.tell() + len(block) > 32_000_000:
                raise ValueError("ZIP acima do limite do piloto")
            copy.write(block)
    return copy


def audit(tickers=(), compare=False):
    known = json.loads((PRIVATE / "hashes.json").read_bytes())
    for path in (ARCHIVE, PANEL):
        matches = [h for name, h in known.items() if name.replace("\\", "/") == path.as_posix()]
        if matches != [sha256(path.read_bytes()).hexdigest()]:
            raise ValueError(f"Insumo local divergente em {path.name}")
    source = pd.read_parquet(PANEL)
    days = {d.name for d in Path("data/lake/snapshots").iterdir() if d.is_dir() and FIRST <= d.name <= CUT}
    data = source.loc[source.data.isin(days)]
    if data.empty or CUT not in set(data.data):
        raise ValueError("Falta a data de corte na interseção do lake com o painel")
    total, deferred = cohorts(data)
    last, targets = cohorts(data.loc[data.data.eq(CUT)])
    examples, hashes, failures = {}, {}, Counter()
    with ZipFile(ARCHIVE) as original:
        for ticker, rows in deferred.groupby("ticker"):
            raw = read_member(original, member(p.REV, ticker))
            doc = json.loads(raw)
            for row in rows.itertuples(index=False):
                detail = observation(row, doc)
                if row.data == CUT:
                    hashes[ticker] = sha256(raw).hexdigest()
                    failures[str(detail["avisos_falhos"])] += 1
                    if ticker in tickers:
                        examples[ticker] = dict(sha256=hashes[ticker], **detail)
        if len(hashes) != len(targets) or set(tickers) != set(examples):
            raise ValueError("Código fora dos casos com defasagem isolada no corte")
        baseline = compare_archive(original, p.REV, hashes)
    revisions = []
    if compare:
        for timestamp, rev in REVISIONS.items():
            with fetch(rev) as private_copy, ZipFile(private_copy) as archive:
                revisions.append(dict(commit_utc=timestamp, **compare_archive(archive, rev, hashes)))
    return dict(datas=int(data.data.nunique()), total=total, corte=CUT, no_corte=last,
                arquivo_base=str(ARCHIVE), painel=str(PANEL), origem=baseline,
                avisos_falhos_por_arquivo_no_corte=dict(failures), casos_privados=examples,
                comparacoes_no_corte=revisions,
                consulta_individual_comprovada=False, publicavel=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ativo", action="append", default=[], help="Exibir detalhe privado do caso")
    parser.add_argument("--comparar-revisoes", action="store_true", help="Ler os dois ZIPs públicos em memória")
    args = parser.parse_args()
    print(json.dumps(audit(args.ativo, args.comparar_revisoes), allow_nan=False, ensure_ascii=False, indent=2))

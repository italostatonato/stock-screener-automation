"""Triagem offline de entregas IPE. Resultados agregados, sem inferir DY ou ausência."""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

import pandas as pd

from .acoes import archive, read_table


def categorias(docs, inicio, sinal):
    if not inicio < sinal:
        raise ValueError("Intervalo inválido")
    datas = pd.to_datetime(docs.Data_Entrega, format="%Y-%m-%d", errors="raise")
    if datas.isna().any() or not datas.dt.strftime("%Y-%m-%d").eq(docs.Data_Entrega).all():
        raise ValueError("Data de entrega inválida")
    periodo = docs.loc[(datas >= pd.Timestamp(inicio)) & (datas < pd.Timestamp(sinal))]
    rel = periodo.loc[periodo.Categoria.eq("Relatório Proventos")]
    termos = r"dividendo|juros sobre (?:o )?capital|\bjscp\b|\bjcp\b|remuneração aos acionistas"
    outros = periodo.loc[periodo.Assunto.astype("string").str.contains(termos, case=False, na=False)
                         & ~periodo.Categoria.eq("Relatório Proventos")]
    if periodo.CNPJ_Companhia.isna().any():
        raise ValueError("Documento sem emissor")
    return periodo, rel, outros


def resumo(docs, inicio, sinal):
    """Conta documentos do intervalo por entrega, não parcelas nem eventos econômicos."""
    periodo, rel, outros = categorias(docs, inicio, sinal)
    versao = pd.to_numeric(rel.Versao, errors="raise")
    if not rel.Versao.astype("string").str.fullmatch(r"[1-9]\d*", na=False).all():
        raise ValueError("Versão inválida")
    referencia = pd.to_datetime(rel.Data_Referencia, format="%Y-%m-%d", errors="coerce")
    atraso = (pd.to_datetime(rel.Data_Entrega) - referencia).dt.days
    return dict(inicio=str(inicio), sinal_exclusivo=str(sinal), documentos=len(periodo),
                ultima_entrega=periodo.Data_Entrega.max() if len(periodo) else None,
                relatorios=len(rel), emissores=int(rel.CNPJ_Companhia.nunique()),
                versao_maior_1=int((versao > 1).sum()),
                rotulo_apresentacao=int(rel.Tipo_Apresentacao.eq("AP - Apresentação").sum()),
                entrega_posterior=int((atraso > 0).sum()), referencia_futura=int((atraso < 0).sum()),
                referencia_invalida=int(referencia.isna().sum()),
                referencia_anterior_inicio=int((referencia < pd.Timestamp(inicio)).sum()),
                assunto_preenchido=int(rel.Assunto.notna().sum()),
                protocolo_preenchido=int(rel.Protocolo_Entrega.notna().sum()),
                outros_por_assunto=len(outros), emissores_outros=int(outros.CNPJ_Companhia.nunique()),
                emissores_so_assunto=len(set(outros.CNPJ_Companhia) - set(rel.CNPJ_Companhia)),
                categorias_outros={k: int(v) for k, v in outros.Categoria.value_counts().items()},
                completo_por_isin=False, dy_verificado=None, publicavel=False)


def cruzar(docs, inicio, sinal, painel, selecao):
    """Compara emissores e contagens, sem inferir a identidade de parcelas."""
    if (pd.Timestamp(sinal) - pd.DateOffset(years=1)).date() != inicio:
        raise ValueError("O cotejo do DY exige 12 meses")
    painel = painel.loc[painel.data.eq(str(sinal))].copy()
    funil = selecao["funil"]
    if len(painel) != funil["candidatos"] or painel.ticker.duplicated().any():
        raise ValueError("Candidatos incompatíveis")
    trace = painel.auditoria_v2.map(json.loads)
    painel["pos"] = trace.map(lambda t: t.get("posicao"))
    base = painel.loc[trace.map(lambda t: "falhou" in t)].copy()
    if (len(base) != funil["base"] or base.id.duplicated().any()
            or not base.id.str.fullmatch(r"\d{14}", na=False).all()
            or not base.dy.gt(0).all() or not base.datas_com.gt(0).all()):
        raise ValueError("Base por CNPJ inconsistente")
    periodo, rel, outros = categorias(docs, inicio, sinal)

    def contar(f):
        ids = f.CNPJ_Companhia.str.replace(r"[./-]", "", regex=True)
        if not ids.str.fullmatch(r"\d{14}", na=False).all():
            raise ValueError("CNPJ do IPE inválido")
        return base.id.map(ids.value_counts()).fillna(0).astype(int)

    base["documentos"] = contar(periodo)
    base["rel"] = contar(rel)
    base["mencoes"] = contar(outros)
    base["rev"] = contar(rel.loc[pd.to_numeric(rel.Versao) > 1])
    base["antiga"] = contar(rel.loc[rel.Data_Referencia.lt(str(inicio))])
    aprovados = base.loc[base.pos.notna()].sort_values("pos")
    top = aprovados.head(15)
    if (aprovados.pos.tolist() != list(range(1, funil["aprovados"]+1))
            or len(top) != funil["selecionados"]
            or top.ticker.tolist() != [t["ticker"] for t in selecao["top"]]):
        raise ValueError("Posições divergem da simulação")

    def cobertura(g):
        return dict(emissores=len(g), com_documentos=int(g.documentos.gt(0).sum()),
                    com_relatorio=int(g.rel.gt(0).sum()), com_mencoes=int(g.mencoes.gt(0).sum()),
                    so_mencoes=int((g.mencoes.gt(0) & g.rel.eq(0)).sum()),
                    relatorios=int(g.rel.sum()), mencoes=int(g.mencoes.sum()),
                    versao_maior_1=int(g.rev.sum()), emissores_com_revisao=int(g.rev.gt(0).sum()),
                    so_revisoes=int((g.rev.gt(0) & g.rel.eq(g.rev)).sum()),
                    anteriores=int(g.antiga.sum()), so_anteriores=int((g.rel.gt(0) & g.rel.eq(g.antiga)).sum()),
                    datas_com=int(g.datas_com.sum()), menos=int(g.rel.lt(g.datas_com).sum()),
                    iguais=int(g.rel.eq(g.datas_com).sum()), mais=int(g.rel.gt(g.datas_com).sum()))

    return dict(base=cobertura(base), aprovados=cobertura(aprovados), top=cobertura(top))


def confronto_local(docs, inicio, sinal, pasta):
    def conferido(path):
        hashes = json.loads((pasta / "auditoria/hashes.json").read_bytes())
        esperados = [v for k, v in hashes.items() if k.replace("\\", "/") == path.as_posix()]
        if esperados != [sha256(path.read_bytes()).hexdigest()]:
            raise ValueError("Hash privado divergente")
        return path

    sim = conferido(pasta / "preview/data/psyche15/simulacao.json")
    historico = json.loads(sim.read_bytes())
    if historico["origem"] != "SIMULACAO_RETROSPECTIVA" or historico["versao"] != "PSYCHE_15_V2":
        raise ValueError("Histórico incompatível")
    panel = pd.read_parquet(conferido(pasta / "auditoria/pre_score_acoes.parquet"),
                            filters=[("data", "==", str(sinal))])
    return cruzar(docs, inicio, sinal, panel, historico["datas"][str(sinal)]["acoes"])


def revisao_local(antiga, arquivo, url, sinal):
    """Compara capturas de um mesmo ZIP, sem substituir o histórico anterior."""
    meta = json.loads(arquivo.with_suffix(".meta").read_bytes())
    if meta["url"] != url or meta["sha256"] != sha256(arquivo.read_bytes()).hexdigest():
        raise ValueError("Revisão IPE incompatível")
    with ZipFile(arquivo) as z:
        nova = read_table(z, "ipe", sinal.year)
    antes = nova.loc[nova.Data_Entrega.lt(str(sinal))]
    velhos = antiga.loc[antiga.Data_Entrega.lt(str(sinal))]
    novos = antes.loc[~antes.Link_Download.isin(velhos.Link_Download)]
    posteriores = nova.loc[nova.Data_Entrega.ge(str(sinal)) & nova.Categoria.eq("Relatório Proventos")]
    sem_nome = [c for c in antes.columns if c != "Nome_Companhia"]
    def linhas(frame, colunas):
        return Counter(frame[colunas].fillna("").itertuples(index=False, name=None))

    comuns = antes.loc[~antes.index.isin(novos.index)]
    alteradas = linhas(velhos, list(velhos.columns)) - linhas(comuns, list(velhos.columns))
    return dict(sha256=meta["sha256"], captura=meta["coleta"], novos_links_antes=len(novos),
                novos_relatorios_antes=int(novos.Categoria.eq("Relatório Proventos").sum()),
                linhas_antigas_divergentes=sum(alteradas.values()),
                antigos_reconciliados_sem_nome=linhas(velhos, sem_nome) == linhas(comuns, sem_nome),
                relatorios_desde_sinal=len(posteriores),
                destes_referencia_anterior=int(posteriores.Data_Referencia.lt(str(sinal)).sum()))


def audit(inicio, sinal, *, cruzamento=False, revisao=False):
    if not inicio < sinal:
        raise ValueError("Intervalo inválido")
    files, frames = {}, []
    for year in range(inicio.year, date.fromordinal(sinal.toordinal()-1).year + 1):
        path, meta = archive("ipe", year, offline=True)
        with ZipFile(path) as z:
            frames.append(read_table(z, "ipe", year))
        files[year] = {k: meta[k] for k in ("url", "sha256", "retrieved")}
    pasta = Path(".radar-cache/psyche15")
    docs = pd.concat(frames, ignore_index=True)
    resultado = dict(arquivos=files, **resumo(docs, inicio, sinal))
    if cruzamento:
        resultado["cruzamento"] = confronto_local(docs, inicio, sinal, pasta)
    if revisao:
        if sinal.year not in files:
            raise ValueError("O sinal precisa pertencer ao ano do último ZIP")
        zip_novo = pasta / f"pit/ipe_cia_aberta_{sinal.year}.zip"
        resultado["revisao"] = revisao_local(frames[-1], zip_novo, files[sinal.year]["url"], sinal)
    return resultado


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--inicio", type=date.fromisoformat, default=date(2026, 12, 1))
    cli.add_argument("--sinal", type=date.fromisoformat, default=date(2026, 12, 21))
    cli.add_argument("--cruzar", action="store_true", help="Cotejar os 12 meses com o painel V2 privado")
    cli.add_argument("--revisao", action="store_true", help="Comparar a segunda captura local do último ZIP")
    args = cli.parse_args()
    print(json.dumps(audit(args.inicio, args.sinal, cruzamento=args.cruzar, revisao=args.revisao),
                     ensure_ascii=False, allow_nan=False, indent=2))

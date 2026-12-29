"""Triagem offline de entregas IPE. Resultados agregados, sem inferir DY ou ausência."""
from __future__ import annotations

import argparse
from datetime import date
import json
from zipfile import ZipFile

import pandas as pd

from .acoes import archive, read_table


def resumo(docs, inicio, sinal):
    """Conta documentos do intervalo por entrega, não parcelas nem eventos econômicos."""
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
    versao = pd.to_numeric(rel.Versao, errors="raise")
    if not rel.Versao.astype("string").str.fullmatch(r"[1-9]\d*", na=False).all():
        raise ValueError("Versão inválida")
    referencia = pd.to_datetime(rel.Data_Referencia, format="%Y-%m-%d", errors="coerce")
    atraso = (datas.loc[rel.index] - referencia).dt.days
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


def audit(inicio, sinal):
    if not inicio < sinal:
        raise ValueError("Intervalo inválido")
    files, frames = {}, []
    for year in range(inicio.year, date.fromordinal(sinal.toordinal()-1).year + 1):
        path, meta = archive("ipe", year, offline=True)
        with ZipFile(path) as z:
            frames.append(read_table(z, "ipe", year))
        files[year] = {k: meta[k] for k in ("url", "sha256", "retrieved")}
    return dict(arquivos=files, **resumo(pd.concat(frames, ignore_index=True), inicio, sinal))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--inicio", type=date.fromisoformat, default=date(2026, 12, 1))
    cli.add_argument("--sinal", type=date.fromisoformat, default=date(2026, 12, 21))
    args = cli.parse_args()
    print(json.dumps(audit(args.inicio, args.sinal), ensure_ascii=False, allow_nan=False, indent=2))

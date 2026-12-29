"""Diagnóstico offline de identidades CVM. Não devolve tabelas de ativos nem acessa a rede."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from hashlib import sha256
from io import BytesIO, TextIOWrapper
import json
from pathlib import Path
import re
from zipfile import ZipFile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
CVM = "https://dados.cvm.gov.br/dados/"


def isin(valor):
    if not re.fullmatch(r"BR[A-Z0-9]{9}[0-9]", valor):
        return False
    digitos = "".join(str(int(c, 36)) for c in valor)
    soma = 0
    for i, d in enumerate(reversed(digitos)):
        n = int(d) * (1 + i % 2)
        soma += n // 10 + n % 10
    return soma % 10 == 0


def cnpj(valor):
    return bool(re.fullmatch(r"[0-9A-Z]{2}\.[0-9A-Z]{3}\.[0-9A-Z]{3}/[0-9A-Z]{4}-[0-9]{2}", valor)
                and valor != "00.000.000/0000-00")


def linhas(arquivo, nome):
    if arquivo.namelist().count(nome) != 1:
        raise ValueError(f"CSV ausente ou repetido: {nome}")
    with arquivo.open(nome) as bruto, TextIOWrapper(bruto, encoding="latin1", newline="") as texto:
        yield from csv.DictReader(texto, delimiter=";", strict=True)


def vigente(r, inicio, fim, dia):
    return (bool(r[inicio]) and date.fromisoformat(r[inicio]) <= dia
            and (not r[fim] or dia < date.fromisoformat(r[fim])))


def unicos(pares, validar, inverso=True):
    # Posições do mesmo papel em diversas carteiras são observações repetidas.
    ids, codigos = defaultdict(set), defaultdict(set)
    for codigo, valor in pares:
        if codigo:
            ids[codigo].add(valor)
            if validar(valor):
                codigos[valor].add(codigo)
    colisoes = {v for v, chaves in codigos.items() if len(chaves) > 1} if inverso else set()
    ok = {k for k, vs in ids.items() if len(vs) == 1 and not vs & colisoes and validar(next(iter(vs)))}
    return ok, dict(chaves=len(ids), ids_validos=len(codigos), ids_compartilhados=len(colisoes),
                    chaves_ambiguas=sum(len(v) > 1 for v in ids.values()),
                    chaves_com_id_invalido=sum(not all(map(validar, v)) for v in ids.values()),
                    chaves_univocas=len(ok))


def ultimos(registros, campos, corte):
    """Só versões entregues antes do dia do sinal. Não desempatar por posição no CSV."""
    titular, referencia, entrega, versao = campos
    ordem, grupo = {}, defaultdict(list)
    for r in registros:
        ref, envio = date.fromisoformat(r[referencia]), date.fromisoformat(r[entrega])
        if envio >= corte or ref >= corte:
            continue
        chave = r[titular]
        v = int(r[versao])
        if not cnpj(chave) or v < 1:
            raise ValueError("CNPJ ou versão inválida")
        prioridade = (ref, v, envio)
        if chave not in ordem or prioridade > ordem[chave]:
            grupo[chave] = []
            ordem[chave] = prioridade
        if prioridade == ordem[chave]:
            grupo[chave].append(r)
    return grupo


def fii(z, mes, corte):
    rows = linhas(z, f"inf_mensal_fii_geral_{mes[:4]}.csv")
    grupo = ultimos((r for r in rows if r["Data_Referencia"] == mes + "-01"),
                     ("CNPJ_Fundo_Classe", "Data_Referencia", "Data_Entrega", "Versao"), corte)
    bolsa = {k: rs for k, rs in grupo.items() if any(r["Mercado_Negociacao_Bolsa"] == "S" for r in rs)}
    _, resumo = unicos(((k, r["Codigo_ISIN"]) for k, rs in bolsa.items() for r in rs), isin)
    return dict(classes=len(grupo), sem_isin=sum(all(not r["Codigo_ISIN"] for r in rs)
                                               for rs in grupo.values()), bolsa=resumo,
                ticker_disponivel=False)


def cobertura(pares, ativos, amostras, validar, inverso):
    bruto, _ = unicos(((k, v) for k, v in pares if v), bool, False)
    ok, resumo = unicos(ativos, validar, inverso)
    return dict(linhas=len(pares), literal={k: len(s & bruto) for k, s in amostras.items()},
                com_filtros={k: len(s & ok) for k, s in amostras.items()}, **resumo)


def cda(z, mes, corte, amostras):
    pares, ativos = set(), set()
    total = 0
    for r in linhas(z, f"cda_fi_BLC_4_{mes.replace('-', '')}.csv"):
        ref = date.fromisoformat(r["DT_COMPTC"])
        if ref.strftime("%Y-%m") != mes or ref >= corte:
            raise ValueError("Competência do CDA divergente ou futura")
        total += 1
        par = r["CD_ATIVO"], r["CD_ISIN"]
        pares.add(par)
        if vigente(r, "DT_INI_VIGENCIA", "DT_FIM_VIGENCIA", corte):
            ativos.add(par)
    resultado = cobertura(pares, ativos, amostras, isin, True)
    resultado["linhas"] = total
    return resultado


def fca(z, corte, amostras):
    nome = f"fca_cia_aberta_{corte.year}.csv"
    grupo = ultimos(linhas(z, nome), ("CNPJ_CIA", "DT_REFER", "DT_RECEB", "VERSAO"), corte)
    documentos = {(k, rs[0]["DT_REFER"], int(rs[0]["VERSAO"]), rs[0]["ID_DOC"])
                  for k, rs in grupo.items() if len(rs) == 1 and rs[0]["ID_DOC"]}
    pares, ativos = [], []
    for r in linhas(z, f"fca_cia_aberta_valor_mobiliario_{corte.year}.csv"):
        par = r["Codigo_Negociacao"], r["CNPJ_Companhia"]
        pares.append(par)
        chave = (par[1], r["Data_Referencia"], int(r["Versao"]), r["ID_Documento"])
        if (chave in documentos and r["Mercado"] == "Bolsa" and r["Sigla_Entidade_Administradora"] == "B3"
                and vigente(r, "Data_Inicio_Negociacao", "Data_Fim_Negociacao", corte)):
            ativos.append(par)
    # Duas espécies distintas podem compartilhar a mesma companhia.
    return cobertura(pares, ativos, amostras, cnpj, False)


def verificar(pasta, origem, nome, corte, analisar):
    indice = pasta / (nome + ".meta")
    por_hash = not indice.is_file()
    if por_hash:
        indice = pasta / (nome + ".json")
    if not indice.is_file():
        return dict(bloqueio="sem_metadados", admissivel=None)
    meta = json.loads(indice.read_bytes())
    digest = meta["sha256"]
    if not re.fullmatch("[a-f0-9]{64}", digest) or meta["url"] != CVM + origem + "/DADOS/" + nome + ".zip":
        raise ValueError("Metadados de origem inválidos")
    caminho = pasta / ((digest if por_hash else nome) + ".zip")
    if not caminho.is_file():
        return dict(bloqueio="sem_zip", admissivel=None)
    dados = caminho.read_bytes()
    if sha256(dados).hexdigest() != digest:
        raise ValueError("ZIP divergente do hash declarado")
    instante = datetime.fromisoformat(meta.get("coleta") or meta["retrieved"])
    if instante.tzinfo is None:
        raise ValueError("Coleta sem fuso")
    fuso = ZoneInfo("America/Sao_Paulo")
    motivo = "coleta_no_dia_ou_posterior" if instante.astimezone(fuso).date() >= corte else None
    alterado = meta.get("modificado") or meta.get("modified")
    if alterado and parsedate_to_datetime(alterado) > instante:
        motivo = "modificacao_posterior_a_coleta"
    with ZipFile(BytesIO(dados)) as z:
        resumo = analisar(z)
    return dict(sha256=digest, coleta=instante.isoformat(), bloqueio=motivo,
                retrospectivo=resumo if motivo else None, admissivel=None if motivo else resumo)


def relatorio(corte, mes, snapshot, pit, acoes):
    if snapshot["data"] != corte.isoformat() or date.fromisoformat(mes + "-01") >= corte.replace(day=1):
        raise ValueError("Snapshot ou competência incompatível com o corte")
    amostras = {}
    for classe, coluna in (("acoes", "Ação"), ("fiis", "FUNDOS")):
        amostras[classe] = {r[coluna] for r in snapshot[classe]}
        amostras["ml_" + classe] = {r["Ticker"] for r in snapshot["modelos_ml"]["ranking"][classe]}
    return dict(corte_exclusivo=str(corte), competencia=mes, publicavel=False,
                amostras={k: len(s) for k, s in amostras.items()},
                cda=verificar(pit, "FI/DOC/CDA", "cda_fi_" + mes.replace("-", ""), corte,
                              lambda z: cda(z, mes, corte, amostras)),
                fca=verificar(acoes, "CIA_ABERTA/DOC/FCA", f"fca_cia_aberta_{corte.year}", corte,
                              lambda z: fca(z, corte, amostras)),
                fii=verificar(pit, "FII/DOC/INF_MENSAL", "inf_mensal_fii_" + mes[:4], corte,
                              lambda z: fii(z, mes, corte)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corte", type=date.fromisoformat, required=True)
    p.add_argument("--competencia", help="AAAA-MM, padrão mês anterior")
    p.add_argument("--snapshot", type=Path)
    p.add_argument("--pit", type=Path, default=ROOT / ".radar-cache/psyche15/pit")
    p.add_argument("--acoes", type=Path, default=ROOT / ".radar-cache/acoes")
    args = p.parse_args()
    mes = args.competencia or (args.corte.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    path = args.snapshot or ROOT / f"docs/data/{args.corte}.json"
    print(json.dumps(relatorio(args.corte, mes, json.loads(path.read_bytes()), args.pit, args.acoes), indent=2))

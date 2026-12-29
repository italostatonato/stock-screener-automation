"""Painel de ações da pesquisa Psyche 15. Sem seleção, quartis ou publicação."""
from __future__ import annotations

import argparse
from collections import defaultdict
from decimal import Decimal
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import xml.etree.ElementTree as ET
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.radar import acoes, complementos, lacunas, proventos as p

CACHE = Path(".radar-cache")
DEST = CACHE / "psyche15/acoes.parquet"
DATES = pd.date_range("2022-01-03", "2026-12-21", freq="W-MON").strftime("%Y-%m-%d")
ENERGISA = "00.864.214/0001-06"
# Identificação por classe, data-com e valor unitário histórico nominal.
# As duas parcelas de 02/05 são extraordinárias. As de 25/04 seguem a política.
PETRO = {"2021-08-16": 1.609911, "2024-05-02": .84962838,
         "2024-12-11": 1.55174293, "2026-12-07": 1.21035949}
FINANCE = r"(?:Bancos|Crédito Imobiliário|Intermediação Financeira|Seguradoras e Corretoras)$"
KEPL = "BRKEPLACNOR1"
# EscalaQtdAcoes, quantidade em capital integralizado e hash do XML original.
XML = {
    "112054": (2, 5132458, "85f3150971451bfc434ff94ca82dfea9762cd583ca98e6c02608fbb6a1090e8d"),
    "114080": (2, 4999040, "26da4c11beb9577d34b7232183e30ecf462dd784052c8d9f788fb5b0b4677b77"),
    "142693": (1, 2289424663, "f39459009eaadd95f0fee471fd88bbb64d77f4e64fecf612199427470115d4ea"),
    "143317": (1, 2289424663, "ebd925e32a5fc775c119d321a3cc5a734cec8336e7708154af03c6a8676b31e0"),
}


def restore_itr(x):
    """ENGI 3T24, v1 ENET 142693. Valores da primeira entrega, nunca da revisão."""
    idx = x.CNPJ_CIA.eq(ENERGISA) & x.ID_DOC.eq("142693") & x.VERSAO.eq(1)
    if not idx.any():
        return
    if not (x.loc[idx, "DT_REFER"].eq("2024-09-30") & x.loc[idx, "DT_RECEB"].eq("2024-11-07")
            & x.loc[idx, "Data_Execucao"].gt("2024-11-07") & x.loc[idx, "Data_Execucao"].le("2024-11-14")
            & x.loc[idx, "DFP_ID_DOC"].eq("134790") & x.loc[idx, "DFP_Escopo"].eq("con")).all():
        raise ValueError("Chaves de Energisa divergentes")
    for key, value in {"Ativo": 73818475, "Caixa": 1098264, "Aplicacoes": 7872233,
                       "Fornecedores": 2856826, "Curto": 7701035, "Longo": 25663181,
                       "Patrimonio": 20491832, "Minoritarios": 4262545}.items():
        x.loc[idx, key] = value * 1000
    x.loc[idx, "PL"] = x.loc[idx, "Patrimonio"] - x.loc[idx, "Minoritarios"]
    x.loc[idx, "Acoes"] = XML["142693"][1]
    x.loc[idx, "Escopo"] = "con"
    # Em milhares. DFP 134790 (v3, 15/03/24) + 9M24 − 9M23 da v1.
    x.loc[idx, "Bruto"] = (7780989 + 6440659 - 5609039) * 1000
    x.loc[idx, "Adm"] = (-1546368 - 1281336 + 1072013) * 1000
    x.loc[idx, "Vendas"] = 0


def enet_check(protocol, blob):
    """Valida o XML, não o PDF reemitido a cada download. Nenhuma extração no disco."""
    unit, shares, digest = XML[protocol]
    with ZipFile(BytesIO(blob)) as z:
        name, = [n for n in z.namelist() if n[0].isdigit() and n.endswith(".xml")]
        form, = [n for n in z.namelist() if n.startswith("FormularioDemonstracao") and n.endswith(".xml")]
        if z.getinfo(name).file_size > 32_000_000 or z.getinfo(form).file_size > 1_000_000:
            raise ValueError("Arquivo CVM inesperado")
        body = z.read(name)
        if sha256(body).hexdigest() != digest:
            raise ValueError(f"XML divergente do protocolo {protocol}")
        meta = ET.fromstring(z.read(form))
    root = ET.fromstring(body)
    if (meta.findtext("NumeroSequencialDocumento") != protocol
            or int(root.findtext(".//EscalaQtdAcoes")) != unit
            or int(root.findtext(".//QtdeTotalAcoes")) != shares):
        raise ValueError(f"Identidade ou quantidade incompatível em {protocol}")
    result = {"protocolo": protocol, "referencia": root.findtext(".//DataReferencia"),
              "versao": root.findtext("Documento/VersaoDocumento"), "escala": unit,
              "acoes": shares, "sha256": digest}
    if protocol in {"142693", "143317"}:
        consolidated = root.find("DadosITR/Formulario/DfConsolidadas")
        fields = {r.findtext("CodigoConta"): r for r in consolidated.iter("Conta")}
        def value(code, field):
            text = fields[code].findtext(field)
            return int(Decimal(text.replace(".", "").replace(",", ".")))
        result["dre"] = [(value(c, "AcumuladoExercicioAtual"), value(c, "AcumuladoExercicioAnterior"))
                         for c in ("3.03", "3.04.01", "3.04.02", "3.05")]
        result["balanco"] = [value(c, "TrimestreAtual") for c in (
            "1", "1.01.01", "1.01.02", "2.01.02", "2.01.04", "2.02.01", "2.03", "2.03.09")]
        result["motivo"] = root.findtext("Documento/MotivoReapresentacao")
        if (result["dre"] != [(6440659, 5609039), (0, 0), (-1281336, -1072013), (4808633, 4497534)]
                or result["balanco"] != [73818475, 1098264, 7872233, 2856826, 7701035, 25663181, 20491832, 4262545]):
            raise ValueError("Rubricas divergentes")
    return result


def check_documents():
    """Quatro arquivos públicos da CVM, em memória. Opcional e fora da geração semanal."""
    import requests
    for protocol in XML:
        url = ("https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx"
               f"?CodigoInstituicao=1&NumeroSequencialDocumento={protocol}")
        with requests.get(url, timeout=(15, 120)) as response:
            response.raise_for_status()
            print(enet_check(protocol, response.content), flush=True)


def implied(z, kind, year, scope):
    """Ordem de grandeza das ações pelo lucro / LPA básico ON do próprio documento."""
    net = "3.11.01" if scope == "con" else "3.11"
    v = acoes.read_table(z, kind, year, "DRE_" + scope, usecols=[
        *acoes.KEY, "MOEDA", "ESCALA_MOEDA", "DT_INI_EXERC", "DT_FIM_EXERC",
        "ORDEM_EXERC", "CD_CONTA", "DS_CONTA", "VL_CONTA",
    ])
    item = v.CD_CONTA.eq(net) | (v.CD_CONTA.str.startswith("3.99.01.") & v.DS_CONTA.eq("ON"))
    d = v[item & v.MOEDA.eq("REAL") & v.ORDEM_EXERC.eq("ÚLTIMO")
          & v.DT_FIM_EXERC.eq(v.DT_REFER) & v.DT_INI_EXERC.eq(f"{year}-01-01")].copy()
    d["VERSAO"] = pd.to_numeric(d.VERSAO)
    d["field"] = np.where(d.CD_CONTA.eq(net), "lucro", "lpa")
    d["valor"] = pd.to_numeric(d.VL_CONTA) * d.ESCALA_MOEDA.map(
        {"MIL": 1000., "UNIDADE": 1.}).where(d.CD_CONTA.eq(net), 1.)
    d = d.drop_duplicates([*acoes.KEY, "field"], keep=False).pivot(
        index=acoes.KEY, columns="field", values="valor")
    d["implícitas"] = acoes.ratio(d.lucro, d.lpa)
    d["Escopo"] = scope
    return d.reset_index()[[*acoes.KEY, "Escopo", "implícitas"]].assign(CATEG_DOC=kind.upper())


def shares_check(x):
    reports, fre = [], []
    for y in range(2020, 2027):
        with ZipFile(acoes.archive("fre", y, offline=True)[0]) as z:
            docs = acoes.read_table(z, "fre", y)
            cap = acoes.read_table(z, "fre", y, "capital_social")
            cap = cap[cap.Tipo_Capital.eq("Capital Integralizado")].rename(columns={
                "CNPJ_Companhia": "CNPJ_CIA", "ID_Documento": "ID_DOC"})
            cap = cap.drop_duplicates(["CNPJ_CIA", "ID_DOC"], keep=False)
            cap = cap.merge(docs[["CNPJ_CIA", "ID_DOC", "DT_RECEB"]], on=["CNPJ_CIA", "ID_DOC"])
            cap = cap[cap.Data_Autorizacao_Aprovacao.fillna("").le(cap.DT_RECEB)]
            cap["fre_acoes"] = pd.to_numeric(cap.Quantidade_Total_Acoes)
            fre.append(cap[["CNPJ_CIA", "DT_RECEB", "ID_DOC", "fre_acoes"]])
        if y < 2021:
            continue
        for kind in (["itr", "dfp"] if y < 2026 else ["itr"]):
            with ZipFile(acoes.archive(kind, y, offline=True)[0]) as z:
                for scope in ("con", "ind"):
                    reports.append(implied(z, kind, y, scope))
    keys = [*acoes.KEY, "Escopo", "CATEG_DOC"]
    x = x.merge(pd.concat(reports).drop_duplicates(keys, keep=False), on=keys, how="left", validate="m:1")
    # O FRE é evidência de escala. Nunca transplantar a contagem do FRE à ITR.
    fre = pd.concat(fre, ignore_index=True).rename(columns={"ID_DOC": "fre_protocolo", "DT_RECEB": "fre_entrega"})
    fre["when"] = pd.to_datetime(fre.fre_entrega)
    x["when"] = pd.to_datetime(x.Data_Execucao)
    x = pd.merge_asof(x.sort_values("when"), fre.sort_values(["when", "fre_protocolo"]),
                      on="when", by="CNPJ_CIA", allow_exact_matches=False,
                      tolerance=pd.to_timedelta(730, unit="D"))
    # O FRE da Kepler precede dois desdobramentos documentados, 1:3 e 1:2.
    # Reexpressar só a evidência de escala, mantendo o total original declarado.
    x["fator_fre"] = 1.
    old = x.ISIN.eq(KEPL) & x.fre_entrega.eq("2022-04-25") & x.fre_acoes.eq(29953355)
    x.loc[old & x.dia_preco.ge("2022-05-06"), "fator_fre"] *= 3
    x.loc[old & x.dia_preco.ge("2023-04-04"), "fator_fre"] *= 2
    return scale(x.drop(columns="when"))


def scale(x):
    """Escolher entre as duas escalas CVM. Nunca usar a quantidade implícita como capital."""
    def basis(q):
        return pd.Series(np.select([q.between(.8, 1.25), q.between(800, 1250)],
                                   [1., 1000.], default=np.nan), index=x.index)
    own = basis(x["implícitas"] / x.Acoes)
    fre = basis(x.fre_acoes * x.get("fator_fre", 1.) / (x.Acoes * x.fator_acoes))
    conflict = own.notna() & fre.notna() & own.ne(fre)
    x["escala"] = own.fillna(fre).mask(conflict)
    x["origem_escala"] = np.select(
        [conflict, own.notna() & fre.notna(), own.notna(), fre.notna()],
        ["conflito", "dre_fre", "dre", "fre"], default="indeterminada")
    for protocol, (unit, count, _) in XML.items():
        applies = x.ID_DOC.eq(protocol) & x.Acoes.eq(count)
        x.loc[applies, "escala"] = {1: 1., 2: 1000.}[unit]
        x.loc[applies, "origem_escala"] = "xml"
    # Algumas DREs trazem LPA já multiplicado por mil. Não sustentar mudança
    # extrema apenas por uma coincidência aritmética (por exemplo INEP3).
    # Comparar capital na referência, antes de converter pela distribuição.
    previous, blocked = {}, []
    for idx, code, amount, unit, proof in x.sort_values("Data_Execucao")[
        ["CNPJ_CIA", "Acoes", "escala", "origem_escala"]
    ].itertuples(name=None):
        current = amount * unit
        if not np.isfinite(current) or current <= 0:
            continue
        if code in previous and not .02 < current / previous[code] < 50 and proof not in {"xml", "dre_fre"}:
            blocked.append(idx)
        else:
            previous[code] = current
    x.loc[blocked, "escala"] = np.nan
    x.loc[blocked, "origem_escala"] = "transicao_nao_conciliada"
    return x


def registers(panel):
    """Nome e setor da própria versão do FCA. Avisos especiais conhecidos até D."""
    fca = []
    warnings = defaultdict(list)
    for y in range(2021, 2027):
        with ZipFile(acoes.archive("fca", y, offline=True)[0]) as archive:
            data = acoes.read_table(archive, "fca", y, "geral", usecols=[
                "CNPJ_Companhia", "ID_Documento", "Data_Referencia", "Versao",
                "Nome_Empresarial", "Setor_Atividade",
            ])
            fca.append(data.rename(columns={
                "CNPJ_Companhia": "CNPJ_CIA", "ID_Documento": "FCA_ID_DOC",
                "Data_Referencia": "FCA_DT_REFER", "Versao": "FCA_VERSAO",
            }))
        with ZipFile(acoes.archive("ipe", y, offline=True)[0]) as archive:
            ipe = acoes.read_table(archive, "ipe", y, usecols=[
                "CNPJ_Companhia", "Assunto", "Data_Referencia", "Data_Entrega",
            ])
            mask = ipe.Assunto.str.contains(
                r"(?:dividendos?|proventos?|remuneração)\s+(?:extraordinári|especi)", case=False, na=False,
            )
            for row in ipe[mask].itertuples(index=False):
                warnings[row.CNPJ_Companhia].append((row.Data_Referencia, row.Data_Entrega))
    fca = pd.concat(fca, ignore_index=True)
    fca["FCA_VERSAO"] = pd.to_numeric(fca.FCA_VERSAO)
    enriched = panel.merge(fca, on=["CNPJ_CIA", "FCA_ID_DOC", "FCA_DT_REFER", "FCA_VERSAO"],
                           how="left", validate="m:1")
    return enriched, warnings


def documents():
    path = p.BASE / "g20.zip"
    docs, digest = p.read_archive(path)
    manifest = json.loads((p.OUTPUT / "proventos_manifesto.json").read_text(encoding="utf8"))
    if digest != manifest["hash_conteudo"]:
        raise ValueError("Revisão de proventos divergente")
    with ZipFile(path) as z:
        raw = z.read(f"g20-dados-{p.REV}/dados/proventos/codigos-antigos.json")
    if sha256(raw).hexdigest() != manifest["hash_mapa"]:
        raise ValueError("Mapa de códigos divergente")
    aliases = {r["antigo"]: r["novo"] for r in json.loads(raw)["codigos"]
               if r["tipo"] == "troca" and r["fator"] == 1}
    return docs, aliases, complementos.confirmed()


def kepler(doc):
    """CVM 977327. Recalcula as divergências com as marcas de pregão locais."""
    change = dict(tipo="DESDOBRAMENTO", dataCom="2022-05-05", aprovado="2022-05-05",
                  multiplicador=3., isin=KEPL, isinEmitido=KEPL)
    if any(e["dataCom"] == change["dataCom"] for e in doc["eventos"]):
        raise ValueError("Revisar duplicidade de evento KEPL3")
    patched = dict(doc, eventos=[*doc["eventos"], change])
    trades = pd.read_parquet(CACHE / "b3/prices.parquet",
                             filters=[("ISIN", "==", KEPL), ("Ticker", "==", "KEPL3")],
                             columns=["Data", "DISMES", "ESPECI", p.PRICE])
    days = sorted(trades.Data.dt.strftime("%Y-%m-%d").unique())
    trades["Data"] = trades.Data.dt.strftime("%Y-%m-%d")
    _, gaps = p.market_evidence(trades, dict(zip(days[1:], days)), patched, True)
    return patched, gaps


def nature(ticker, event, notices, day):
    """Só separar numericamente o especial de identificação inequívoca."""
    if ticker == "HBRE3" and event["dataCom"] == "2025-12-30":
        return "incerto"
    if event["tipo"] == "JCP":
        return "jcp"
    if ticker in ("PETR3", "PETR4"):
        value = PETRO.get(event["dataCom"])
        if value is not None:
            return "especial" if abs(event["valor"] - value) < 1e-9 else "incerto"
        if event["dataCom"] == "2024-04-25":
            return "div"
    if any(delivery < day and reference in (event["aprovado"], event["dataCom"])
           for reference, delivery in notices):
        return "incerto"
    return "div"


def income(doc, ticker, isin, notices, day, close, price):
    """Soma bruta por unidade, sem arredondar. Uma data-com conta só uma vez."""
    start, end = p.bounds(day, True)
    cash = [e for e in doc["proventos"]
            if e["tipo"] in {"DIV", "JCP"} and start <= e["dataCom"] < end]
    if any(e.get("entrega", "") >= day for e in cash):
        return np.nan, "entrega_posterior", 0, 0
    gross, check = p.stock_amount(doc, start, end, close, isin)
    if not np.isfinite(gross):
        return np.nan, check, 0, 0
    regular = []
    for event in cash:
        kind = nature(ticker, event, notices, day)
        if kind == "incerto":
            return np.nan, "natureza_incerta", 0, 0
        if kind != "especial":
            regular.append(event)
    count = len({e["dataCom"] for e in regular})
    removed = len(cash) - len(regular)
    if not regular:
        return 0., "apenas_especiais", count, removed
    amount, _ = p.stock_amount(dict(doc, proventos=regular), start, end, close, isin)
    # A parcela de dezembro juntou duas decisões. O aviso de 04/08 identifica
    # R$ 0,812622 dentro dos R$ 3,250487 agregados anunciados em 28/10.
    if ticker in ("PETR3", "PETR4") and start <= "2021-12-01" < end:
        portion = sum(e["valor"] for e in regular if e["dataCom"] == "2021-12-01")
        if not np.isclose(portion, 3.250487, rtol=0, atol=1e-9):
            return np.nan, "natureza_incerta", 0, 0
        amount -= .812622
        removed += 1
    return amount / price, "regular", count, removed


def capital_factor(doc, isin, reference, close, day):
    """Ações emitidas na data contábil convertidas à unidade de negociação."""
    mult = 1.
    if not doc or pd.isna(reference):
        return mult
    for event in doc["eventos"]:
        if not reference <= event["dataCom"] < close or event["tipo"] not in p.ADJUST:
            continue
        factor = event.get("multiplicador")
        if (event.get("isin") != isin or event.get("isinEmitido") not in (None, "", isin)
                or not event.get("aprovado") or event["aprovado"] >= day
                or not factor or factor <= 0):
            return np.nan
        mult *= factor
    return mult


def cash_flows(x, warnings):
    docs, aliases, extra = documents()
    outputs = []
    fields = ["Data_Execucao", "dia_preco", "Preço", "DT_REFER", "CNPJ_CIA", "completo",
              "motivo", "origem", "alerta"]
    for (ticker, isin, cvm), block in x.groupby(["Ticker", "ISIN", "ref"], dropna=False):
        name = ticker if ticker in docs else aliases.get(ticker, ticker)
        original = docs.get(name)
        if not p.matches(original, ticker, isin, cvm, True):
            original = None
        corrected = ticker == "KEPL3" and isin == KEPL and original is not None
        if corrected:
            original, gaps = kepler(original)
        alt, _ = lacunas.official_stock(ticker, docs, extra)
        if complementos.IDENTITY.get(ticker) != (cvm, isin):
            alt = None
        for idx, day, close, price, ref, tax, raw, status, origin, alert in block[fields].itertuples(name=None):
            doc = alt if origin else original
            factor = capital_factor(doc, isin, ref, close, day)
            amount, count, removed = np.nan, 0, 0
            source = origin or ("g20" if name == ticker else "g20_troca")
            why = status
            revised = corrected and "2022-05-05" < close and day <= "2023-05-05"
            if revised:
                source = "g20_cvm977327"
                start, _ = p.bounds(day, True)
                alert = any(start <= mark and ex <= close for mark, ex in gaps)
            if np.isfinite(raw) and doc and price > 0:
                amount, why, count, removed = income(doc, ticker, isin, warnings.get(tax, []), day, close, price)
                if why == "regular" and not removed and not revised and not np.isclose(raw, amount, atol=1e-10, rtol=0):
                    raise ValueError(f"Valor incompatível em {ticker} {day}")
                if alert and not origin:
                    amount, why = np.nan, "marca_ex_divergente"
            elif (ticker == "BRFS3" and tax == "01.838.723/0001-27"
                  and day <= "2024-01-01" and status == "sem_lancamento"):
                # Confirmação posterior de não distribuição. Nunca entra como sinal positivo.
                amount, source, why = 0., "sec_20f_2023", "zero_confirmado_ex_post"
            else:
                source = "indisponivel"
            outputs.append((idx, amount, source + "/" + why, count, removed, factor))
    return pd.DataFrame(outputs, columns=["idx", "dy", "origem_dy", "datas_com", "especiais_excluidos",
                                          "fator_acoes"]).set_index("idx")


def factors(x):
    """Valor da firma e capital investido precisam de denominador positivo."""
    value = x["Preço"] * x.Acoes * x.fator_acoes * x.escala
    debt = x.Curto + x.Longo - x.Caixa - x.Aplicacoes
    invested = x.Ativo - x.Fornecedores - x.Caixa - x.Aplicacoes
    ebit = x.Bruto + x.Vendas + x.Adm
    ev = value + debt
    conditions = [
        (x.Setor_Atividade.isna(), "fca_sem_setor"),
        (x.Setor_Atividade.str.contains(FINANCE, na=False), "financeira_sem_equivalencia"),
        (~x.Valor_Mobiliario.isin(["Ações Ordinárias", "Ações Preferenciais"]), "unit_sem_cesta"),
        (x.DT_RECEB.isna(), "sem_protocolo"),
        (x.Escopo.isna(), "versao_sem_conteudo"),
        (x.CATEG_DOC.eq("ITR") & x.Escopo.ne(x.DFP_Escopo), "escopo_incompativel"),
        (x.PL.le(0), "pl_nao_positivo"),
        (ev.le(0), "ev_nao_positivo"),
        (invested.le(0), "capital_investido_nao_positivo"),
        (x.fator_acoes.isna(), "evento_capital_incerto"),
        (x.Acoes.isna() | x.Acoes.le(0), "acoes_emitidas_ausentes"),
        (x.escala.isna(), "escala_nao_conciliada"),
        (x.PL.isna() | debt.isna() | invested.isna() | ebit.isna(), "rubrica_ausente"),
        (x.dy.isna(), "dy_indisponivel"),
    ]
    reason = np.select([v.fillna(False).to_numpy(bool) for v, _ in conditions],
                       [k for _, k in conditions], default="")
    out = pd.DataFrame({
        "id": x.CNPJ_CIA.str.replace(r"\D", "", regex=True),
        "data": x.Data_Execucao, "ticker": x.Ticker, "isin": x.ISIN,
        "nome": x.Nome_Empresarial, "setor": x.Setor_Atividade,
        "preco": x["Preço"], "liquidez": x["Volume Diário Médio (3 meses)"],
        "tamanho": value.where(x.Valor_Mobiliario.ne("Units")),
        "valor": ebit / ev.where(ev.gt(0)),
        "qualidade": ebit / invested.where(invested.gt(0)),
        "solidez": debt / x.PL.where(x.PL.gt(0)), "dy": x.dy, "motivo": reason,
        "dy_estrito": x.dy.where(x.datas_com.ge(2)), "ocorrencia_isolada": x.datas_com.eq(1),
        "origem_dy": x.origem_dy, "referencia": x.DT_REFER, "entrega": x.DT_RECEB,
        "versao": x.VERSAO.astype("Int64"), "protocolo": x.ID_DOC, "dia_preco": x.dia_preco,
        "dfp_referencia": x.DFP_DT_REFER, "dfp_entrega": x.DFP_DT_RECEB,
        "dfp_versao": x.DFP_VERSAO.astype("Int64"), "dfp_protocolo": x.DFP_ID_DOC,
        "fca_entrega": x.FCA_DT_RECEB, "fca_versao": x.FCA_VERSAO, "fca_protocolo": x.FCA_ID_DOC,
        "ebit": ebit, "ev": ev, "capital_investido": invested, "dl": debt, "pl": x.PL,
        "acoes_declaradas": x.Acoes, "fator_acoes": x.fator_acoes,
        "escala": x.escala, "origem_escala": x.origem_escala, "acoes_implicitas": x["implícitas"],
        "fre_acoes": x.fre_acoes, "fator_fre": x.fator_fre,
        "fre_entrega": x.fre_entrega, "fre_protocolo": x.fre_protocolo,
        "datas_com": x.datas_com, "especiais_excluidos": x.especiais_excluidos,
        "atualizacao_anterior": x.defasado, "cautela": x.cautela,
    })
    return out.sort_values(["data", "ticker"]).reset_index(drop=True)


def build():
    panel = pd.read_parquet(CACHE / "lacunas/acoes.parquet")
    x = panel[panel.segunda & panel.Data_Execucao.isin(DATES)].reset_index(drop=True)
    if set(x.Data_Execucao) != set(DATES) or x.duplicated(["Data_Execucao", "Ticker"]).any():
        raise ValueError("Cobertura ou chave inválida")
    for field in ["dia_preco", "DT_RECEB", "DFP_DT_RECEB", "FCA_DT_RECEB"]:
        if x[field].fillna("").ge(x.Data_Execucao).any():
            raise ValueError(f"Informação indisponível no corte em {field}")
    x, notices = registers(x)
    restore_itr(x)
    x = x.join(cash_flows(x, notices), validate="1:1")
    out = factors(shares_check(x))
    if not np.isfinite(out.loc[out.motivo.eq(""), ["valor", "qualidade", "solidez", "dy"]]).all().all():
        raise ValueError("Fatores incompletos")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-enet", action="store_true")
    if parser.parse_args().verify_enet:
        check_documents()
        return
    frame = build()
    DEST.parent.mkdir(exist_ok=True, parents=True)
    frame.to_parquet(DEST, index=False)
    print(len(frame), "linhas", frame.data.nunique(), "datas")
    print(frame.motivo.value_counts().to_string())


if __name__ == "__main__":
    main()

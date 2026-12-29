"""Painel local de FIIs antes dos filtros, quartis e score. Sem coleta ou publicação."""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import math
import re

import numpy as np
import pandas as pd

from . import complementos, fiis, lacunas, retornos, zeros_fiis

OUT = Path(".radar-cache/psyche15/fiis.parquet")
DATES = pd.date_range("2022-01-03", "2026-12-21", freq="W-MON")
KEY = fiis.KEY
ID = ["CNPJ", "ISIN"]
MONTH = [*KEY, "ISIN", "Data_Entrega"]
# Componentes com sinal da DRE financeira. Último grupo de cada linha é segregado.
GROUPS = [
    ("Resultado_Liquido_Renda_Investimento",
     ["Receita_Aluguel_Investimento", "Despesa_Manutencao_Investimento"],
     ["Receita_Venda_Investimento", "Custo_Investimento", "Ajuste_Justo_Investimento",
      "Outras_Receitas_Despesas_Investimento"]),
    ("Resultado_Liquido_TVM", ["Receita_Juros_TVM"],
     ["Resultado_Venda_TVM", "Ajuste_Justo_TVM", "Outras_Receitas_Despesas_TVM"]),
    ("Resultado_Liquido_Recurso_Liquidez", ["Receita_Juros_Aplicacao"],
     ["Resultado_Venda_Aplicacao", "Ajuste_Justo_Aplicacao", "Outras_Receitas_Despesas_Aplicacao"]),
]
TOTALS = ["Resultado_Liquido_Estoque", "Resultado_Liquido_Total", "Resultado_Liquido_Derivativos",
          "Total_Receitas_Despesas", "Resultado_Trimestral_Liquido"]
LINES = TOTALS + [name for total, inc, exc in GROUPS for name in [total, *inc, *exc]]
# A classificação é retrospectiva. Ver documentos e limites em PSYCHE_FIIS.md.
NONRECURRING = {("BRRDLICTF006", "2025-12-12"), ("BRRDLICTF006", "2026-01-15")}
UNCERTAIN = {("BRCYLDCTF005", "2026-05-18"), ("BRRDLICTF006", "2026-02-13"),
             ("BRRDLICTF006", "2026-03-27")}
NCHB = "BRNCHBCTF000"
FYTO = "BRFYTOCTF008"
OWNER = "18085673000157"
SPLIT = "2024-01-18"  # FNET 608390, ex em 19/01. Mudança de código em 17/03/25, FNET 854757.


def matches(a, b):
    """Identidade entre somas em reais, com tolerância absoluta de um centavo."""
    return (a - b).abs().le(0.010001) & np.isfinite(a) & np.isfinite(b)


def cash(d):
    """Resultado identificado diretamente ou por subtração de exclusões completas."""
    investments = d.Resultado_Liquido_Estoque + d.Resultado_Liquido_Renda_Investimento + d.Resultado_Liquido_TVM
    ok = matches(investments, d.Resultado_Liquido_Total)
    before_derivatives = investments + d.Resultado_Liquido_Recurso_Liquidez + d.Total_Receitas_Despesas
    implied = d.Resultado_Trimestral_Liquido - before_derivatives
    deriv = d.Resultado_Liquido_Derivativos
    # Não imputar derivativos. Sem linha explícita a ponte deve fechar pelos subtotais.
    ok &= matches(deriv, implied) | (deriv.isna() & matches(before_derivatives, d.Resultado_Trimestral_Liquido))
    value = d.Total_Receitas_Despesas.copy()
    direct = pd.Series(True, index=d.index)
    for total, inc, exc in GROUPS:
        left = d[inc].sum(axis=1, min_count=len(inc))
        right = d[exc].sum(axis=1, min_count=len(exc))
        # Um residual desconhecido dos dois lados não identifica o caixa recorrente.
        direct &= left.notna()
        complete = left.notna() & right.notna()
        ok &= (left.notna() | right.notna()) & (~complete | matches(d[total], left + right))
        value += left.combine_first(d[total] - right)
    return value.where(ok & np.isfinite(value)), direct & ok


def statements(sessions):
    hashes = pd.read_csv(lacunas.OUT / "fiis_arquivos.csv").set_index("arquivo").sha256
    months, quarters = [], []
    for year in range(2020, 2027):
        for period in ("mensal", "trimestral"):
            path = fiis.CACHE / f"inf_{period}_fii_{year}.zip"
            if lacunas.p.replay.digest(path) != hashes.loc[path.name]:
                raise ValueError(f"Informe divergente do inventário em {path.name}")
            if period == "mensal":
                name = "Nome_Fundo" if year == 2020 else "Nome_Fundo_Classe"
                base = fiis.read_part(path, "_geral_", MONTH + [name]).rename(columns={name: "nome"})
                cols = ["Valor_Ativo", fiis.EQUITY, "VPA"]
                parts = fiis.read_part(path, "_complemento_", KEY + cols)
                result = fiis.normalize(fiis.join_report(base, parts), cols)
                months.append(result.loc[~result.ambiguo])
            else:
                base = fiis.read_part(path, "_geral_", MONTH + ["Data_Encerramento_Trimestre"])
                parts = fiis.read_part(path, "_resultado_contabil_financeiro_", KEY +
                                       [name + "_Financeiro" for name in LINES])
                parts = parts.rename(columns=lambda x: x.removesuffix("_Financeiro"))
                result = fiis.normalize(fiis.join_report(base, parts), LINES)
                result["caixa"], result["direto"] = cash(result)
                # Pode coincidir com o encerramento civil ou o último pregão do mesmo trimestre.
                closes = pd.to_datetime(result.Data_Encerramento_Trimestre)
                trading_end = sessions[sessions.searchsorted(result.Data_Referencia, side="right") - 1]
                correct = result.Data_Referencia.eq(closes) | (
                    closes.eq(trading_end) & closes.dt.to_period("Q").eq(result.Data_Referencia.dt.to_period("Q")))
                ok = correct & result.Data_Referencia.dt.is_quarter_end & ~result.ambiguo
                result.loc[~ok, "caixa"] = np.nan
                quarters.append(result[MONTH + ["caixa", "direto"]])
    return pd.concat(months, ignore_index=True), pd.concat(quarters, ignore_index=True)


def stale(reference, previous_close, quarterly=False):
    """Só vencida se já houve sessão em ou após o prazo antes do sinal."""
    period = pd.offsets.QuarterEnd() if quarterly else pd.offsets.MonthEnd()
    due = reference + period + pd.offsets.Day(45 if quarterly else 15)
    return reference.isna() | due.le(previous_close)


def history(rows, reports):
    """Último trimestre disponível e os três anteriores, sem pular lacunas ou retificações."""
    # Uma revisão que altera o ISIN substitui a antiga no mesmo CNPJ e competência.
    r = reports.dropna(subset=KEY + ["Data_Entrega"]).sort_values(
        ["CNPJ", "Data_Referencia", "Data_Entrega", "Versao"])
    r = r.loc[r.Data_Entrega.ge(r.Data_Referencia)].copy()
    r["q"] = r.Data_Referencia.dt.to_period("Q")
    r["proxima"] = r.groupby(["CNPJ", "q"]).Data_Entrega.shift(-1)
    body = rows[ID + ["Data"]].reset_index(drop=True)
    grid = body.loc[body.index.repeat(5)].rename_axis("i").reset_index()
    grid["q"] = grid.Data.dt.to_period("Q") - np.tile(np.arange(1, 6), len(body))
    q = grid.merge(r.rename(columns={"ISIN": "declarado"}), on=["CNPJ", "q"])
    q = q.loc[(q.Data_Entrega < q.Data) & (q.proxima.isna() | q.proxima.ge(q.Data))].copy()
    q["incompativel"] = q.declarado.ne(q.ISIN).fillna(False)
    continuity = (q.CNPJ.eq("18.085.673/0001-57") & q.Data.ge("2025-03-17")
                  & q.ISIN.eq(FYTO) & q.declarado.eq(NCHB))
    q.loc[continuity, "incompativel"] = False
    q.loc[q.incompativel, "caixa"] = np.nan
    q = q.sort_values(["i", "q"], ascending=[True, False])
    q["distancia"] = q.groupby("i").q.transform("max").astype(int) - q.q.astype(int)
    q = q[q.distancia.lt(4)]
    groups = q.groupby("i")
    coverage = groups.size().reindex(body.index, fill_value=0)
    result = pd.DataFrame(index=body.index)
    result["referencia_tri"] = groups.Data_Referencia.max()
    result["entrega_tri"] = groups.Data_Entrega.max()
    result["trimestres"] = coverage
    result["trimestres_validos"] = groups.caixa.count().reindex(body.index, fill_value=0)
    result["trimestres_diretos"] = groups.direto.sum().reindex(body.index, fill_value=0)
    result["versoes_tri"] = groups.Versao.agg(lambda x: ",".join(map(str, x)))
    result["entregas_tri"] = q.Data_Entrega.dt.strftime("%Y-%m-%d").groupby(q.i).agg(",".join)
    expired = stale(result.referencia_tri, rows.Pregao.reset_index(drop=True), True)
    result["caixa_4t"] = groups.caixa.sum(min_count=4).where(~expired)
    result["motivo_tri"] = np.select(
        [coverage.eq(0), expired, coverage.ne(4), groups.incompativel.any().reindex(body.index, fill_value=False),
         result.caixa_4t.isna()],
        ["sem_trimestre", "trimestre_vencido", "trimestres_incompletos", "isin_trimestral", "caixa_nao_reconciliado"],
        default="")
    return result


def factor_between(changes, origin, close):
    """Uma data-com só altera a unidade depois do encerramento daquela sessão."""
    factor = 1.0
    for day, amount in changes.items():
        if origin <= day < close:
            if not amount or amount <= 0 or not math.isfinite(amount):
                return np.nan
            factor *= amount
    return factor


def regular(events, start, day, close, changes, ticker, isin):
    total, amort, special = 0., 0, 0
    seen = set()
    for event in events:
        com = event["dataCom"]
        if not start <= com < day:
            continue
        if event["tipo"] == "AMORT":
            amort += 1
            continue
        if ((isin, com) in NONRECURRING or event["tipo"] in {"ESPECIAL", "EXTRAORDINARIO"}
                or event.get("extraordinario") is True):
            special += 1
            continue
        value = event.get("valor")
        if (event["tipo"] != "REND" or (isin, com) in UNCERTAIN or com in seen or com > close or not value or value < 0
                or not math.isfinite(value) or (event.get("aprovado") or "") >= day
                or (event.get("dataPag") and event["dataPag"] < com)
                or (ticker == "BTWR11" and com == "2026-06-30" and day <= "2026-07-13")):
            return np.nan, len(seen), amort, special, "parcela_incerta"
        seen.add(com)
        total += value / factor_between(changes, com, close)
    if not math.isfinite(total):
        return np.nan, len(seen), amort, special, "ajuste_incerto"
    return (total if seen else np.nan), len(seen), amort, special, ("" if seen else "sem_rendimento_comprovado")


def signals(trades, calendar, changes, events):
    rights, gaps, unknown = set(), set(), set()
    known = {e["dataCom"] for e in events}
    trade_days = set(trades.Data)
    jumps = trades[lacunas.p.PRICE].pct_change(fill_method=None).abs().ge(.5)
    changed = trades.DISMES.ne(trades.DISMES.shift())
    for row in trades.loc[jumps | changed].itertuples():
        com = calendar.get(row.Data)
        if com not in trade_days:
            continue
        tag = re.search(r"\bE([A-Z]+)\b", row.ESPECI or "")
        marks = set(tag[1]) if tag else set()
        if "R" in marks and not (row.ISIN == NCHB and com == SPLIT and "B" in marks):
            rights.add(com)
            if com not in known:
                gaps.add(com)
        if (marks & set("GBX") or jumps.at[row.Index]) and com not in changes and (
                row.Ticker, row.Data) not in retornos.REVIEWED:
            unknown.add(com)
    return rights, gaps, unknown


def distributions(rows, docs, market, calendar):
    sessions = np.array(sorted(calendar), dtype="object")
    by_tax, factors = defaultdict(list), defaultdict(dict)
    for name, doc in docs.items():
        if doc["tipoAtivo"] == "fii" and doc.get("cnpj"):
            by_tax[doc["cnpj"]].append(name)
    for (isin, day), factor in retornos.capital_events(docs).items():
        factors[isin][day] = factor
    if factors[NCHB].get(SPLIT, 9.) != 9.:
        raise ValueError("Desdobramento NCHB11 divergente do FNET 608390")
    factors[NCHB][SPLIT] = 9.
    result = []
    starts = (rows.Data - pd.DateOffset(years=1)).dt.strftime("%Y-%m-%d")
    for (ticker, isin, code), block in rows.groupby(["FUNDOS", "ISIN", "ref"], sort=False):
        doc, source = lacunas.fund_link(ticker, isin, code, docs, by_tax)
        if (code == OWNER and isin == NCHB and ticker == "NCHB11" and doc
                and doc.get("isin") == FYTO and doc.get("cnpj") == OWNER):
            source = "nchb_fyto_854757"
        if doc:
            doc = complementos.fund_doc(doc, isin)
        events = doc["proventos"] if doc else []
        changes = factors[isin]
        trades = market.get_group(isin)
        trades = trades.loc[trades.Ticker.isin({ticker, ticker.removesuffix("B"), ticker + "B"})]
        trades = trades.sort_values("Data").drop_duplicates("Data", keep=False)
        rights, gaps, unknown = signals(trades, calendar, changes, events)
        cache = {}
        updated = doc.get("atualizado", "") if doc else ""
        strict_id = bool(doc and doc.get("isin") == isin and doc.get("cnpj") == code)
        owner = block.CNPJ.iat[0]
        for i, day, end, ref, price in block[["Data_Execucao", "dia_preco", "fim_pregao", fiis.PRICE]].itertuples(name=None):
            start = starts.iat[i]
            factor = factor_between(changes, str(ref.date()), end)
            amount, n, amort, special, reason = regular(events, start, day, end, changes, ticker, isin)
            late = bool(doc and updated < end)
            # A origem defasada só pode entrar na hipótese ampliada com estabilidade observável.
            stable = late and updated >= start and lacunas.closed_window(trades, sessions, updated, end, cache)
            if any(start <= d < end for d in unknown):
                reason = "capital_nao_identificado"
            elif not doc:
                reason = "sem_vinculo"
            elif trades.empty or trades.Data.iat[0] > sessions[np.searchsorted(sessions, start)]:
                reason = "historico_curto"
            elif any(start <= d < end for d in gaps):
                reason = "direito_sem_evento"
            elif late and not stable:
                reason = "eventos_defasados"
            elif not strict_id and any(start <= e["dataCom"] < day and e["tipo"] == "REND"
                                       and e["dataCom"] not in rights for e in events):
                reason = "vinculo_sem_confirmacao"
            elif not math.isfinite(price) or price <= 0:
                reason = "preco_invalido"
            # Ausência, zero documental e hipótese com data posterior são estados distintos.
            zero_id, zero_release = "", ""
            if n == 0 and reason in {"sem_vinculo", "sem_rendimento_comprovado"}:
                for ref_doc, cnpj, left, right, release, status in zeros_fiis.DOCUMENTS:
                    if owner == cnpj and left <= start and day <= right and status == "sem_distribuicao":
                        zero_id, zero_release = str(ref_doc), release
                        if release < day and not any(start <= d < end for d in rights):
                            amount, reason = 0., ""
                        break
            value = np.nan if reason else amount / price
            origin = ("g20_" + source if doc else "sem_vinculo")
            if value == 0 and zero_id:
                origin = "zero_documentado"
            if any("url" in e and start <= e["dataCom"] < day for e in events):
                origin += "_aviso"
            result.append((i, value, value if strict_id and not late else np.nan, factor, reason, origin,
                           n, amort, special, updated, late, stable, strict_id, start, zero_id, zero_release))
    return pd.DataFrame(result, columns=["i", "dy", "dy_estrito", "fator_vpa", "motivo_dy", "origem_dy",
                                         "eventos_rend", "amort_excluidas", "especiais_excluidos",
                                         "atualizacao_g20", "defasado_g20", "estavel_pos_g20",
                                         "vinculo_estrito", "inicio_dy", "documento_zero", "entrega_zero"]).set_index("i")


def build():
    rows = pd.read_parquet(lacunas.LOCAL / "fiis.parquet")
    rows = rows.loc[rows.segunda & rows.Data.isin(DATES)].reset_index(drop=True)
    if (not pd.DatetimeIndex(sorted(rows.Data.unique())).equals(DATES)
            or rows.duplicated(["Data", "FUNDOS"]).any() or rows[ID].isna().any().any()
            or not rows.Data_Execucao.eq(rows.Data.dt.strftime("%Y-%m-%d")).all()
            or rows.Data_Entrega.ge(rows.Data).any() or rows.Pregao.ge(rows.Data).any()):
        raise ValueError("Painel ou calendário divergente")
    docs, market, calendar = lacunas.read_data()
    sessions = pd.DatetimeIndex(sorted(calendar))
    if not rows.Pregao.eq(sessions[sessions.searchsorted(rows.Data) - 1]).all():
        raise ValueError("O preço de entrada não é do último pregão anterior")
    monthly, quarterly = statements(sessions)
    rows = rows.merge(monthly[MONTH + ["nome", "Valor_Ativo", fiis.EQUITY, "VPA"]],
                      how="left", on=MONTH, validate="m:1", suffixes=("", "_mensal"))
    if (not rows[fiis.EQUITY].equals(rows[fiis.EQUITY + "_mensal"])
            or not rows.VPA.equals(rows.VPA_mensal)):
        raise ValueError("PL ou VPA divergente do informe mensal usado")
    rows["fim_mes"] = rows.Data_Referencia + pd.offsets.MonthEnd()
    rows["fim_pregao"] = sessions[sessions.searchsorted(rows.fim_mes, side="right") - 1]
    hist = history(rows, quarterly)
    events = distributions(rows, docs, market, calendar)
    panel = pd.DataFrame(dict(id=rows.ref, data=rows.Data_Execucao, ticker=rows.FUNDOS, isin=rows.ISIN,
                              nome=rows.nome, setor=rows.Segmento_Atuacao, preco=rows[fiis.PRICE],
                              liquidez=rows[fiis.VOLUME], tamanho=rows[fiis.EQUITY], ativo=rows.Valor_Ativo,
                              vpa=rows.VPA, pregao=rows.dia_preco,
                              referencia=rows.Data_Referencia.dt.strftime("%Y-%m-%d"),
                              entrega=rows.Data_Entrega.dt.strftime("%Y-%m-%d"), versao=rows.Versao))
    panel = panel.join(hist, validate="1:1").join(events, validate="1:1")
    panel["valor"] = panel.preco * panel.fator_vpa / panel.vpa.where(panel.vpa.gt(0))
    panel["solidez"] = (panel.ativo - panel.tamanho) / panel.ativo.where(panel.ativo.gt(0))
    panel["qualidade"] = panel.caixa_4t / panel.tamanho.where(panel.tamanho.gt(0))
    panel["fiagro"] = panel.nome.str.contains(r"FIAGRO|CADEIAS PRODUTIVAS", case=False, na=False)
    panel["mensal_vencido"] = stale(rows.fim_mes, rows.Pregao)
    panel["motivo"] = np.select(
        [panel.fiagro, panel.mensal_vencido, panel.ativo.le(0) | panel.ativo.isna() | panel.ativo.lt(panel.tamanho),
         panel.tamanho.le(0), panel.vpa.le(0), panel.motivo_tri.ne(""), panel.motivo_dy.ne(""),
         ~np.isfinite(panel[["preco", "liquidez", "tamanho", "valor", "solidez", "qualidade", "dy"]]).all(axis=1)],
        ["fiagro", "mensal_vencido", "ativo_invalido", "pl_invalido", "vpa_invalido",
         panel.motivo_tri, panel.motivo_dy, "dados_incompletos"], default="")
    panel["referencia_tri"] = panel.referencia_tri.dt.strftime("%Y-%m-%d")
    panel["entrega_tri"] = panel.entrega_tri.dt.strftime("%Y-%m-%d")
    return panel.sort_values(["data", "ticker"]).reset_index(drop=True)


if __name__ == "__main__":
    frame = build()
    OUT.parent.mkdir(exist_ok=True, parents=True)
    frame.to_parquet(OUT, index=False)
    print(len(frame), frame.data.nunique(), frame.motivo.value_counts().to_dict())

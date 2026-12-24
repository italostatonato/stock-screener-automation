"""Complementa exclusivamente os DY nulos no experimento offline de proventos."""
from __future__ import annotations

import json
import logging
import re
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from research.radar import complementos as c, proventos as p

LOCAL = Path(".radar-cache/lacunas")
DAY = p.DATE
OUT = p.OUTPUT
FII_CNPJ = {"XPML11": ("28757546000100", "BRXPMLCTF000")}


def read_data():
    docs, digest = p.read_archive(p.BASE / "g20.zip")
    manifest = json.loads((OUT / "proventos_manifesto.json").read_text(encoding="utf8"))
    if digest != manifest["hash_conteudo"]:
        raise ValueError("Revisão G20 diferente do piloto")
    q = pd.read_parquet(p.fiis.B3 / "prices.parquet",
                        columns=["Data", "Ticker", "ISIN", "ESPECI", "DISMES", p.PRICE])
    q["Data"] = q.Data.dt.strftime("%Y-%m-%d")
    calendar = sorted(q.Data.unique())
    return docs, q.groupby("ISIN", sort=False), dict(zip(calendar[1:], calendar))


def official_stock(t, docs, extra):
    if t == "CRFB3":
        return c.crfb(docs[t]), "parcelas_creditos"
    if t in {"BKBR3", "ODPV3"}:
        return docs[{"BKBR3": "ZAMP3", "ODPV3": "SAUD3"}[t]], "troca_codigo"
    if t == "PETZ3":
        if not any(e.get("isin") == c.IDENTITY[t][1] and e["tipo"] == "INCORPORACAO"
                   for e in docs[t]["eventos"]):
            raise ValueError("ISIN de PETZ3 não confirmado")
        return docs[t], "isin_historico"
    events = [dict(dataCom=day, dataPag=paid, tipo="DIV", valor=value, aprovado=approved, url=url)
              for code, day, paid, value, approved, url in c.CASH if code == t]
    events += [e for e in extra if e["ticker"] == t]
    if not events:
        return None, ""
    return dict(ticker=t, proventos=events, eventos=[]), "documentos"


def stock_indications(trades, calendar):
    block = trades.sort_values("Data").drop_duplicates("Data", keep=False)
    rights, issues = set(), set()
    dates = set(block.Data)
    for row in block[block.DISMES.ne(block.DISMES.shift())].itertuples():
        com = calendar.get(row.Data)
        if com not in dates:
            continue
        tag = re.search(r"\bE([A-Z]+)\b", row.ESPECI or "")
        if not tag:
            continue
        for mark, kind in (("D", "DIV"), ("J", "JCP")):
            if mark in tag[1]:
                rights.add((com, kind, row.Data))
        if set(tag[1]) & set("BGC"):
            issues.add(com)
    return rights, issues


def closed_window(trades, all_sessions, start, ref, cache):
    """DISMES estável do primeiro ao último pregão disponível, sem saltos."""
    i = np.searchsorted(all_sessions, start)
    j = np.searchsorted(all_sessions, ref)
    # Não observa o eventual ex posterior à última sessão. Apenas indício negativo.
    dates = all_sessions[i:j + 1]
    if len(dates) < 2:
        return False
    if "dist" not in cache:
        block = trades.drop_duplicates("Data", keep=False)
        cache["dist"] = block.set_index("Data").DISMES.reindex(all_sessions).to_numpy()
    x = cache["dist"][i:j + 1]
    return pd.notna(x[0]) and (x == x[0]).all()


def stocks(panel, docs, market, calendar, extra):
    sessions = np.array(sorted(calendar), dtype="object")
    rows = []
    for (ticker, isin, code), block in panel[panel.bruto.isna()].groupby(["Ticker", "ISIN", "ref"]):
        prices = market.get_group(isin)
        prices = prices[prices.Ticker.eq(ticker)]
        rights, issues = stock_indications(prices, calendar)
        doc, source = official_stock(ticker, docs, extra)
        if c.IDENTITY.get(ticker) != (code, isin):
            doc = None
        if doc and source == "troca_codigo" and not p.matches(doc, ticker, isin, code, True):
            raise ValueError(ticker)
        cache = {}
        for i, day, close, price in block[[DAY, "dia_preco", "Preço"]].itertuples(name=None):
            start, end = p.bounds(day, True)
            marks = {(com, kind) for com, kind, ex in rights if com >= start and ex <= close}
            stable = not marks and closed_window(prices, sessions, start, close, cache)
            value, cause = np.nan, ""
            if doc:
                events = {(e["dataCom"], e["tipo"]) for e in doc["proventos"]
                          if start <= e["dataCom"] < end and e["tipo"] in {"DIV", "JCP"}}
                # Ao completar uma série, exigir coincidência nas duas direções.
                if events != marks:
                    cause = "divergencia_marcas"
                elif any(e.get("entrega", "") >= end for e in doc["proventos"]
                         if start <= e["dataCom"] < end):
                    cause = "entrega_posterior"
                elif any(start <= d < close for d in issues):
                    cause = "capital"
                else:
                    amount, cause = p.stock_amount(doc, start, end, close, isin)
                    if pd.notna(amount) and price > 0:
                        value = amount / price
            stale = bool(doc and "atualizado" in doc and doc["atualizado"] < (
                date.fromisoformat(end) - timedelta(days=1)).isoformat())
            rows.append(dict(i=i, novo=value, origem=source if pd.notna(value) else "",
                             cautela=stale or source == "isin_historico",
                             sinal_ex=len(marks), dismes_estavel=stable, bloqueio=cause))
    return pd.DataFrame(rows, columns=["i", "novo", "origem", "cautela", "sinal_ex",
                                       "dismes_estavel", "bloqueio"]).set_index("i")


def fund_link(t, isin, cnpj, docs, by_tax):
    """O vínculo de um ticker anterior nunca substitui o ISIN da cota no preço."""
    if not cnpj:
        return None, ""
    name = t[:-1] if t.endswith("11B") and t not in docs else t
    doc = docs.get(name)
    if doc:
        if doc["tipoAtivo"] not in {"fii", "fiagro", "fiinfra"}:
            return None, ""
        if p.matches(doc, t, isin, cnpj, False):
            return doc, "mesmo_fundo"
        if doc.get("isin") == isin and (not doc.get("cnpj") or FII_CNPJ.get(t) == (cnpj, isin)):
            return doc, "isin_confirmado"
        return None, ""
    codes = by_tax.get(cnpj, [])
    if len(codes) != 1 or not t.endswith(("11", "11B")) or not isin.startswith("BR" + t[:4] + "CTF"):
        return None, ""
    return docs[codes[0]], "cnpj_historico"


def funds(panel, docs, market, calendar):
    by_tax = {}
    for name, d in docs.items():
        if d["tipoAtivo"] == "fii" and d.get("cnpj"):
            by_tax.setdefault(d["cnpj"], []).append(name)
    rows = []
    for (ticker, isin, code), block in panel[panel.bruto.isna()].groupby(["FUNDOS", "ISIN", "ref"]):
        doc, source = fund_link(ticker, isin, code, docs, by_tax)
        if not doc:
            continue
        doc = c.fund_doc(doc, isin)
        # Preço sempre da cota histórica exata, sem transportar o sucessor para trás.
        trades = market.get_group(isin)
        trades = trades[trades.Ticker.isin({ticker, ticker.removesuffix("B"), ticker + "B"})]
        if trades.Data.duplicated().any():
            continue
        prices, gaps = p.market_evidence(trades, calendar, doc, False)
        rights = set()
        sub = trades.sort_values("Data")
        for row in sub[sub.DISMES.ne(sub.DISMES.shift())].itertuples():
            last = calendar.get(row.Data)
            if last in prices and re.search(r"\bE[A-Z]*R", row.ESPECI or ""):
                rights.add((last, row.Data))
        memo = {}
        for i, day, close in block[[DAY, "dia_preco"]].itertuples(name=None):
            start, end = p.bounds(day, False)
            key = day if ticker in {"BTWR11", "VRTA11"} else end
            if key not in memo:
                memo[key] = p.fund_mean(doc, start, end, prices, day)
            value, cause = memo[key]
            if pd.isna(value):
                continue
            events = [e for e in doc["proventos"] if e["tipo"] == "REND" and start <= e["dataCom"] < end]
            ex_com = {com for com, ex in rights if start <= com < end and ex <= close}
            com_dates = {e["dataCom"] for e in events}
            # Uma associação só pelo cadastro histórico requer confirmação de cada direito.
            alerted = any(start <= com < end and ex <= close for com, ex in gaps)
            if source == "cnpj_historico" and (com_dates != ex_com or alerted):
                continue
            if source == "mesmo_fundo":
                source_label = "aviso" if any("url" in e for e in events) else "vinculo_11B"
            else:
                source_label = source
            stale = doc["atualizado"] < (date.fromisoformat(end) - timedelta(days=1)).isoformat()
            rows.append(dict(i=i, novo=value, origem=source_label, sinal_ex=len(ex_com),
                             cautela=alerted or stale or (not doc.get("isin") and com_dates != ex_com),
                             alerta_novo=alerted, cod_fonte=doc["ticker"]))
    return pd.DataFrame(rows, columns=["i", "novo", "origem", "sinal_ex", "cautela",
                                       "alerta_novo", "cod_fonte"]).set_index("i")


def read_panel(cls, docs, market, calendar):
    main = pd.read_parquet(p.BASE / f"{cls}.parquet")
    if cls == "fiis":
        earlier = pd.read_parquet(p.disp.OUT / "fiis.parquet")
        earlier = earlier[earlier[DAY].lt(p.START[cls])].copy()
        first = p.evaluate(earlier.assign(segunda=True), cls, docs, market, calendar, {})
        main = pd.concat([first, main], ignore_index=True)
    return main.reset_index(drop=True)


def build(extra):
    LOCAL.mkdir(exist_ok=True, parents=True)
    docs, market, calendar = read_data()
    for cls in p.START:
        panel = read_panel(cls, docs, market, calendar)
        stat = stocks(panel, docs, market, calendar, extra) if cls == "acoes" else funds(panel, docs, market, calendar)
        trial = panel.join(stat, validate="1:1")
        if (trial.bruto.notna() & trial.novo.notna()).any():
            raise ValueError("Tentativa de substituir DY existente")
        trial["demais_pisos"] = p.without_yield(trial, cls, p.load_config())
        trial["completo"] = trial.bruto.fillna(trial.novo)
        trial["sensibilidade"] = trial.restrito.fillna(trial.novo.where(trial.cautela.eq(False)))
        trial.to_parquet(LOCAL / f"{cls}.parquet", index=False)
        print(cls, trial[trial.segunda & trial.demais_pisos].origem.value_counts().to_dict(), flush=True)


def diagnostics(cls, frame):
    """Separar informação em dinheiro, indícios de direito e completude do DY."""
    from research.radar import caixa_cvm
    k = p.ID[cls]
    missing = frame[frame.segunda & frame.bruto.isna() & frame[DAY].ge(p.START[cls])].copy()
    if cls == "acoes":
        missing["caixa"], docs = caixa_cvm.evidence(missing, p.bounds)
        docs.to_csv(OUT / "lacunas_dfc.csv", index=False)
        missing["diagnostico"] = np.select(
            [missing.novo.notna(), missing.sinal_ex.gt(0), missing.caixa.eq("credito_fre"),
             missing.caixa.eq("conflito"), missing.caixa.eq("zero_sec"), missing.caixa.eq("dfc_zero"),
             missing.dismes_estavel.eq(True)],
            ["recuperado", "direito_ex_sem_dy", "credito_fre_sem_dy", "conflito",
             "sem_pagamento_sec", "caixa_dfc_zero", "sem_mudanca_distribuicao"], default="inconclusivo")
    else:
        cvm = pd.read_parquet(LOCAL / "cvm_fii.parquet")
        keys = [DAY, k, "ISIN"]
        cols = ["classificacao_cvm", "meses_zero", "meses_positivo", "meses_rend"]
        missing = missing.merge(cvm[keys + cols], on=keys, how="left", validate="1:1")
        if missing.classificacao_cvm.isna().any():
            raise ValueError("Fundo sem diagnóstico da CVM")
        missing["caixa"] = missing.classificacao_cvm
        missing["diagnostico"] = np.select(
            [missing.novo.notna(), missing.meses_rend.eq(12).fillna(False).astype(bool),
             missing.meses_positivo.gt(0), missing.meses_zero.eq(12),
             missing.meses_rend.gt(0).fillna(False).astype(bool)],
            ["recuperado", "rendimento_sem_dy", "positivo_cvm_na_lacuna", "doze_zeros_cvm",
             "rendimento_parcial"], default="inconclusivo")
    if not missing.groupby([DAY, k]).size().eq(1).all():
        raise ValueError("Diagnóstico duplicado")
    fields = [DAY, k, "ISIN", "motivo", "demais_pisos", "origem", "diagnostico", "caixa"]
    report = missing[fields].fillna("").rename(columns={k: "ticker"}).sort_values(["ticker", "ISIN", DAY])
    report.to_parquet(LOCAL / f"faltantes_{cls}.parquet", index=False)
    report.groupby(["ticker", "ISIN", "demais_pisos", "diagnostico"]).size().unstack(
        fill_value=0).to_csv(OUT / f"lacunas_cobertura_{cls}.csv")
    # Compactação exata de semanas consecutivas. Nenhum preço ou fluxo individual exportado.
    keep = report[report.demais_pisos].copy()
    group = ["ticker", "ISIN", "motivo", "origem", "diagnostico", "caixa"]
    breaks = keep[group].ne(keep[group].shift()).any(axis=1) | pd.to_datetime(
        keep[DAY]).diff().dt.days.ne(7)
    ranges = keep.groupby(breaks.cumsum()).agg({**{c: "first" for c in group}, DAY: ["min", "max", "size"]})
    ranges.columns = [*group, "inicio", "fim", "semanas"]
    if ranges.semanas.sum() != len(keep):
        raise ValueError("Perda na compactação de diagnósticos")
    ranges.to_csv(OUT / f"lacunas_ativos_{cls}.csv", index=False)
    summary = report.groupby(["demais_pisos", "diagnostico", "caixa"]).agg(
        pares=(DAY, "size"), tickers=("ticker", "nunique"), primeira=(DAY, "min"), ultima=(DAY, "max"))
    summary.to_csv(OUT / f"lacunas_resumo_{cls}.csv")
    print(cls, keep.diagnostico.value_counts().to_dict(), flush=True)


def rerank(cls, frame, cfg):
    rows, selected = [], []
    key = p.ID[cls]
    for day, block in frame[frame.segunda].groupby(DAY):
        block = block.reset_index(drop=True)
        ok = block.demais_pisos
        changed = block.novo.notna()
        entry = dict(data=day, universo=len(block), outros_pisos=ok.sum(),
                     recuperados=changed.sum(), recuperados_pisos=(changed & ok).sum(),
                     dy_antes=block.bruto.count(), dy_depois=block.completo.count(),
                     dy_pisos_antes=block.loc[ok, "bruto"].count(),
                     dy_pisos_depois=block.loc[ok, "completo"].count())
        safe = block.sensibilidade
        entry["dy_sensibilidade_pisos"] = safe[ok].count()
        entry["top_sensibilidade"] = (len(p.rank(block.assign(**{p.Y[cls]: safe}), cls, cfg)[0])
                                      if safe.notna().any() else 0)
        if not block.completo.notna().any():
            rows.append(dict(entry, elegiveis=0, top=0, novos_no_top=0))
            continue
        data = block.assign(**{p.Y[cls]: block.completo})
        top, _, passed = p.rank(data, cls, cfg)
        recovered = set(block.loc[changed, key])
        rows.append(dict(entry, elegiveis=len(passed), top=len(top),
                         corte=top.Score.iloc[19] if len(top) >= 20 else None,
                         novos_no_top=top[key].isin(recovered).sum()))
        if len(top):
            selected.append(top[[DAY, key, "ISIN", "Score", p.Y[cls]]].assign(
                posicao=range(1, len(top) + 1), simulacao_retrospectiva=True))
    pd.concat(selected, ignore_index=True).to_parquet(LOCAL / f"top_{cls}.parquet", index=False)
    table = pd.DataFrame(rows)
    # O primeiro corte de FIIs ainda não tem instrumentos disponíveis.
    start = p.disp.DATES[0] if cls == "fiis" else p.START[cls]
    days = p.disp.DATES[p.disp.DATES >= start]
    table = table.set_index("data").reindex(days, fill_value=0).rename_axis("data").reset_index()
    table.loc[table.top.lt(20), "corte"] = np.nan
    table.to_csv(OUT / f"lacunas_semanas_{cls}.csv", index=False, float_format="%.9g")
    # Mesmas datas e cenários da etapa anterior. A alteração é só o complemento dos nulos.
    after = pd.DataFrame(p.parity(frame.assign(bruto=frame.completo, **{p.Y[cls]: frame.completo}), cls, cfg))
    before = pd.read_csv(OUT / f"proventos_paridade_{cls}.csv")
    idx = ["data", "cenario"]
    if not after[idx].equals(before[idx]) or (after.pares_dy < before.pares_dy).any():
        raise ValueError("Mudança de datas ou de universo de controle")
    after.to_csv(OUT / f"lacunas_paridade_{cls}.csv", index=False, float_format="%.9g")
    print(cls, table[table.top.eq(20)].data.min(), table.top.eq(20).sum(), flush=True)


def main():
    logging.getLogger("src.filters").setLevel(logging.ERROR)
    build(c.confirmed())
    for cls in p.START:
        frame = pd.read_parquet(LOCAL / f"{cls}.parquet")
        diagnostics(cls, frame)
        rerank(cls, frame, p.load_config())


if __name__ == "__main__":
    main()

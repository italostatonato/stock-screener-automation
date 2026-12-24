"""Auditoria retrospectiva de DY, local e isolada. Nunca alimenta o site."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import date, timedelta
from functools import lru_cache
import hashlib
import json
import logging
from pathlib import Path
import re
from zipfile import ZipFile

import numpy as np
import pandas as pd
import requests

from research.radar import disponibilidade as disp, fiis, replay
from research.radar.replay import DATE, DY, ID, LIQ, PRICE, VOL, rank
from src.config import load_config
from src.filters import _company_key

BASE = Path(".radar-cache/proventos")
OUTPUT = Path("research/radar/resultados")
REV = "3cc81410b036e1f8ae5420eecf5521eedbd767a4"
COIR = "1dbc267affb1e693a290d351fd3441872bbc60d3"
ZIP = "https://codeload.github.com/iorb07-ica/g20-dados/zip/" + REV
HISTORY = f"https://raw.githubusercontent.com/MarceloPCF/COIR/{COIR}/data/"
START = {"acoes": "2020-05-18", "fiis": "2018-02-19"}
Y = {"acoes": DY, "fiis": fiis.YIELD}
KIND = {"3": "ON", "4": "PN", "5": "PNA", "6": "PNB", "7": "PNC", "8": "PND", "11": "UNT"}
ADJUST = {"GRUPAMENTO", "DESDOBRAMENTO", "BONIFICACAO"}
NULL = float("nan")
# Avisos primários individuais, transcritos na base histórica da cota.
# Chave do documento, ISIN, último dia com, pagamento, R$ por cota.
NOTICES = {
    "HGLG11": [(9811, "BRHGLGCTF004", "2017-02-24", "2017-03-14", 8.70)],
    "HGRE11": [(9810, "BRHGRECTF006", "2017-02-24", "2017-03-14", 10.10)],
    "HGCR11": [(9816, "BRHGCRCTF000", "2017-02-24", "2017-03-14", 9.00)],
    "HGBS11": [(9809, "BRHGBSCTF000", "2017-02-24", "2017-03-14", 13.80)],
    "JSRE11": [(9765, "BRJSRECTF007", "2017-02-24", "2017-03-21", 0.83)],
    "VRTA11": [(9823, "BRVRTACTF008", "2017-02-24", "2017-03-15", 1.029890)],
    "FIGS11": [(9824, "BRFIGSCTF009", "2017-02-24", "2017-03-14", 0.833333333333333)],
    "PQDP11": [(9750, "BRPQDPCTF004", "2017-02-24", "2017-03-20", 9.878857290)],
    "CPTS11": [(9726, "BRCPTSCTF004", "2017-02-24", "2017-03-14", 1.05)],
    "MXRF11": [(9746, "BRMXRFCTF008", "2017-02-24", "2017-03-14", 0.80),
               (10938, "BRMXRFCTF008", "2017-03-31", "2017-04-17", 0.90)],
}


def supplement(doc, isin):
    extra = []
    for ref, expected, day, paid, amount in NOTICES.get(doc["ticker"], []):
        if expected != isin:
            continue
        if any(e["dataCom"] == day and e["tipo"] == "REND" for e in doc["proventos"]):
            raise ValueError("Há um lançamento para o dia do aviso complementar")
        extra.append(dict(dataCom=day, dataPag=paid, valor=amount, tipo="REND", id_fnet=ref))
    return {**doc, "proventos": doc["proventos"] + extra}


def fetch():
    """Somente instantâneos públicos fixados no GitHub. Sem executar código externo."""
    BASE.mkdir(parents=True, exist_ok=True)
    for filename, url in [("g20.zip", ZIP), ("proventos_historico_b3.csv", HISTORY + "proventos_historico_b3.csv"),
                          ("proventos_b3.csv", HISTORY + "proventos_b3.csv")]:
        target = BASE / filename
        if target.exists():
            continue
        response = requests.get(url, timeout=(10, 90))
        response.raise_for_status()
        temp = target.with_suffix(".part")
        temp.write_bytes(response.content)
        temp.replace(target)


def read_archive(path):
    docs = {}
    sha = hashlib.sha256()
    with ZipFile(path) as z:
        for info in sorted(z.infolist(), key=lambda x: x.filename):
            name = info.filename
            if not name.startswith(f"g20-dados-{REV}/dados/proventos/br/") or not name.endswith(".json"):
                continue
            if info.file_size > 5_000_000:
                raise ValueError(name)
            raw = z.read(info)
            obj = json.loads(raw)
            if not isinstance(obj, dict) or "ticker" not in obj:
                continue
            key = obj["ticker"]
            if Path(name).stem != key or key in docs:
                raise ValueError(name)
            docs[key] = obj
            sha.update(name.encode() + b"\0" + raw)
    if not docs:
        raise ValueError("Arquivo vazio ou revisão inesperada")
    return docs, sha.hexdigest()


def inventory(docs):
    out = {}
    for kind in sorted({d["tipoAtivo"] for d in docs.values()}):
        group = [d for d in docs.values() if d["tipoAtivo"] == kind]
        cash = [e for doc in group for e in doc["proventos"]]
        out[kind] = dict(arquivos=len(group), sem_lancamentos=sum(not d["proventos"] for d in group),
                         eventos=len(cash), tipos=Counter(e["tipo"] for e in cash),
                         fontes=Counter(e["fonte"] for e in cash),
                         sem_aprovacao=sum(not e.get("aprovado") for e in cash),
                         sem_pagamento=sum(not e.get("dataPag") for e in cash),
                         capital=Counter(e["tipo"] for doc in group for e in doc["eventos"]),
                         avisos_falhos=sum(d.get("avisosFalhos", 0) for d in group),
                         avisos_ignorados=sum(d.get("avisosIgnorados", 0) for d in group))
    return out


def audit_coir(docs):
    """JCP por emissor, classe e dia. Soma parcelas, não substitui a série."""
    x = pd.read_csv(BASE / "proventos_historico_b3.csv")
    recent = pd.read_csv(BASE / "proventos_b3.csv")
    rows = [(t[:4], d["classe"], e["dataCom"], e["valor"])
            for t, d in docs.items() if d["tipoAtivo"] == "acao"
            for e in d["proventos"] if e["tipo"] == "JCP"]
    idx = ["emissor", "classe", "data_com"]
    y = pd.DataFrame(rows, columns=idx + ["valor"])
    a = x[x.tipo.eq("JRS CAP PROPRIO") & x.data_com.ge("2019-05-18")].groupby(idx).valor.sum()
    b = y.groupby(idx).valor.sum().reindex(a.index)
    return dict(historico=x.tipo.value_counts().to_dict(), recente=recent.tipo.value_counts().to_dict(),
                grupos=len(a), pares=int(b.count()), iguais=int((a - b).abs().le(1e-6).sum()))


@lru_cache(None)
def bounds(day, stocks):
    end = pd.Timestamp(day)
    if not stocks:
        end = end.replace(day=1)
    return (end - pd.DateOffset(years=1)).strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")


def matches(doc, key, isin, code, stocks):
    if not doc or not code:
        return False
    if stocks:
        return (doc["tipoAtivo"] == "acao" and code == str(doc["codigoCVM"]).lstrip("0")
                and KIND.get(key[4:]) == doc["classe"])
    return (doc["tipoAtivo"] in {"fii", "fiagro", "fiinfra"}
            and doc.get("cnpj") == code and (not doc.get("isin") or doc["isin"] == isin))


def stock_amount(doc, start, end, close, isin):
    """R$ por ação na base de close. Datas-com inclusivas à esquerda."""
    cash = [e for e in doc["proventos"] if e["tipo"] in {"DIV", "JCP"}
            and start <= e["dataCom"] < end]
    if not cash:
        return NULL, "sem_lancamento"
    seen = set()
    amount = 0.
    for event in cash:
        day = event["dataCom"]
        fingerprint = (day, event["tipo"], event["valor"], event.get("dataPag"), event.get("parcela"))
        if (fingerprint in seen or not event.get("aprovado") or event["aprovado"] >= end
                or (event.get("dataPag") and event["dataPag"] < day)
                or day > close or event["valor"] <= 0 or event.get("lote", 1) != 1):
            return NULL, "parcela_incerta"
        seen.add(fingerprint)
        value = event["valor"]
        for change in doc["eventos"]:
            if not day <= change["dataCom"] < close:
                continue
            factor = change.get("multiplicador")
            if (change["tipo"] not in ADJUST or not factor or factor <= 0
                    or change.get("isin") != isin or change.get("isinEmitido") not in (None, "", isin)
                    or not change.get("aprovado") or change["aprovado"] >= end):
                return NULL, "capital_incerto"
            value /= factor
        amount += value
    return amount, "soma"


def fund_mean(doc, start, end, prices, signal, compound=False):
    """Média de doze razões mensais sobre o preço do último dia com de cada evento."""
    months = defaultdict(float)
    seen = set()
    for e in doc["proventos"]:
        day = e["dataCom"]
        if e["tipo"] != "REND" or not start <= day < end:
            continue
        if day not in prices or not prices[day] > 0:
            return NULL, "sem_cotacao_com"
        key = (day, e["valor"], e.get("dataPag"))
        if (key in seen or e["valor"] <= 0 or (e.get("aprovado") or "") >= end
                or (e.get("dataPag") and e["dataPag"] < day)):
            return NULL, "parcela_incerta"
        seen.add(key)
        amount = e["valor"]
        # Duas retificações documentadas. Publicidade intradiária não presumida.
        if doc["ticker"] == "VRTA11" and day == "2019-06-28" and signal <= "2019-07-04":
            amount = 0.97  # FNET 52924
        if doc["ticker"] == "BTWR11" and day == "2026-06-30" and signal <= "2026-07-13":
            return NULL, "parcela_incerta"  # FNET 1245864, valor anterior desconhecido
        months[day[:7]] += amount / prices[day]
    if len(months) != 12:
        return NULL, "menos_de_12_meses"
    if compound:
        return (np.prod([1 + r for r in months.values()]) - 1) / 12, "composicao"
    return sum(months.values()) / 12, "media"


def market_evidence(data, sessions, doc, stocks):
    """Mudança de DISMES com marca ex no pregão seguinte, sem pular pregões."""
    block = data.sort_values("Data")
    if block.Data.duplicated().any():
        raise ValueError("Pregão ambíguo")
    prices = dict(zip(block.Data, block[PRICE]))
    changes = block.DISMES.ne(block.DISMES.shift())
    dates = defaultdict(set)
    for e in doc["proventos"]:
        dates[e["dataCom"]].add(e["tipo"])
    split_dates = {x["dataCom"] for x in doc["eventos"] if x["tipo"] in ADJUST}
    missing = []
    for row in block[changes].itertuples():
        last = sessions.get(row.Data)
        if last not in prices:
            continue
        tag = re.search(r"\bE([A-Z]+)\b", row.ESPECI or "")
        if not tag:
            continue
        marks = set(tag.group(1))
        need = ({k for c, k in (("D", "DIV"), ("J", "JCP")) if c in marks}
                if stocks else ({"REND"} if "R" in marks else set()))
        if not need.issubset(dates[last]) or (marks & {"G", "B"} and last not in split_dates):
            missing.append((last, row.Data))
    return prices, missing


def missing_stocks(panel, market, sessions, cfg):
    """Busca uma evidência independente de direito nas ações que ficaram sem DY."""
    rows = []
    frame = panel[panel.segunda & without_yield(panel, "acoes", cfg)].copy()
    frame["empresa_radar"] = frame.apply(_company_key, axis=1)
    frame["marca"] = False
    for (ticker, isin), group in frame[frame.bruto.isna()].groupby(["Ação", "ISIN"]):
        prices = market.get_group(isin)
        prices = prices[prices.Ticker.eq(ticker)].sort_values("Data")
        changed = prices.DISMES.ne(prices.DISMES.shift()) & prices.DISMES.shift().notna()
        observed = prices[changed & prices.ESPECI.str.contains(r"\bE[A-Z]*[JD]", na=False)]
        quotes = set(prices.Data)
        pairs = [(sessions[ex], ex) for ex in observed.Data if sessions.get(ex) in quotes]
        for idx, day, ref in group[[DATE, "dia_preco"]].itertuples(name=None):
            start, _ = bounds(day, True)
            frame.loc[idx, "marca"] = any(com >= start and ex <= ref for com, ex in pairs)
    for day, data in frame.groupby(DATE):
        missing = data[data.bruto.isna()]
        passes = data.bruto.gt(cfg["filters"]["acoes"]["dy_min"])
        companies = set(data.loc[passes, "empresa_radar"])
        potential = set(missing.loc[missing.marca, "empresa_radar"]) - companies
        rows.append(dict(data=day, papeis=len(data), sem_dy=len(missing),
                         sem_dy_com_indicio=missing.marca.sum(), empresas_aprovadas=len(companies),
                         empresas_adicionais_com_indicio=len(potential),
                         faltariam_se_todas_passassem=max(0, 20 - len(companies) - len(potential))))
    pd.DataFrame(rows).to_csv(OUTPUT / "proventos_indicios_acoes.csv", index=False)


def evaluate(panel, cls, docs, market, sessions, aliases, combine=True, compound=False):
    stocks = cls == "acoes"
    key, close = ("Ação", "Data") if stocks else ("FUNDOS", "Pregao")
    panel = panel.copy().reset_index(drop=True)
    panel["ref"] = (panel.CD_CVM.fillna("").str.lstrip("0") if stocks
                    else panel.CNPJ.fillna("").str.replace(r"\D", "", regex=True))
    panel["dia_preco"] = panel[close].dt.strftime("%Y-%m-%d")
    if not panel.dia_preco.lt(panel[DATE]).all() or panel.duplicated([DATE, key]).any():
        raise ValueError("Conflito na base de negociação")
    info = []
    for (ticker, isin, code), block in panel.groupby([key, "ISIN", "ref"], sort=False, dropna=False):
        # O ticker histórico permanece na base. Só cruzar uma troca documentada
        # após confirmar emissor e classe. Fundos com 11B exigem mesmo ISIN.
        name = ticker
        if combine and name not in docs:
            if stocks and ticker in aliases:
                name = aliases[ticker]
            elif (not stocks and ticker.endswith("11B")
                  and docs.get(ticker[:-1], {}).get("isin") == isin):
                name = ticker[:-1]
        doc = docs.get(name)
        linked = matches(doc, ticker, isin, code, stocks)
        if linked:
            trades = market.get_group(isin)
            if stocks or not combine:
                trades = trades[trades.Ticker.eq(ticker)]
            else:
                doc = supplement(doc, isin)
                trades = trades[trades.Ticker.isin((name, name + "B"))]
            prices, gaps = market_evidence(trades, sessions, doc, stocks)
        memo = {}
        for idx, day, ref in block[[DATE, "dia_preco"]].itertuples(name=None):
            if not linked:
                info.append((idx, False, NULL, "identidade" if doc else "sem_arquivo", False, False))
                continue
            start, end = bounds(day, stocks)
            if stocks:
                value, reason = stock_amount(doc, start, end, ref, isin)
                value /= prices[ref]
            else:
                cache_key = (end, day if name in {"VRTA11", "BTWR11"} else None)
                if cache_key not in memo:
                    memo[cache_key] = fund_mean(doc, start, end, prices, day, compound)
                value, reason = memo[cache_key]
            gap = any(start <= d < end and ex <= ref for d, ex in gaps)
            stale = doc["atualizado"] < (date.fromisoformat(end) - timedelta(days=1)).isoformat()
            info.append((idx, True, value, reason, gap, stale))
    diagnostics = pd.DataFrame(info, columns=["i", "vinculo", "bruto", "motivo", "alerta", "defasado"])
    panel = panel.join(diagnostics.set_index("i"), validate="1:1")
    panel["restrito"] = panel.bruto.mask(panel.alerta | panel.defasado)
    # Códigos e valores retrospectivos. Nunca convertidos em histórico observado.
    panel["natureza_dy"] = "EXPERIMENTO_REVISTO_SEM_VINTAGES"
    return panel


def prepare():
    docs, digest = read_archive(BASE / "g20.zip")
    if digest != "f60f1f6d572dc44e46630ee9155264cbbb923e1839e850ed3a8c0d4d4d77332e":
        raise ValueError("A revisão do conjunto de proventos divergiu")
    manifest = dict(versao=REV, hash_conteudo=digest, zip=ZIP, coir=COIR, publicavel=False,
                    natureza="SIMULACAO_RETROSPECTIVA", inventario=inventory(docs),
                    auditoria_jcp=audit_coir(docs))
    inputs = [BASE / "proventos_historico_b3.csv", BASE / "proventos_b3.csv",
              fiis.B3 / "prices.parquet", fiis.B3 / "painel.parquet",
              fiis.CACHE / "painel.parquet", replay.CACHE / "acoes/candidatos.parquet",
              disp.OUT / "acoes.parquet", disp.OUT / "fiis.parquet",
              Path("src/scorer.py"), Path("src/filters.py"), Path("config.yaml")]
    manifest["sha256"] = {p.resolve().relative_to(Path.cwd()).as_posix(): replay.digest(p)
                          for p in inputs}
    support = replay.candidates()
    b3 = pd.read_parquet(fiis.B3 / "painel.parquet", columns=[DATE, "Ticker", "Data", "ISIN"])
    prices = pd.read_parquet(fiis.B3 / "prices.parquet",
                             columns=["Data", "Ticker", "ISIN", "DISMES", "ESPECI", PRICE])
    prices["Data"] = prices.Data.dt.strftime("%Y-%m-%d")
    calendar = sorted(prices.Data.unique())
    sessions = dict(zip(calendar[1:], calendar))
    with ZipFile(BASE / "g20.zip") as archive:
        index = archive.read(f"g20-dados-{REV}/dados/proventos/codigos-antigos.json")
    manifest["hash_mapa"] = hashlib.sha256(index).hexdigest()
    aliases = {item["antigo"]: item["novo"] for item in json.loads(index)["codigos"]
               if item["tipo"] == "troca" and item["fator"] == 1}
    market = prices.groupby("ISIN", sort=False)
    manifest["primeira_semana"] = {}
    cfg = load_config()
    for cls, start in START.items():
        weekly = pd.read_parquet(disp.OUT / f"{cls}.parquet")
        earlier = weekly[weekly[DATE].lt(start)].copy()
        earlier["segunda"] = True
        earlier = evaluate(earlier, cls, docs, market, sessions, aliases)
        prior = pd.DataFrame(weekly_results(earlier, cls, cfg, save_top=False))
        first_day = "2018-01-01" if cls == "acoes" else disp.DATES[0]
        days = disp.DATES[(disp.DATES >= first_day) & (disp.DATES < start)]
        prior.set_index("data").drop(columns=["classe", "bruto_corte", "restrito_corte"]).reindex(
            days, fill_value=0).to_csv(
            OUTPUT / f"proventos_anteriores_{cls}.csv", index_label="data")
        weekly = weekly[weekly[DATE].ge(start)].copy()
        weekly["segunda"] = True
        dates = set(weekly[DATE])
        extra = pd.concat([f for (k, day), f in support.items()
                           if k == cls and (replay.LAKE / day).exists()
                           and day not in dates], ignore_index=True)
        if cls == "acoes":
            extra = extra.merge(b3, on=[DATE, "Ticker"], validate="1:1")
        all_dates = pd.concat([weekly, extra.assign(segunda=False)], ignore_index=True)
        detailed = evaluate(all_dates, cls, docs, market, sessions, aliases)
        if cls == "acoes":
            missing_stocks(detailed, market, sessions, cfg)
        single = evaluate(weekly[weekly[DATE].eq(start)], cls, docs, market, sessions,
                          aliases, combine=False)
        combined = detailed[detailed[DATE].eq(start)]
        first = {}
        for label, block in [("isolado", single), ("combinado", combined)]:
            block = block.assign(**{Y[cls]: block.bruto})
            first[label] = dict(pares=len(block), dy=int(block.bruto.count()),
                                elegiveis=len(rank(block, cls, cfg)[2]))
        manifest["primeira_semana"][cls] = first
        detailed.to_parquet(BASE / f"{cls}.parquet", index=False)
        print(cls, len(detailed), detailed.motivo.value_counts().to_dict(), flush=True)
    (OUTPUT / "proventos_manifesto.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf8")


def without_yield(df, cls, cfg):
    floors = cfg["filters"]
    if cls == "acoes":
        stock = floors["acoes"]
        return (df["Preço/VPA"].gt(0) & df["EV/EBITDA"].gt(0)
                & df[disp.CAP].gt(stock["market_cap_min"]) & df[VOL].gt(stock["volume_min"]))
    return (df["P/VP"].gt(0) & df[LIQ].gt(floors["liquidez_min"])
            & df[fiis.EQUITY].gt(floors["patrimonio_min"]))


def weekly_results(panel, cls, cfg, save_top=True):
    year_rows, selected = [], []
    for day, block in panel.loc[panel.segunda].groupby(DATE):
        block = block.reset_index(drop=True)
        ok = without_yield(block, cls, cfg)
        reasons = block.motivo.value_counts()
        row = dict(data=day, classe=cls, universo=len(block), identificado=block.vinculo.sum(),
                   demais_pisos=ok.sum(), alertas_com_dy=(block.alerta & block.bruto.notna()).sum(),
                   defasados_com_dy=(block.defasado & block.bruto.notna()).sum())
        for reason in ("sem_arquivo", "identidade", "parcela_incerta", "capital_incerto",
                       "sem_lancamento", "menos_de_12_meses", "sem_cotacao_com"):
            row[reason] = reasons.get(reason, 0)
        for scenario in ("bruto", "restrito"):
            experiment = block.assign(**{Y[cls]: block[scenario]})
            top, _, passed = rank(experiment, cls, cfg)
            row.update({scenario + "_dy": block[scenario].count(),
                        scenario + "_dy_demais_pisos": block.loc[ok, scenario].count(),
                        scenario + "_elegiveis": len(passed), scenario + "_top": len(top),
                        scenario + "_corte": top.Score.iloc[19] if len(top) >= 20 else None})
            if save_top and len(top):
                selected.append(top[[DATE, ID[cls], "ISIN", Y[cls], "Score", "natureza_dy"]].assign(
                    posicao=range(1, len(top) + 1), cenario=scenario))
        year_rows.append(row)
    if selected:
        pd.concat(selected, ignore_index=True).to_parquet(BASE / f"top_{cls}.parquet", index=False)
    return year_rows


def parity(panel, cls, cfg):
    """Mede universo e DY isoladamente. Hipóteses com inputs observados só no controle."""
    rows = []
    k, y = ID[cls], Y[cls]
    for day, block in panel.groupby(DATE):
        if not (replay.LAKE / day).exists() or (cls == "acoes" and day < "2026-08-26"):
            continue
        old, _ = replay.load_frame(day, cls, None, cfg)
        if old is None:
            continue
        all_obs = rank(old, cls, cfg)
        df = old.loc[old[k].isin(block[k]) & ~old[k].duplicated(False)].reset_index(drop=True)
        ext = block.set_index(k, verify_integrity=True).loc[df[k]].reset_index()
        ref = rank(df, cls, cfg)
        full = rank(block, cls, cfg)
        values = ext.bruto
        control = df.assign(**{y: values})
        a = values.notna() & df[y].notna()
        tests = [("universos_integrais", all_obs, full),
                 ("mesmos_codigos", ref, rank(ext, cls, cfg)),
                 ("troca_so_dy", ref, rank(control, cls, cfg))]
        if a.any():
            tests.append(("so_dy_pares_validos", rank(df[a], cls, cfg), rank(control[a], cls, cfg)))
        diff = (values[a] - df.loc[a, y]).abs()
        for label, left, right in tests:
            base = left[1].set_index(k)
            test = right[1].set_index(k)
            delta = (base.Score - test.Score).abs().dropna()
            rows.append(dict(data=day, classe=cls, cenario=label, universo=len(base),
                             externo=len(test), comuns_antes_pisos=len(df), pares_dy=a.sum(),
                             iguais_exatos=diff.le(1e-8).sum(),
                             iguais_arredondados=values[a].round(4).sub(df.loc[a, y].round(4)).abs().le(1e-8).sum(),
                             erro_dy_pp=100 * diff.mean(), mediana_erro_dy_pp=100 * diff.median(),
                             erro_score=delta.mean(), iguais_score=delta.le(1e-8).sum(),
                             elegiveis_original=len(left[2]), elegiveis_teste=len(right[2]),
                             mudam_filtro=len(set(left[2][k]) ^ set(right[2][k])),
                             corte_original=left[0].Score.iloc[19] if len(left[0]) >= 20 else None,
                             corte_teste=right[0].Score.iloc[19] if len(right[0]) >= 20 else None,
                             **replay.compare(left, right, cls)))
    return rows


def score():
    cfg = load_config()
    for cls in START:
        panel = pd.read_parquet(BASE / f"{cls}.parquet")
        panel[Y[cls]] = panel.bruto
        for method, title in [(weekly_results, "semanas"), (parity, "paridade")]:
            summary = pd.DataFrame(method(panel, cls, cfg))
            summary.to_csv(OUTPUT / f"proventos_{title}_{cls}.csv", index=False, float_format="%.9g")
            print(cls, title, len(summary), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true", help="Baixar dados fixados no GitHub")
    args = parser.parse_args()
    logging.getLogger("src.filters").setLevel(logging.ERROR)
    if args.download:
        fetch()
    prepare()
    score()


if __name__ == "__main__":
    main()

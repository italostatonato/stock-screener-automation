"""Reconciliação independente dos painéis Psyche 15. Lê arquivos locais, imprime totais."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd


BASE = Path(".radar-cache/psyche15")
DATES = pd.date_range("2022-01-03", "2026-12-21", freq="W-MON").strftime("%Y-%m-%d")
FACTORS = ["valor", "qualidade", "solidez", "dy"]
HASH_FIELDS = sorted(FACTORS + [
    "data", "id", "isin", "ticker", "preco", "liquidez", "tamanho", "motivo",
    "origem_dy", "referencia", "entrega", "versao", "dy_estrito",
])


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def compare(actual, expected, path):
    if isinstance(expected, dict):
        require(isinstance(actual, dict) and actual.keys() == expected.keys(), f"{path}: campos diferentes")
        for field, value in expected.items():
            compare(actual[field], value, f"{path}.{field}")
    elif isinstance(expected, list):
        require(isinstance(actual, list) and len(actual) == len(expected), f"{path}: extensão diferente")
        for index, value in enumerate(expected):
            compare(actual[index], value, f"{path}[{index}]")
    elif isinstance(expected, float):
        require(type(actual) in (int, float) and abs(actual - expected) <= 1e-12,
                f"{path}: encontrei {actual}, esperava {expected}")
    else:
        require(type(actual) is type(expected) and actual == expected,
                f"{path}: encontrei {actual}, esperava {expected}")


def check_dates(panel, eligible, cls, closes):
    date = pd.to_datetime(panel.data)
    price = panel["dia_preco" if cls == "acoes" else "pregao"]
    require(price.eq(panel.data.map(closes)).all(), f"{cls}: preço fora do pregão anterior")
    for name in ["entrega", "dfp_entrega", "fca_entrega", "fre_entrega", "entrega_tri"]:
        if name in panel:
            t = pd.to_datetime(panel[name], errors="raise")
            require((t.isna() | t.lt(date)).all(), f"{cls}: {name} não antecede o sinal")
    for ref, sent in [("referencia", "entrega"), ("dfp_referencia", "dfp_entrega"),
                      ("referencia_tri", "entrega_tri")]:
        if ref in panel:
            require(eligible[ref].le(eligible[sent]).all(), f"{cls}: {ref} posterior à entrega")
    require(eligible.versao.notna().all() and eligible.versao.gt(0).all(), f"{cls}: falta versão")
    if cls == "acoes":
        post = panel.origem_dy.str.contains("ex_post")
        require(panel.loc[post, "dy"].eq(0).all(), "Ações com prova ex post e DY diferente de zero")
        checks = {
            "valor": eligible.ebit / eligible.ev,
            "qualidade": eligible.ebit / eligible.capital_investido,
            "solidez": eligible.dl / eligible.pl,
            "tamanho": eligible.preco * eligible.acoes_declaradas * eligible.fator_acoes * eligible.escala,
        }
    else:
        post = panel.entrega_zero.fillna("").ge(panel.data)
        require(panel.loc[post, "dy"].isna().all(), "FIIs com informação de zero futuro usada no DY")
        close = pd.to_datetime(eligible.pregao)
        month = pd.to_datetime(eligible.referencia).dt.to_period("M")
        quarter = pd.to_datetime(eligible.referencia_tri).dt.to_period("Q")
        for period, lag in [(month, 15), (quarter, 45)]:
            due = (period + 1).dt.end_time.dt.normalize().to_numpy() + np.timedelta64(lag, "D")
            require(close.lt(due).all(), f"FIIs com informe vencido, prazo {lag}")
        require((month.dt.end_time.dt.normalize() <= pd.to_datetime(eligible.entrega)).all(),
                "Mensal entregue antes do fim da competência")
        require(eligible.trimestres_validos.eq(4).all(), "FIIs sem quatro trimestres válidos")
        dates = eligible.entregas_tri.str.split(",", expand=True)
        require(dates.shape[1] == 4 and dates.notna().all().all()
                and dates.lt(eligible.data, axis=0).all().all(), "Corte trimestral não atendido")
        require(eligible.inicio_dy.eq((pd.to_datetime(eligible.data) - pd.DateOffset(years=1))
                                     .dt.strftime("%Y-%m-%d")).all(), "Janela de DY incorreta")
        checks = {
            "valor": eligible.preco * eligible.fator_vpa / eligible.vpa,
            "qualidade": eligible.caixa_4t / eligible.tamanho,
            "solidez": 1 - eligible.tamanho / eligible.ativo,
        }
    for key, calculated in checks.items():
        require(np.allclose(calculated, eligible[key], atol=1e-13, rtol=1e-12), f"{cls}: fórmula {key}")
    return int(post.sum())


def filter_panel(df, cls):
    stocks = cls == "acoes"
    limits = (500_000, 200_000_000) if stocks else (100_000, 50_000_000)
    valid = df[FACTORS].notna().all(axis=1) & df.motivo.eq("")
    if not stocks:
        valid &= df.valor.gt(0) & df.solidez.between(0, 1, inclusive="left")
    steps = {
        "identificados": (df.id.str.fullmatch(r"\d{14}", na=False)
                          & df["isin"].str.fullmatch(r"[A-Z]{2}[A-Z0-9]{9}[0-9]", na=False)
                          & df.ticker.str.fullmatch(r"[A-Z][A-Z0-9]{3,11}", na=False)),
        "negociados": df.preco.gt(0),
        "liquidez": df.liquidez.gt(limits[0]),
        "porte": df.tamanho.gt(limits[1]),
        "validos": valid,
        "dy_positivo": df.dy.gt(0) & df.origem_dy.fillna("").ne(""),
    }
    funnel = {"candidatos": df.groupby("data").size()}
    reasons = pd.Series(index=df.index, dtype="object")
    pool = df
    for stage in [*steps, "unico_ticker", "unico_isin", "base"]:
        if stage in steps:
            mask = steps[stage].loc[pool.index]
        elif stage == "base":
            pool = pool.sort_values(["liquidez", "ticker", "isin"], ascending=[False, True, True])
            mask = ~pool.duplicated(["data", "id"])
        else:
            mask = ~pool.duplicated(["data", stage[6:]], keep=False)
        reasons.loc[pool.index[~mask]] = stage
        pool = pool.loc[mask]
        funnel[stage] = pool.groupby("data").size()
    use_detail = reasons.eq("validos") & df.motivo.ne("")
    reasons.loc[use_detail] = df.loc[use_detail, "motivo"]
    excluded = reasons.dropna().groupby(df.data).value_counts().unstack(fill_value=0)
    return pool, pd.DataFrame(funnel).fillna(0).astype(int), excluded


def compute(pool, cls):
    # Os quatro percentis vêm da mesma base anterior aos cortes.
    small = {"solidez", "valor"} if cls == "fiis" else {"solidez"}
    by_date = pool.groupby("data")[FACTORS]
    thresholds = by_date.quantile([.25, .50, .75], interpolation="linear")
    ranks = by_date.rank(method="average")
    size = pool.groupby("data").ticker.transform("size")
    passed = pd.Series(True, index=pool.index)
    stats = {d: {} for d in DATES}
    for key in FACTORS:
        reverse = key in small
        if reverse:
            ranks[key] = size + 1 - ranks[key]
        q = thresholds[key].unstack()
        cut = q[.75 if reverse else .25]
        diff = pool[key] - pool.data.map(cut)
        remove = diff.gt(0) if reverse else diff.lt(0)
        passed &= ~remove
        removed = remove.groupby(pool.data).sum()
        tied = diff.eq(0).groupby(pool.data).sum()
        for day in DATES:
            stats[day][key] = {
                "quartis": q.loc[day].tolist() if day in q.index else [None] * 3,
                "corte": float(cut[day]) if day in cut else None, "percentil": 75 if reverse else 25,
                "removidos": int(removed.get(day, 0)), "empates": int(tied.get(day, 0)),
            }
    pct = ranks.mul(100).div(size, axis="index")
    points = ranks.sum(axis=1)
    approved = pool.loc[passed, ["data", "ticker"]].copy()
    approved["pontos"] = points
    approved["score"] = 25 * points / size
    approved.sort_values(["data", "pontos", "ticker"], ascending=[True, False, True], inplace=True)
    approved["ordem"] = approved.groupby("data").cumcount() + 1
    selected = approved.loc[approved.ordem.le(15)]
    top = {d: [] for d in DATES}
    for i, d, ticker, _, score, _ in selected.itertuples():
        top[d].append(dict(ticker=ticker, score=round(score, 8),
                           percentis=[round(n, 8) for n in pct.loc[i].tolist()]))
    ties = approved.duplicated(["data", "pontos"], keep=False)
    return stats, approved, top, int(approved.loc[ties, "data"].nunique())


def verify(panel, cls, history, closes):
    require(not panel.duplicated(["ticker", "data"]).any(), f"{cls}: ticker repetido antes dos pisos")
    require(sorted(panel.data.unique()) == DATES.tolist(), f"{cls}: calendário incompleto")
    require(not np.isinf(panel[FACTORS + ["preco", "liquidez", "tamanho"]]).any().any(),
            f"{cls}: número não finito")
    avail = panel[FACTORS].notna()
    available = avail.assign(simultanea=avail.all(axis=1), dy_zero=panel.dy.eq(0),
                             dy_positivo=panel.dy.gt(0)).groupby(panel.data).sum()
    base, funnel, exclusions = filter_panel(panel, cls)
    post = check_dates(panel, base, cls, closes)
    factors, approved, selected, ties = compute(base, cls)
    funnel["aprovados"] = approved.groupby("data").size().reindex(DATES, fill_value=0)
    funnel["selecionados"] = funnel.aprovados.clip(upper=15)
    for day, rows in panel[HASH_FIELDS].groupby("data"):
        where = f"{cls}/{day}"
        inputs = rows.astype(object).mask(rows.isna(), None).to_dict("records")
        digest = sha256(json.dumps(inputs, ensure_ascii=False, sort_keys=True, allow_nan=False,
                                    separators=(",", ":")).encode()).hexdigest()
        require(digest == history[day]["auditoria"][cls], f"{where}: hash da entrada")
        top = selected[day]
        reasons = exclusions.loc[day].to_dict() if day in exclusions.index else {}
        expected = dict(funil=funnel.loc[day].to_dict(), completude=available.loc[day].to_dict(),
                        exclusoes={k: n for k, n in reasons.items() if n}, fatores=factors[day],
                        corte15=top[-1]["score"] if len(top) == 15 else None, top=top)
        compare(history[day][cls], expected, where)
    return dict(datas=len(funnel), candidatos=len(panel), base=len(base), aprovados=len(approved),
                selecionados=int(funnel.selecionados.sum()), menos_de_15=int(funnel.selecionados.lt(15).sum()),
                minimo=int(funnel.selecionados.min()), sem_selecao=int(funnel.selecionados.eq(0).sum()),
                datas_com_empate_de_nota=ties, exclusoes_por_emissor=int((funnel.unico_isin-funnel.base).sum()),
                zeros_ex_post_ou_evidencia_futura_fora_da_base=post)


def run(cache, simulation):
    obj = json.loads(simulation.read_bytes())
    require(obj["schema"] == 2 and obj["versao"] == "PSYCHE_15_V2"
            and obj["origem"] == "SIMULACAO_RETROSPECTIVA", "Identidade do histórico")
    history = obj["datas"]
    require(sorted(history) == DATES.tolist(), "Datas divergentes no JSON")
    require(all(set(r) == {"acoes", "fiis", "auditoria"} for r in history.values()), "Classes incompletas")
    b3 = pd.read_parquet(cache.parent / "b3/prices.parquet", columns=["Data", "QUATOT"])
    calendar = pd.DatetimeIndex(b3.loc[b3.QUATOT.gt(0), "Data"].unique()).sort_values()
    previous = calendar.searchsorted(pd.to_datetime(DATES), side="left") - 1
    require(previous.min() >= 0, "Pregão anterior indisponível")
    closes = dict(zip(DATES, calendar[previous].strftime("%Y-%m-%d")))
    return {c: verify(pd.read_parquet(cache / f"{c}.parquet"), c, history, closes) for c in ["acoes", "fiis"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=BASE)
    parser.add_argument("--simulacao", type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.cache, args.simulacao or args.cache / "preview/data/psyche15/simulacao.json"),
                     indent=2, ensure_ascii=False))

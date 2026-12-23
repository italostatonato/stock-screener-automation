"""Recalcula coletas preservadas e mede contrafactuais sem escrever em data/ ou docs/."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.cleaner import clean_and_normalize
from src.config import load_config
from src.filters import select_top_acoes, select_top_fiis
from src.scorer import ACOES_WEIGHTS, FII_WEIGHTS, score_acoes, score_fiis

CACHE = Path(".radar-cache")
LAKE = Path("data/lake/snapshots")
SITE = Path("docs/data")
DATE = "Data_Execucao"
PRICE = "PREÇO ATUAL (R$)"
VOL = "Volume Diário Médio (3 meses)"
LIQ = "LIQUIDEZ DIÁRIA (R$)"
DY = "Dividend Yield"
ID = {"acoes": "Ação", "fiis": "FUNDOS"}
FIELDS = {
    "acoes": [*ACOES_WEIGHTS, "Market Cap Empresa", "Preço", "Empresa", "Preço/Lucro",
              "ROA", "EV/EBIT", "Passivo/Patrimônio Líquido", "Alavancagem Financeira"],
    "fiis": [*FII_WEIGHTS, PRICE, "VPA", "NUM. COTISTAS", "DIVIDEND YIELD",
             "DY (12M) ACUMULADO", "VOLATILIDADE", "ÚLTIMO DIVIDENDO", "SETOR"],
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def rank(frame, cls, cfg):
    """Nunca usar o fallback de DY mensal na investigação da regra vigente."""
    df = frame.drop(columns=["Score", "Status"], errors="ignore").reset_index(drop=True)
    if cls == "fiis":
        missing = FII_WEIGHTS.keys() - set(df)
        if missing:
            raise ValueError(f"Esquema FII incompleto: {sorted(missing)}")
        df["Score"] = score_fiis(df)
        top, base = select_top_fiis(df, cfg)
    else:
        df["Score"] = score_acoes(df)
        top, base = select_top_acoes(df, cfg)
    ticker = ID[cls]
    selected = base[base.Status.str.startswith(("Rank #", "Aprovado"))]
    ordered = selected.sort_values(["Score", ticker], ascending=[False, True])
    return top, base, ordered


def summary(result, cls):
    top, base, ordered = result
    key = ID[cls]
    y = "DIVIDEND YIELD" if cls == "fiis" else DY
    return dict(linhas=len(base), tickers=base[key].replace("", np.nan).nunique(),
                elegiveis=len(ordered), top=len(top),
                corte=top.Score.iloc[19] if len(top) >= 20 else None,
                seguinte=ordered.Score.iloc[20] if len(ordered) > 20 else None,
                media_score=top.Score.mean(), media_universo=base.Score.mean(),
                media_dy=top[y].mean() if y in top else None,
                media_pvp=top["P/VP"].mean() if cls == "fiis" else None)


def compare(left, right, cls):
    key = ID[cls]
    a, b = left[0], right[0]
    x, y = a[key].tolist(), b[key].tolist()
    return dict(comuns=sum((Counter(x) & Counter(y)).values()),
                posicoes=sum(i == j for i, j in zip(x, y)),
                posicao_e_nota=sum(i == j and p == q
                                   for i, j, p, q in zip(x, y, a.Score, b.Score)))


def field_report(left, right, cls):
    """Universo integral à esquerda. Na comparação só entram chaves únicas comuns."""
    key = ID[cls]
    common = left[key].isin(right[key]) & ~left[key].duplicated(False) & left[key].ne("")
    lhs = left.loc[common].set_index(key)
    rhs = right.set_index(key, verify_integrity=True).reindex(lhs.index)
    valid = left[key].notna() & left[key].ne("")
    yield dict(campo=key, universo=len(left), comuns=len(lhs), nulos_origem=(~valid).sum(),
               nulos_pct=100 * (~valid).mean(), sem_candidato=len(left) - len(lhs),
               pares=len(lhs), iguais=len(lhs), divergentes=0,
               nulos_so_candidato=valid.sum() - len(lhs), erro_abs_medio=None)
    for col in FIELDS[cls]:
        a = lhs[col]
        b = rhs[col] if col in rhs else pd.Series(np.nan, index=lhs.index)
        original = left[col]
        if col in ("Empresa", "SETOR", "ÚLTIMO DIVIDENDO"):
            a = a.replace(["", "N/A"], np.nan)
            original = original.replace(["", "N/A"], np.nan)
        mask = a.notna() & b.notna()
        if col in ("Empresa", "SETOR", "ÚLTIMO DIVIDENDO"):
            equal = a[mask].eq(b[mask]).sum()
            mae = None
        else:
            errors = (a[mask] - b[mask]).abs()
            equal = errors.le(1e-8).sum()
            mae = errors.mean()
        yield dict(campo=col, universo=len(left), comuns=len(lhs),
                   nulos_origem=original.isna().sum(), nulos_pct=100 * original.isna().mean(),
                   sem_candidato=len(left) - b.notna().sum(), pares=mask.sum(),
                   iguais=equal, divergentes=mask.sum() - equal,
                   nulos_so_candidato=(a.notna() & b.isna()).sum(), erro_abs_medio=mae)


def candidates():
    from research.radar.acoes import com_preco

    b3 = pd.read_parquet(CACHE / "b3/painel.parquet")
    if not b3.Data.lt(pd.to_datetime(b3[DATE])).all():
        raise ValueError("Pregão posterior ao limite")
    volume = b3[[DATE, "Ticker", PRICE, "volume_2m", "volume_30d", "VOLATILIDADE"]]
    f = pd.read_parquet(CACHE / "fiis/painel.parquet")
    if not (f.Pregao.lt(f.Data) & f.Data_Entrega.lt(f.Data) & f.Data_Referencia.le(f.Data)).all():
        raise ValueError("Informe ou cotação fora do corte")
    f[DATE] = f.Data.dt.strftime("%Y-%m-%d")
    f = f.merge(volume[[DATE, "Ticker", "volume_30d", "VOLATILIDADE"]],
                left_on=[DATE, "FUNDOS"], right_on=[DATE, "Ticker"], validate="1:1")
    # Ausência explícita, jamais inferir que o gestor não cobra taxa.
    f["TAX. ADMINISTRAÇÃO"] = np.nan
    f["TAX. PERFORMANCE"] = np.nan
    a = pd.read_parquet(CACHE / "acoes/candidatos.parquet")
    for stamp in ["FCA_DT_RECEB", "DT_RECEB", "DFP_DT_RECEB"]:
        if not (a[stamp].isna() | pd.to_datetime(a[stamp]).lt(pd.to_datetime(a[DATE]))).all():
            raise ValueError(f"Dado fora do corte: {stamp}")
    a = a.merge(volume, left_on=[DATE, "Ação"], right_on=[DATE, "Ticker"], validate="1:1")
    a = com_preco(a.rename(columns={PRICE: "Preço", "volume_2m": VOL}))
    a["Empresa"] = a["Ação"]
    a[DY] = np.nan
    return {(cls, d): g.reset_index(drop=True)
            for cls, frame in [("acoes", a), ("fiis", f)] for d, g in frame.groupby(DATE)}


def variants(old, candidate, cls):
    """Resultados de diagnóstico. Não alimentam backtest ou histórico oficial."""
    key = ID[cls]
    a = old[old[key].isin(candidate[key]) & ~old[key].duplicated(False)].reset_index(drop=True)
    b = candidate.set_index(key, verify_integrity=True).loc[a[key]].reset_index()
    if a.empty:
        return
    yield "intersecao", a
    yield "publicas", b
    # Substituições controladas. Demais campos são exatamente os da coleta antiga.
    if cls == "acoes":
        c = b.copy()
        c[DY] = a[DY]
        yield "com_dy_original", c
        yield "so_liquidez", a.assign(**{VOL: b[VOL]})
    else:
        yield "so_liquidez", a.assign(**{LIQ: b.volume_30d})
        yield "so_patrimonio", a.assign(**{"PATRIMÔNIO LÍQUIDO": b["PATRIMÔNIO LÍQUIDO"]})
        yield "com_taxas_originais", b.assign(**{
            "TAX. ADMINISTRAÇÃO": a["TAX. ADMINISTRAÇÃO"],
            "TAX. PERFORMANCE": a["TAX. PERFORMANCE"],
        })
        yield "dy_preco_e_30d", b.assign(**{
            LIQ: b.volume_30d, "DY (12M) MÉDIA": b.dy_12m_preco, "RENTAB. PERÍODO": b.ret_preco,
        })


def load_frame(d, cls, excel, cfg):
    filename = "fii_universe.parquet" if cls == "fiis" else "acoes_universe.parquet"
    p = LAKE / d / filename
    if p.exists():
        df = pd.read_parquet(p)
        if not df.empty and not df[DATE].eq(d).all():
            raise ValueError(p)
    elif excel and (p := excel / f"Top20_Ranking_{d}.xlsx").is_file():
        sheet = "FII" if cls == "fiis" else "Ações"
        df = pd.read_excel(p, sheet_name=f"{sheet} — Base Completa")
    else:
        return None, None
    if df.empty:
        return None, p
    if cls == "fiis":
        df = clean_and_normalize(df, cfg["columns"])
    return df, p


def diagnose(left, other, cls, d, scenario, output, details, reasons):
    before = summary(left, cls)
    after = summary(other, cls)
    row = dict(data=d, classe=cls, cenario=scenario, **after,
               **{"ref_" + k: v for k, v in before.items()}, **compare(left, other, cls))
    key = ID[cls]
    a = left[1].set_index(key)
    b = other[1].set_index(key)
    j = a[["Score", "Status"]].join(b[["Score", "Status"]], rsuffix="_alt", how="outer")
    change = j.Score.sub(j.Score_alt).abs()
    row.update(erro_score=change.mean(), notas_iguais=change.eq(0).sum(),
               notas_pareadas=change.notna().sum(),
               mudam_elegibilidade=len(set(left[2][key]) ^ set(other[2][key])),
               status_iguais=j.Status.eq(j.Status_alt).sum())
    output.append(row)
    details.append(j.reset_index().rename(columns={key: "ticker"}).assign(
        data=d, classe=cls, cenario=scenario))
    for reason, n in other[1].Status.value_counts().items():
        if not reason.startswith("Rank #"):
            reasons.append(dict(data=d, classe=cls, cenario=scenario, motivo=reason, n=n))


def run(excel=None, public=False, since="0000", until="9999"):
    cfg = load_config()
    known = pd.read_csv(SITE / "historico-recalculado-acoes.csv")
    out = CACHE / ("confronto" if public else "controle") / f"{since}_{until}"
    out.mkdir(parents=True, exist_ok=True)
    panels = candidates() if public else {}
    coverage, baselines, scenarios, details, rankings, reasons, older = [], [], [], [], [], [], []
    assets = []
    inputs = ["src/scorer.py", "src/filters.py", "src/cleaner.py", "config.yaml",
              "research/radar/replay.py", "docs/data/historico-recalculado-acoes.csv"]
    if public:
        inputs += ["research/radar/acoes.py", "research/radar/b3.py", "research/radar/fiis.py",
                   ".radar-cache/b3/painel.parquet", ".radar-cache/fiis/painel.parquet",
                   ".radar-cache/acoes/candidatos.parquet"]
    hashes = {s: digest(Path(s)) for s in inputs}
    for (cls, d), panel in sorted(panels.items()):
        if not (LAKE / d).exists() and since <= d <= until:
            older.append(dict(data=d, classe=cls, **summary(rank(panel, cls, cfg), cls)))
    for path in sorted(SITE.glob("????-??-??.json")):
        d = path.stem
        if not since <= d <= until:
            continue
        for cls, key in ID.items():
            frame, src = load_frame(d, cls, excel, cfg)
            data = dict(data=d, classe=cls, origem=src.suffix if src else "ausente",
                        sha256=digest(src) if src else None)
            if frame is None:
                baselines.append(data)
                continue
            original = rank(frame, cls, cfg)
            top, base, ordered = original
            data.update(summary(original, cls))
            factors = list(ACOES_WEIGHTS if cls == "acoes" else FII_WEIGHTS)
            data["sete_conhecidos"] = int(frame[factors].notna().all(axis=1).sum())
            rankings.append(top[[key, "Score"]].rename(columns={key: "ticker"}).assign(
                data=d, classe=cls, posicao=range(1, len(top) + 1), natureza="RECALCULO_COLETA"))
            regime = "FundsExplorer/Excel" if cls == "fiis" else (
                "Fundamentus" if "Fonte Dados" in frame and
                frame["Fonte Dados"].astype(str).str.contains("Fundamentus").all() else "Legado")
            data.update(regime=regime, sem_ticker=frame[key].fillna("").eq("").sum())
            if src.suffix == ".parquet":
                obs = pd.read_parquet(src.with_name(f"top_{cls}.parquet"))
                data.update({"obs_" + k: v for k, v in compare(original, (obs,), cls).items()})
                data["score_igual_lake"] = base.Score.eq(frame.Score).sum()
            else:
                records = json.loads(path.read_bytes())[cls]
                price = "Preço" if cls == "acoes" else PRICE
                prices = frame.drop_duplicates(key, keep=False).set_index(key)[price]
                data["preco_json_igual"] = sum(
                    np.isclose(float(item[price]), prices.get(item[key], np.nan), atol=1e-8, rtol=0)
                    for item in records if item.get(key) and item.get(price) is not None)
            if cls == "acoes" and d in known.data.values:
                saved = known[known.data.eq(d)].sort_values("posicao").rename(
                    columns={"ticker": key, "score_arredondado": "Score"})
                data.update({"csv_" + k: v for k, v in compare(original, (saved,), cls).items()})
            baselines.append(data)
            for reason, n in base.Status.value_counts().items():
                if not reason.startswith("Rank #"):
                    reasons.append(dict(data=d, classe=cls, cenario="coleta", motivo=reason, n=n))
            panel = panels.get((cls, d), pd.DataFrame(columns=[key]))
            data["painel"] = len(panel) if (cls, d) in panels else None
            data["exclusivos_painel"] = (~panel[key].isin(frame[key])).sum() if len(panel) else None
            # Tabela por ativo fica exclusivamente na área de trabalho local.
            indicators = frame[[key, *factors]].set_index(key)
            candidate = panel.set_index(key, verify_integrity=True).reindex(
                index=indicators.index, columns=factors)
            audit = pd.DataFrame(dict(data=d, classe=cls, ticker=frame[key],
                                      score=base.Score, status=base.Status,
                                      pareado=frame[key].isin(panel[key])))
            for idx, col in enumerate(factors, 1):
                audit[f"origem_{idx}"] = indicators[col].notna().to_numpy()
                audit[f"candidato_{idx}"] = candidate[col].notna().to_numpy()
                audit[f"igual_{idx}"] = (indicators[col] - candidate[col]).abs().le(1e-8).to_numpy()
            assets.append(audit)
            coverage.extend(dict(data=d, classe=cls, regime=regime, **r)
                            for r in field_report(frame, panel, cls))
            if panel.empty:
                continue
            for name, variant in variants(frame, panel, cls):
                result = rank(variant, cls, cfg)
                if name == "intersecao":
                    reference = result
                diagnose(original if name == "intersecao" else reference, result, cls, d,
                         name, scenarios, details, reasons)
    if not rankings:
        raise ValueError("Sem universo no período")
    if public and not scenarios:
        raise ValueError("Nenhuma data comparável")
    tables = dict(coletas=baselines, campos=coverage, filtros=reasons,
                  cenarios=scenarios, anteriores=older)
    for name, records in tables.items():
        if records:
            pd.DataFrame(records).to_csv(out / f"{name}.csv", index=False, float_format="%.10g")
    pd.concat(rankings).to_parquet(out / "recalculado.parquet", index=False)
    pd.concat(assets).to_parquet(out / "cobertura_ativo.parquet", index=False)
    if details:
        pd.concat(details).to_parquet(out / "diagnostico.parquet", index=False)
    (out / "manifesto.json").write_text(json.dumps(
        dict(schema=1, publicavel=False, hashes=hashes, inicio=since, fim=until,
             ordem_fatores={"acoes": list(ACOES_WEIGHTS), "fiis": list(FII_WEIGHTS)},
             natureza="RECALCULO_COLETA e SIMULACAO_RETROSPECTIVA" if public else "RECALCULO_COLETA"),
        indent=2) + "\n", encoding="utf8")
    print(out, len(rankings), "coletas,", len(scenarios), "confrontos")
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--excel", type=Path)
    cli.add_argument("--publicas", action="store_true")
    cli.add_argument("--inicio", type=lambda s: pd.Timestamp(s).date().isoformat(), default=None)
    cli.add_argument("--fim", type=lambda s: pd.Timestamp(s).date().isoformat(), default=None)
    args = cli.parse_args()
    run(args.excel, args.publicas, args.inicio or "0000", args.fim or "9999")

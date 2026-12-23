"""Cobertura semanal de insumos sem exigir igualdade com carteiras publicadas.

Execução offline após preparar os caches de ações, fundos e negociação.
"""
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import pandas as pd

from research.radar import acoes, b3, fiis
from research.radar.replay import DATE, DY, LIQ, PRICE, VOL, rank
from src.config import load_config
from src.scorer import ACOES_WEIGHTS, FII_WEIGHTS

DATES = pd.date_range("2016-11-07", "2026-12-21", freq="W-MON").strftime("%Y-%m-%d")
OUT = Path(".radar-cache/disponibilidade")
CAP = "Market Cap Empresa"


def mercado():
    prices = pd.read_parquet(fiis.B3 / "prices.parquet",
                             columns=["Data", "ISIN", "Ticker", PRICE, b3.VOL])
    closes = fiis.month_closes(prices)
    market = b3.panel(prices, DATES)
    if not market.Data.lt(pd.to_datetime(market[DATE])).all() or market.duplicated([DATE, "Ticker"]).any():
        raise ValueError("Data ou ticker inválido no corte semanal")
    return closes, market[[DATE, "Data", "Ticker", "ISIN", PRICE, "volume_2m", "volume_120d"]]


def fundos(market, closes):
    def reports(period):
        return pd.concat([fiis.report(fiis.CACHE / name, kind)
                          for kind, name, _ in fiis.archives(2016, 2026) if kind == period],
                         ignore_index=True)
    monthly = reports("mensal").merge(closes, on=["Data_Referencia", "ISIN"],
                                      how="left", validate="m:1")
    panel = fiis.build_panel(monthly, reports("anual"), market)
    if not (panel.Data_Entrega.lt(panel.Data) & panel.Pregao.lt(panel.Data)
            & (panel.entrega_politica.isna() | panel.entrega_politica.lt(panel.Data))).all():
        raise ValueError("Informe ou fechamento fora do corte")
    panel[DATE] = panel.Data.dt.strftime("%Y-%m-%d")
    panel["TAX. ADMINISTRAÇÃO"] = np.nan
    panel["TAX. PERFORMANCE"] = np.nan
    return panel


def empresas(market):
    parts = {"fca": [], "assets": [], "dfp": [], "itr": []}
    for kind in ("fca", "dfp", "itr"):
        for year in range(2016, 2027):
            path, _ = acoes.archive(kind, year, offline=True)
            with ZipFile(path) as z:
                index = acoes.read_table(z, kind, year)
                index["VERSAO"] = pd.to_numeric(index.VERSAO)
                if kind == "fca":
                    parts["assets"].append(acoes.fca_assets(z, year))
                    parts[kind].append(index)
                else:
                    parts[kind].append(acoes.financials(z, kind, year, index)[0])
    t = {k: pd.concat(v, ignore_index=True) for k, v in parts.items()}
    cuts = []
    for day in DATES:
        if day < "2018-01-01":  # FCA examinado sem códigos até 2017.
            continue
        assets = acoes.fca_asof(t["fca"], t["assets"], day)
        values = acoes.ttm(t["dfp"], t["itr"], day)
        cuts.append(assets.merge(values, on=acoes.CNPJ, how="left", validate="m:1")
                    .assign(Data_Execucao=day))
    panel = pd.concat(cuts, ignore_index=True).merge(
        market, left_on=[DATE, "Ação"], right_on=[DATE, "Ticker"], validate="1:1")
    for field in ("DT_RECEB", "FCA_DT_RECEB", "DFP_DT_RECEB"):
        if not (panel[field].isna() | pd.to_datetime(panel[field]).lt(pd.to_datetime(panel[DATE]))).all():
            raise ValueError(f"Protocolo fora do corte em {field}")
    panel = acoes.com_preco(panel.rename(columns={PRICE: "Preço", "volume_2m": VOL}))
    panel["Empresa"] = panel["Ação"]
    panel[DY] = np.nan
    return panel


def contar_acoes(base, cfg):
    """Limite superior antes de conhecer DY. Nenhuma ação é aprovada por esse teste."""
    floors = cfg["filters"]["acoes"]
    cols = [c for c in ACOES_WEIGHTS if c != DY]
    ready = base[cols + [CAP, "Preço"]].notna().all(axis=1)
    conditions = (base["Preço/VPA"].gt(0) & base["EV/EBITDA"].gt(0)
                  & base[CAP].gt(floors["market_cap_min"])
                  & base[VOL].gt(floors["volume_min"]))
    if base[DY].notna().any():
        raise ValueError("O ensaio pressupõe ausência da série independente de DY")
    return {"pares": len(base), **base[[*ACOES_WEIGHTS, CAP]].count().to_dict(),
            "seis_e_capitalizacao": ready.sum(),
            "seis_com_demais_pisos": (conditions & ready).sum(),
            "papeis_passam_outros_pisos": conditions.sum(),
            "emissores_seis_com_demais_pisos": base.loc[conditions & ready, acoes.CNPJ].nunique()}


def contar_fundos(base, cfg):
    """Duas hipóteses diagnósticas para rendimento, com as mesmas janelas de liquidez."""
    if base[["TAX. ADMINISTRAÇÃO", "TAX. PERFORMANCE"]].notna().any().any():
        raise ValueError("O ensaio mantém ausentes as duas taxas contratuais")
    stats = {"pares": len(base), **base[list(FII_WEIGHTS)].count().to_dict(),
             "adm_texto_sem_validacao": base.adm_texto.count()}
    for name, dy, ret in [("patrimonial", fiis.YIELD, fiis.RETURN),
                          ("preco_estimado", "dy_12m_preco", "ret_preco")]:
        trial = base.assign(**{fiis.YIELD: base[dy], fiis.RETURN: base[ret]})
        ready = trial[[fiis.YIELD, "P/VP", LIQ, fiis.EQUITY, fiis.RETURN]].notna().all(axis=1)
        top, _, passed = rank(trial, "fiis", cfg)
        stats.update({f"dy_{name}": base[dy].count(), f"retorno_{name}": base[ret].count(),
                      f"cinco_{name}": ready.sum(), f"elegiveis_{name}": len(passed),
                      f"elegiveis_cinco_{name}": passed[fiis.RETURN].count(),
                      f"top_cinco_{name}": top[fiis.RETURN].count()})
    return stats


def gravar(panel, name, count, cfg):
    rows = []
    for day, base in panel.groupby(DATE):
        rows.append({"data": day, **count(base.reset_index(drop=True), cfg)})
    start = "2018-01-01" if name == "acoes" else DATES[0]
    result = pd.DataFrame(rows).set_index("data").reindex(DATES[DATES >= start], fill_value=0)
    result.to_csv(fiis.RESULT / f"semanas_{name}.csv", index_label="data")


def main():
    cfg = load_config()
    closes, market = mercado()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, builder, count in [("acoes", lambda: empresas(market), contar_acoes),
                                 ("fiis", lambda: fundos(market, closes), contar_fundos)]:
        panel = builder()
        panel.to_parquet(OUT / f"{name}.parquet", index=False)
        gravar(panel, name, count, cfg)


if __name__ == "__main__":
    main()

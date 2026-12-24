"""Amostra de demonstração da brapi, sem token. Somente estatísticas de erro."""
import argparse
from hashlib import sha256
from pathlib import Path
import time

import pandas as pd
import requests

from research.radar.replay import CACHE, LAKE


def estimate(events, date, price, clock):
    # Hipótese simples. Aprovação não prova hora de divulgação. Sem ajuste retrospectivo.
    cutoff = pd.Timestamp(date)
    lower = cutoff - pd.DateOffset(years=1)
    when = pd.to_datetime(events[clock].str[:10], errors="coerce")
    announced = pd.to_datetime(events.approvedOn.str[:10], errors="coerce")
    window = when.ge(lower) & when.lt(cutoff)
    known = events.loc[window & announced.lt(cutoff)]
    return pd.to_numeric(known.rate).sum(min_count=1) / price


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", action="store_true", required=True)
    parser.parse_args()
    controls = []
    for p in sorted(LAKE.glob("*/acoes_universe.parquet")):
        df = pd.read_parquet(p)
        if not df.empty and "Fonte Dados" in df and df["Fonte Dados"].str.startswith("Fundamentus").all():
            controls.append(df[["Data_Execucao", "Ação", "Preço", "Dividend Yield"]])
    controls = pd.concat(controls)
    rows = []
    for ticker in ("PETR4", "MGLU3", "ITUB4", "VALE3"):
        time.sleep(1)
        response = requests.get(f"https://brapi.dev/api/quote/{ticker}?dividends=true",
                                timeout=(8, 30))
        response.raise_for_status()
        data = response.json()["results"][0]
        if data["symbol"] != ticker:
            raise ValueError(ticker)
        events = data["dividendsData"]
        cash = pd.DataFrame(events["cashDividends"])
        for clock in ("exDate", "lastDatePrior", "paymentDate"):
            errors = []
            for _, control in controls.loc[controls["Ação"].eq(ticker)].iterrows():
                y = estimate(cash, control.Data_Execucao, control.Preço, clock)
                errors.append(abs(round(y, 4) - control["Dividend Yield"]))
            errors = pd.Series(errors)
            rows.append(dict(ativo=ticker, criterio=clock, em_dinheiro=len(cash),
                             em_acoes=len(events["stockDividends"]), datas=len(errors),
                             sem_data=cash[clock].isna().sum(),
                             sem_aprovacao=cash.approvedOn.isna().sum(),
                             primeira=cash[clock].dropna().str[:10].min(),
                             calculados=errors.count(), iguais=errors.le(1e-8).sum(),
                             erro_medio_pp=errors.mean() * 100,
                             sha256_resposta=sha256(response.content).hexdigest()))
    CACHE.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(CACHE / "eventos.csv", index=False, float_format="%.6f")


if __name__ == "__main__":
    main()

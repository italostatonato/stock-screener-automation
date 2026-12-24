"""Evidência de caixa por exercício. Nunca converte o total anual em DY por ação."""
from __future__ import annotations

from datetime import date, timedelta
from zipfile import ZipFile

import pandas as pd

from research.radar import acoes


def cash_label(labels):
    norm = labels.str.normalize("NFKD").str.encode("ascii", "ignore").str.decode("ascii").str.lower()
    pay = norm.str.contains(r"pagamento|pag[oa]s?\b", na=False)
    incoming = norm.str.contains(r"receb|a pagar|provis|propost|minorit|nao controlador|coligad|controlad", na=False)
    dividend = norm.str.contains("dividend", na=False)
    jcp = norm.str.contains(r"jcp|jscp|juros.*capital", na=False)
    return pay & ~incoming & (dividend | jcp), dividend & jcp


def annual():
    # O FRE contém totais por espécie. Pagamento positivo refuta uma alegação
    # de caixa nulo, mas pode ter data-com fora da janela do ranking.
    credits, statements = [], []
    for year in range(2019, 2024):
        with ZipFile(acoes.archive("fre", year, offline=True)[0]) as z:
            info = acoes.read_table(z, "fre", year, "distribuicao_dividendos_classe_acao")
            for cnpj, kind, subclass, value, paid in info[[
                "CNPJ_Companhia", "Especie_Acao", "Classe_Acao", "Montante", "Data_Pagamento_Dividendo"
            ]].dropna(subset=["Montante", "Data_Pagamento_Dividendo"]).itertuples(index=False, name=None):
                code = "3" if kind == "Ordinária" else "4" if kind == "Preferencial" and pd.isna(subclass) else ""
                if code and float(value) > 0 and str(paid)[:4].isdigit():
                    credits.append((cnpj, code, paid))
    for year in range(2019, 2026):
        with ZipFile(acoes.archive("dfp", year, offline=True)[0]) as z:
            for layout in ("DFC_MI_ind", "DFC_MD_ind"):
                df = acoes.read_table(z, "dfp", year, layout)
                df = df.loc[df.DT_INI_EXERC.eq(f"{year}-01-01") & df.DT_FIM_EXERC.eq(f"{year}-12-31")
                            & df.DT_REFER.eq(f"{year}-12-31") & df.CD_CONTA.str.startswith("6.03.")]
                relevant, combined = cash_label(df.DS_CONTA)
                sub = df.loc[relevant].assign(ambos=combined[relevant], valor=pd.to_numeric(df.VL_CONTA[relevant]))
                for cnpj, lines in sub.groupby("CNPJ_CIA"):
                    if lines.ambos.any() and lines.valor.eq(0).all():
                        statements.append((cnpj, year, layout, ",".join(lines.CD_CONTA), int(lines.VERSAO.max())))
    return set(credits), statements


def covers_years(years, start, end):
    """A data final é exclusiva, inclusive para a virada de ano."""
    last = (date.fromisoformat(end) - timedelta(days=1)).year
    return set(range(int(start[:4]), last + 1)).issubset(years)


def evidence(missing, bounds):
    credits, statements = annual()
    by_class, years = {}, {}
    for cnpj, kind, day in credits:
        by_class.setdefault((cnpj, kind), set()).add(day)
    for cnpj, year, *_ in statements:
        years.setdefault(cnpj, set()).add(year)
    result = []
    for cnpj, ticker, day in missing[["CNPJ_CIA", "Ticker", "Data_Execucao"]].itertuples(index=False, name=None):
        start, end = bounds(day, True)
        dates = by_class.get((cnpj, ticker[4:]), [])
        paid = any(start <= d < end for d in dates)
        sec = ticker == "BRFS3" and cnpj == "01.838.723/0001-27" and start >= "2017-01-01" and end <= "2024-01-01"
        dfp = covers_years(years.get(cnpj, set()), start, end)
        status = ("conflito" if paid and (sec or dfp) else "credito_fre" if paid else
                  "zero_sec" if sec else "dfc_zero" if dfp else "indeterminado")
        result.append(status)
    relevant = set(missing.CNPJ_CIA)
    return pd.Series(result, index=missing.index), pd.DataFrame(
        [r for r in statements if r[0] in relevant], columns=["cnpj", "ano", "tabela", "contas", "versao"])

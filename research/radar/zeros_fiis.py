"""Testa os zeros de DY informados usando balanços e a transição de direitos na bolsa."""
from __future__ import annotations

import re
import pandas as pd

from research.radar import lacunas as l, proventos as p

# A conclusão se refere estritamente ao que está descrito em cada demonstração.
# Fonte, CNPJ, janela documentada (fim exclusivo), entrega e conclusão ex post.
DOCUMENTS = [
    (435219, "17.854.016/0001-64", "2021-01-01", "2023-01-01", "2023-03-28", "sem_distribuicao"),
    (1148467, "17.854.016/0001-64", "2024-01-01", "2026-01-01", "2026-03-30", "sem_distribuicao"),
    (869521, "13.584.584/0001-31", "2023-01-01", "2025-01-01", "2025-03-31", "sem_distribuicao"),
    (1143510, "31.894.369/0001-19", "2025-01-01", "2026-01-01", "2026-03-24", "sem_distribuicao"),
    (1152289, "30.654.849/0001-40", "2025-01-01", "2026-01-01", "2026-04-01", "sem_declaracao"),
    (870142, "11.769.604/0001-13", "2023-07-01", "2025-01-01", "2025-03-31", "retencao_aprovada"),
    (1172351, "11.769.604/0001-13", "2024-07-01", "2026-01-01", "2026-04-29", "retencao_aprovada"),
]
NOTICES = [("BROUFFCTF005", "2021-03-12", 154452), ("BROUFFCTF005", "2023-04-17", 446047)]


def document(cnpj, isin, start, end):
    for key, com, doc in NOTICES:
        if key == isin and start <= com < end:
            return "aviso_positivo", str(doc)
    for doc, owner, left, right, _, status in DOCUMENTS:
        if owner == cnpj and left <= start and right >= end:
            return status, str(doc)
    return "sem_documento_conclusivo", ""


def classify(data, sessions, calendar):
    """Doze zeros no informe não bastam. A marca ER pode também indicar capital."""
    rows = []
    for isin, group in data.groupby("ISIN"):
        trades = sessions.get_group(isin).sort_values("Data").drop_duplicates("Data", keep=False)
        market = trades.set_index("Data").DISMES
        after = {before: following for following, before in calendar.items()}
        dates = sorted(after)
        changed = trades[trades.DISMES.ne(trades.DISMES.shift())]
        events = [(calendar[r.Data], r.Data) for r in changed.itertuples()
                  if calendar.get(r.Data) in market.index and re.search(r"\bE[A-Z]*R", r.ESPECI or "")]
        for day, ticker, owner, ref, passes in group[[p.DATE, "FUNDOS", "CNPJ", "dia_preco", "demais_pisos"]].itertuples(
                name=None, index=False):
            start, end = p.bounds(day, False)
            status, ref_doc = document(owner, isin, start, end)
            period = [d for d in dates if start <= d < end]
            if not period:
                raise ValueError("Sem calendário de referência")
            sequence = period + [after[period[-1]]]
            n = sum(start <= d < end and ex <= ref for d, ex in events)
            series = market.reindex(sequence)
            full = sequence[-1] <= ref and series.notna().all()
            stable = full and series.nunique() == 1
            test = ("aviso_positivo" if status == "aviso_positivo" else
                    "conflito" if n and status == "sem_distribuicao" else
                    "sem_distribuicao" if status == "sem_distribuicao" else
                    "marca_er" if n else "serie_estavel" if stable else "inconclusivo")
            rows.append(dict(data=day, ticker=ticker, isin=isin, demais_pisos=passes, teste=test, evidencia=status,
                             documento=ref_doc, marcas_er=n, pregoes_completos=full, dismes_estavel=stable))
    return pd.DataFrame(rows).sort_values(["ticker", "data"])


def main():
    funds = pd.read_parquet(l.LOCAL / "fiis.parquet")
    cvm = pd.read_parquet(l.LOCAL / "cvm_fii.parquet")
    sub = cvm[cvm.meses_zero.eq(12)]
    result = sub.merge(funds[[p.DATE, "ISIN", "FUNDOS", "dia_preco", "completo"]],
                       on=[p.DATE, "ISIN", "FUNDOS"], validate="1:1")
    _, sessions, calendar = l.read_data()
    table = classify(result[result.completo.isna()], sessions, calendar)
    table.to_csv(l.OUT / "lacunas_zeros_fiis.csv", index=False)
    print(table.groupby(["teste", "demais_pisos"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()

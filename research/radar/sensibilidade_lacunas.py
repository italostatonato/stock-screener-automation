"""Mede o efeito da cobertura na seleção semanal com as mesmas regras."""
import logging

import pandas as pd

from research.radar import lacunas as l, proventos as p


def compare(base, alternative, key):
    cols = [key, "posicao", "Score"]
    pairs = base[cols].merge(alternative[cols], on=key, validate="1:1")
    return dict(referencia=len(base), alternativa=len(alternative), comuns=len(pairs),
                mesma_posicao=pairs.posicao_x.eq(pairs.posicao_y).sum(),
                mesma_nota=pairs.Score_x.eq(pairs.Score_y).sum(),
                erro_medio_nota=(pairs.Score_x - pairs.Score_y).abs().mean())


def main():
    logging.getLogger("src.filters").setLevel(logging.ERROR)
    cfg = p.load_config()
    rows = []
    for cls, start in p.START.items():
        key = p.ID[cls]
        panel = pd.read_parquet(l.LOCAL / f"{cls}.parquet")
        previous = pd.read_parquet(p.BASE / f"top_{cls}.parquet")
        previous = previous[previous.cenario.eq("bruto")]
        current = pd.read_parquet(l.LOCAL / f"top_{cls}.parquet")
        weeks = pd.read_csv(l.OUT / f"lacunas_semanas_{cls}.csv").set_index("data")
        for day, block in panel[panel.segunda & panel[p.DATE].ge(start)].groupby(p.DATE):
            before = previous[previous[p.DATE].eq(day)]
            base = current[current[p.DATE].eq(day)]
            test = block.assign(**{p.Y[cls]: block.sensibilidade})
            safe = p.rank(test, cls, cfg)[0].reset_index(drop=True)
            safe["posicao"] = safe.index + 1
            if (len(safe), len(base)) != (weeks.at[day, "top_sensibilidade"], weeks.at[day, "top"]):
                raise ValueError("A distribuição de posições mudou entre as execuções")
            for name, other in (("piloto_anterior", before), ("sensibilidade", safe)):
                rows.append(dict(classe=cls, data=day, cenario=name, **compare(base, other, key)))
    pd.DataFrame(rows).to_csv(l.OUT / "lacunas_selecao.csv", index=False, float_format="%.9g")


if __name__ == "__main__":
    main()

"""Agrega somente referências das datas de comparação do painel. Sem rede."""
from decimal import Decimal, ROUND_DOWN
import json
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

OUT = Path("docs/data/historico")
SGS = Path(".radar-cache/sgs")


def overnight(rates):
    """DI de um dia, início inclusivo e fim exclusivo (B3)."""
    level = Decimal(1)
    for day, rate in sorted(rates.items()):
        yield day, level
        factor = 1 + Decimal(rate)/100
        if factor <= 0:
            raise ValueError(day)
        level = (level*factor).quantize(Decimal("1e-16"), rounding=ROUND_DOWN)


def normalize(pairs, dates):
    levels = {}
    for d, v in pairs:
        if d in dates:
            if d in levels or not Decimal(v).is_finite() or Decimal(v) <= 0:
                raise ValueError(d)
            levels[d] = Decimal(v)
    base = levels[min(levels)]
    return [{"data": d, "valor": float(round(100*v/base, 9))} for d, v in sorted(levels.items())]


def build():
    trial = json.loads((OUT / "retornos.json").read_bytes())
    observed = json.loads((OUT / "observados.json").read_bytes())
    dates = {r[k] for r in trial["fiis"] for k in ("inicio", "fim")}
    selected = dates | {r[k] for r in observed["fiis"] for k in ("inicio", "fim")}
    series = {}
    meta = {}
    with ZipFile(".radar-cache/proventos/g20.zip") as z:
        for name in ("IBOV", "IFIX"):
            paths = [n for n in z.namelist() if n.endswith(f"/bcb/b3-indice-{name}.json")]
            raw = json.loads(z.read(paths[0]))
            if len(paths) != 1 or raw["indice"] != name or raw["fonte"] != "B3":
                raise ValueError(name)
            series[name] = normalize(raw["dados"], selected)
            meta[name] = dict(fonte="B3 via G20 Dados", frequencia="diária",
                              nota="Fechamento do índice de retorno total nas datas comparáveis.",
                              atualizado=raw["atualizado"])
    rates = {}
    for start in ("2008", "2018"):
        for row in json.loads((SGS / f"12-{start}-2026-12-21.json").read_bytes()):
            day = datetime.strptime(row["data"], "%d/%m/%Y").date().isoformat()
            if day in rates:
                raise ValueError(day)
            rates[day] = row["valor"]
    series["CDI"] = normalize(overnight(rates), selected)
    meta["CDI"] = dict(fonte="BCB · SGS 12", frequencia="diária",
                       nota="DI acumulado do início inclusive até o fim exclusive.")
    for key, records in series.items():
        missing = dates - {r["data"] for r in records}
        if missing:
            raise ValueError(f"Revisar {key} {sorted(missing)}")
    meta["IPCA"] = dict(fonte="BCB · SGS 433", frequencia="mensal",
                        nota="Somente por competência mensal. Veja Indicadores macroeconômicos.")
    meta["IMOB"] = dict(fonte="B3 · Índice Imobiliário", frequencia="diária",
                        nota="Sem série diária validada. As coletas contêm só 40 datas isoladas entre 26/06 e 28/08/2026.")
    # The offline reconstruction ends at 21/12. Keep later weekly CDI levels
    # only if the entire original prefix still reconciles, including the base.
    target = OUT / "indices.json"
    if target.exists():
        published = json.loads(target.read_bytes())
        old = published["series"]["CDI"]
        if len(old) > len(series["CDI"]):
            if old[:len(series["CDI"])] != series["CDI"] or not published["metadados"]["CDI"].get("atualizacoes"):
                raise ValueError("Não substituir a extensão semanal do CDI sem conciliar a base")
            series["CDI"] = old
            meta["CDI"] = published["metadados"]["CDI"]
    return {"versao": 1, "series": series, "metadados": meta}


if __name__ == "__main__":
    data = build()
    print({key: len(records) for key, records in data["series"].items()})
    (OUT / "indices.json").write_text(json.dumps(data, ensure_ascii=False, allow_nan=False,
                                                separators=(",", ":")) + "\n", encoding="utf8", newline="\n")

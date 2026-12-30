"""Auditoria local V1 x V2 (recorte fixo). Sem rede, treino, escrita ou publicação."""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.radar import b3
from scripts import psyche15_readiness as ready
from src import psyche15 as model

CACHE = ready.ROOT / ".radar-cache"
START, END = "2026-07-04", "2026-12-28"
EMPTY = {"2026-08-21", "2026-08-24", "2026-08-25"}
SWITCH = "2026-08-26"
KEY = ["data", "ticker"]
FACTS = ("preco", "liquidez", "dy")
CASES = {"acoes": ("PETR4", "VALE3", "TIMS3", "MDIA3"), "fiis": ("VGIR11", "MXRF11", "HGLG11")}
MODES = ("preco", "dy", "ambos")


def read_day(folder, cls):
    expected = cls == "acoes" and folder.name in EMPTY
    try:
        df = ready.read_snapshot(folder, cls)
    except ValueError as exc:
        # read_snapshot verifica hash e identificação antes de rejeitar o quadro vazio.
        if not expected or str(exc) != "universo":
            raise
        name = ready.FILES[cls]
        entries = json.loads((folder / "manifest.json").read_bytes())["files"]
        row, = [e for e in entries if e["name"] == name]
        if (row["rows"], row["columns"]) != (0, 1) or pd.read_parquet(folder / name).shape != (0, 1):
            raise ValueError("Partição vazia inesperada") from exc
        return None
    if expected or any(ready.FIELDS[cls][k] not in df for k in FACTS):
        raise ValueError("Contrato de dados V1 divergente")
    out = ready.mapped(df, cls)[KEY + list(FACTS)]
    out["cotacao"] = None
    if cls == "acoes" and folder.name < SWITCH:
        if "Fonte Dados" in df or "Data Preço" not in df:
            raise ValueError("Regime anterior não identificado")
        out["cotacao"] = pd.to_datetime(df["Data Preço"], format="%d/%m/%Y").dt.strftime("%Y-%m-%d")
        out["regime"] = "legado"
    elif cls == "acoes":
        if not df["Fonte Dados"].eq("Fundamentus (tabela pública)").fillna(False).all():
            raise ValueError("Fornecedor de ações divergente")
        out["regime"] = "fundamentus"
    else:
        out["regime"] = "fundos"
    return out


def snapshots(lake):
    folders = sorted(p for p in lake.iterdir() if p.is_dir() and START <= p.name <= END)
    manifest = json.loads((lake.parent / "manifest.json").read_bytes())
    dates = sorted(s["data_execucao"] for s in manifest["snapshots"] if START <= s["data_execucao"] <= END)
    if len(dates) != 65 or [f.name for f in folders] != dates or not all(map(ready.iso, dates)):
        raise ValueError("Recorte de 65 partições incoerente")
    result = {}
    for cls in ready.FILES:
        blocks = [b for f in folders if (b := read_day(f, cls)) is not None]
        if len(blocks) != (62 if cls == "acoes" else 65):
            raise ValueError("Número de universos inesperado")
        result[cls] = pd.concat(blocks, ignore_index=True)
    return result


def checked(cache, key):
    files = json.loads((cache / "psyche15/auditoria/hashes.json").read_bytes())
    expected = [h for k, h in files.items() if k.replace("\\", "/") == ".radar-cache/" + key]
    path = cache / key
    if expected != [sha256(path.read_bytes()).hexdigest()]:
        raise ValueError("SHA-256 divergente ou ausente em " + key)
    return path


def market(cache, days):
    path = checked(cache, "b3/prices.parquet")
    raw = pd.read_parquet(path, filters=[("Data", ">=", pd.Timestamp("2026-01-01"))],
                          columns=["Data", "Ticker", "ISIN", "QUATOT", b3.PRICE, b3.VOL])
    raw = raw.loc[raw.QUATOT.gt(0)]
    # Não extrapolar o último pregão disponível até a semana de 28/12.
    supported = [s for s in days if s <= raw.Data.max().date().isoformat()]
    frame = b3.panel(raw, supported).rename(columns={"Ticker": "ticker", "Data_Execucao": "data",
                                                   "ISIN": "isin", b3.PRICE: "preco_b3"})
    frame["pregao_b3"] = frame.Data.dt.strftime("%Y-%m-%d")
    frame["ticker"] = frame.ticker.astype("string")
    if set(frame.data) != set(supported) or not frame.pregao_b3.lt(frame.data).all():
        raise ValueError("Calendário de negociação sem suporte")
    return frame[KEY + ["isin", "preco_b3", "pregao_b3", "volume_2m", "volume_3m", "volume_120d"]]


def clean(frame):
    valid = frame.ticker.str.fullmatch(model.TICKER.pattern, na=False)
    repeated = frame.duplicated(KEY, keep=False) & valid
    return frame.loc[valid & ~repeated].copy(), int((~valid).sum()), int(repeated.sum())


def measure(x, y, kind, cls):
    # As tolerâncias maiores servem apenas para leitura. Não entram em screen().
    ok = x.notna() & y.notna()
    gap = (x - y).abs()
    threshold = y.abs() * .01 if kind == "liquidez" else .01 if kind == "preco" else .0001
    floor = model.FLOORS[cls][0] if kind == "liquidez" else 0.
    return dict(pares=len(x), comparaveis=int(ok.sum()), sem_v1=int(x.isna().sum()),
                sem_v2=int(y.isna().sum()), iguais=int(gap.le(1e-8).sum()),
                iguais_4_casas=int(x.round(4).eq(y.round(4))[ok].sum()),
                alem_escala=int(gap.gt(threshold + 1e-12).sum()),
                mediana=float(gap[ok].median()) if ok.any() else None,
                zero_v1_ausente_v2=int((x.eq(0) & y.isna()).sum()),
                positivo_v1_ausente_v2=int((x.gt(0) & y.isna()).sum()),
                muda_piso=int(((x.gt(floor) != y.gt(floor)) & ok).sum()))


def market_summary(v1, prices, cls):
    matched = v1.merge(prices, on=KEY, validate="1:1")
    field = "volume_2m" if cls == "acoes" else "volume_120d"
    dated = matched.cotacao.notna()
    out = dict(datas=int(matched.data.nunique()), sem_calendario=sorted(set(v1.data)-set(prices.data)),
               preco=measure(matched.preco, matched.preco_b3, "preco", cls),
               liquidez=measure(matched.liquidez, matched[field], "liquidez", cls),
               data_declarada=int(dated.sum()), data_igual=int(matched.cotacao.eq(matched.pregao_b3).sum()),
               data_anterior=int((matched.cotacao[dated] < matched.pregao_b3[dated]).sum()),
               data_posterior=int((matched.cotacao[dated] > matched.pregao_b3[dated]).sum()))
    if dated.any():
        same = matched.cotacao.eq(matched.pregao_b3)
        out["preco_na_mesma_sessao"] = measure(matched.preco[same], matched.preco_b3[same], "preco", cls)
        out["liquidez_tres_meses"] = measure(matched.liquidez, matched.volume_3m, "liquidez", cls)
    return out


def alternate(frame, cls, mode):
    """Troca somente observações pareadas. Preserva o veto e as lacunas técnicas da V2."""
    if mode not in MODES:
        raise ValueError("Cenário inválido")
    out = frame.copy()
    pair = frame.par
    if mode in ("preco", "ambos"):
        price = frame.preco_v1.where(frame.preco_v1 > 0)
        # Evita ruído de ponto flutuante e desempate artificial sem mudança de preço.
        changed = pair & ~price.eq(frame.preco)
        out.loc[changed, "preco"] = price
        if cls == "acoes":
            size = price * frame.acoes_declaradas * frame.fator_acoes * frame.escala
            ev = size + frame.dl
            out.loc[changed, "tamanho"] = size.where(frame.tamanho.notna())
            value = frame.ebit / ev.where(ev.gt(0))
        else:
            value = price * frame.fator_vpa / frame.vpa.where(frame.vpa.gt(0))
        out.loc[changed, "valor"] = value.where(frame.valor.notna())
        if mode == "preco":
            out.loc[changed, "dy"] = frame.dy * frame.preco / price
    if mode in ("dy", "ambos"):
        # DY V1 é a própria taxa publicada, sem criar um pagamento V1 hipotético.
        eligible = pair & frame.dy.notna() & frame.origem_dy.fillna("").ne("")
        out.loc[eligible, "dy"] = frame.dy_v1
        out.loc[eligible, "origem_dy"] = "sensibilidade_v1"
    return out


def coverage(frame, cls):
    """Somente sobre pares já conciliados com o painel de pesquisa.

    O preço observado na V1 só recalcula o valor onde havia insumos válidos
    na V2. A última coluna é uma comparação numérica de taxas agregadas,
    nunca prova de consulta, identidade ou conhecimento dos eventos.
    """
    if not frame.par.all():
        raise ValueError("Cobertura requer pares")
    repriced = alternate(frame, cls, "preco")
    valid = np.isfinite(repriced[["valor", "qualidade", "solidez"]].astype(float))
    three = valid.all(axis=1)
    price = frame.preco_v1.gt(0) & np.isfinite(frame.preco_v1)
    dy = frame.dy_v1.gt(0) & np.isfinite(frame.dy_v1)
    candidate = price & three & dy
    same = candidate & frame.preco.eq(frame.preco_v1)
    strict = same & frame.dy_estrito.gt(0) & np.isfinite(frame.dy_estrito)
    return dict(pares=len(frame), preco_positivo=int(price.sum()),
                **{k: int(valid[k].sum()) for k in valid.columns},
                tres_numericos=int((three & price).sum()),
                dy_agregado_positivo=int(dy.sum()), quatro_nominais=int(candidate.sum()),
                tambem_preco_igual=int(same.sum()), tambem_dy_estrito_positivo=int(strict.sum()),
                tambem_dy_dentro_de_1pb=int((strict & (frame.dy_estrito-frame.dy_v1).abs().le(.0001 + 1e-12)).sum()),
                quatro_com_evidencia_v1=False)


def screen(frame, cls, day):
    block = frame[sorted(model.REQUIRED)].astype(object)
    return model.screen(block.where(block.notna(), None).to_dict("records"), cls, day)


def changed(a, b):
    if a is None or b is None:
        return a != b
    return abs(a - b) > 1e-8


def effect(before, after):
    old = {r["ticker"]: (i, r["score"]) for i, r in enumerate(before["top"])}
    new = {r["ticker"]: (i, r["score"]) for i, r in enumerate(after["top"])}
    common = set(old) & set(new)
    gap = [abs(old[t][1] - new[t][1]) for t in sorted(common)]
    return Counter(datas=1, base=after["funil"]["base"], aprovados=after["funil"]["aprovados"],
                   inicio=len(old), fim=len(new), comuns=len(common), entradas=len(new.keys()-old.keys()),
                   saidas=len(old.keys()-new.keys()), lista_muda=int(set(old) != set(new)),
                   ordem_muda=int(list(old) != list(new)), mesmo_lugar=sum(old[t][0] == new[t][0] for t in common),
                   mesma_nota=sum(x <= 1e-8 for x in gap), erro_nota=sum(gap),
                   corte15_muda=int(changed(before["corte15"], after["corte15"])),
                   cortes_mudam=sum(changed(before["fatores"][k]["corte"], after["fatores"][k]["corte"])
                                    for k in model.KEYS),
                   quartis_mudam=sum(changed(a, b) for k in model.KEYS for a, b in zip(
                       before["fatores"][k]["quartis"], after["fatores"][k]["quartis"])))


def compare_group(v1, panel, prices, reference, cls, *, daily=False, examples=False):
    unique, invalid, duplicates = clean(v1)
    days = sorted(set(v1.data) & set(panel.data))
    if not days:
        raise ValueError("Sem datas em comum")
    left = unique.loc[unique.data.isin(days), KEY + list(FACTS)]
    right = panel.loc[panel.data.isin(days)].copy()
    right = right.merge(prices, on=KEY + ["isin"], how="left", validate="1:1")
    day_price = right["dia_preco" if cls == "acoes" else "pregao"]
    volume = right["volume_2m" if cls == "acoes" else "volume_120d"]
    if (not right.pregao_b3.eq(day_price).all() or not right.preco.eq(right.preco_b3).all()
            or not np.allclose(right.liquidez, volume, rtol=1e-10, atol=.001, equal_nan=True)):
        raise ValueError("Pregão, preço ou volume do painel diverge do COTAHIST")
    full = right.merge(left.assign(par=True), on=KEY, how="left", suffixes=("", "_v1"), validate="1:1")
    full["par"] = full.par.eq(True)
    joint = full.loc[full.par]

    def comparisons(matched):
        return {k: measure(matched[k + "_v1" if k != "dy_estrito" else "dy_v1"], matched[k], k, cls)
                for k in (*FACTS, "dy_estrito")}

    fields = comparisons(joint)
    result = dict(datas_v1=int(v1.data.nunique()), linhas_v1=len(v1), invalidos=invalid,
                  ambiguos=duplicates, mercado=market_summary(unique, prices, cls),
                  datas_comuns=len(days), primeira=days[0], ultima=days[-1], v1_unicos=len(left),
                  candidatos_v2=len(right), comuns=len(joint), so_v1=len(left)-len(joint),
                  so_v2=len(right)-len(joint), campos=fields, cobertura=coverage(joint, cls), cenarios={})
    details, final = {}, {}
    for day, frame in full.groupby("data"):
        ref = reference[day]
        original = screen(frame, cls, day)
        if original != ref[cls]:
            raise ValueError(f"Divergência no cenário V2 principal de {cls} em {day}")
        common = frame.loc[frame.par]
        if common.empty:
            raise ValueError("Sem pares no sinal")
        rows = {}
        controls = {}
        for label, group in [("total", frame), ("comuns", common)]:
            for variant in ("principal", "estrito"):
                block = group if variant == "principal" else group.assign(dy=group.dy_estrito)
                base = original if block is frame else screen(block, cls, day)
                if label == "total" and variant == "estrito":
                    stress = ref["auditoria"]["sensibilidade"][cls]
                    if not all(base["funil"][k] == v for k, v in stress.items()):
                        raise ValueError("Sensibilidade estrita divergente")
                tag = f"{variant}_{label}"
                if label == "total":
                    controls[variant] = base
                # O efeito de somente restringir o universo usa o mesmo critério de DY.
                rows[tag] = effect(original if label == "total" else controls[variant], base)
                capture = examples and label == "total" and day == "2026-12-21"
                if capture:
                    final[variant] = base["top"]
                for mode in MODES:
                    alt = screen(alternate(block, cls, mode), cls, day)
                    rows[f"{tag}_{mode}"] = effect(base, alt)
                    if capture and variant == "principal":
                        final[mode] = alt["top"]
        for scenario, counts in rows.items():
            result["cenarios"].setdefault(scenario, Counter()).update(counts)
        if daily:
            details[day] = dict(pares=len(common), candidatos=len(frame),
                                campos=comparisons(common), cobertura=coverage(common, cls), cenarios=rows)
    for counts in result["cenarios"].values():
        counts["erro_medio_nota"] = counts["erro_nota"] / counts["comuns"] if counts["comuns"] else None
    if daily:
        result["por_sinal"] = details
    if examples and days[-1] == "2026-12-21":
        subset = joint.loc[joint.data.eq(days[-1]) & joint.ticker.isin(CASES[cls])]
        columns = KEY + ["pregao_b3", "preco_v1", "preco", "liquidez_v1", "liquidez", "dy_v1",
                         "dy", "dy_estrito", "especiais_excluidos", "motivo"]
        examples_df = subset[columns].astype(object)
        result["exemplos_privados"] = examples_df.where(examples_df.notna(), None).to_dict("records")
        for example in result["exemplos_privados"]:
            for mode, selection in final.items():
                example[mode + "_top15"] = next(
                    (dict(posicao=i, nota=row["score"]) for i, row in enumerate(selection, 1)
                     if row["ticker"] == example["ticker"]), None)
    return result


def audit(*, daily=False, examples=False, lake=ready.LAKE, cache=CACHE):
    loaded = snapshots(lake)
    sim = json.loads(checked(cache, "psyche15/preview/data/psyche15/simulacao.json").read_bytes())
    if (sim["origem"] != model.TRIAL or sim["versao"] != model.VERSION
            or sim["metodo"] != model.fingerprint()):
        raise ValueError("Método de simulação incompatível")
    prices = market(cache, sorted(set(loaded["fiis"].data)))
    result = dict(publicavel=False, modo="sensibilidade_privada", vazias_acoes=sorted(EMPTY), grupos={})
    for cls, records in loaded.items():
        path = checked(cache, f"psyche15/auditoria/pre_score_{cls}.parquet")
        panel = pd.read_parquet(path)
        if sorted(panel.data.unique()) != sorted(sim["datas"]) or panel.duplicated(KEY).any():
            raise ValueError("Painel V2 inconsistente")
        for regime, group in records.groupby("regime"):
            result["grupos"][regime] = compare_group(group, panel, prices, sim["datas"], cls,
                                                       daily=daily, examples=examples)
    return result


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--datas", action="store_true", help="Incluir diagnóstico agregado por sinal")
    cli.add_argument("--casos", action="store_true", help="Mostrar exemplos privados de 21/12")
    args = cli.parse_args()
    print(json.dumps(audit(daily=args.datas, examples=args.casos), ensure_ascii=False,
                     allow_nan=False, indent=2))

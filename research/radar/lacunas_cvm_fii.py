"""Diagnóstico local das lacunas de REND. Não estima ou preenche proventos."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.radar import fiis as f, proventos as p

CACHE = Path(".radar-cache/lacunas")
KEY = [p.DATE, "FUNDOS", "ISIN"]
REPORT = [*f.KEY, "Data_Entrega", "ISIN"]
IDENTITY = ["FUNDOS", "ISIN", "ref"]
STATUSES = ["positivo", "zero", "invalido", "ambiguo", "pre_inicio", "sem_informe"]
FLAGS = ["revisados", "retidos", "fiagro", "amortizacao_cvm", "amortizacao_g20",
         "entrega_posterior", "posterior_sem_v1", "entrega_no_dia"]


def load_reports():
    hashes = pd.read_csv(p.OUTPUT / "fiis_arquivos.csv").set_index("arquivo").sha256
    frames = []
    for period, name, _ in f.archives(2017, 2026):
        if period not in {"mensal", "fiagro"}:
            continue
        path = f.CACHE / name
        if p.replay.digest(path) != hashes.loc[name]:
            raise ValueError(f"Versão CVM diferente do inventário em {name}")
        data = f.report(path, period)
        if period == "mensal":
            start = f.read_part(path, "_geral_", REPORT + ["Data_Funcionamento"])
            start = f.normalize(start, [])
            start["Data_Funcionamento"] = pd.to_datetime(start.Data_Funcionamento)
            data = data.merge(start.drop_duplicates(REPORT, keep=False), how="left",
                              on=REPORT, validate="m:1")
        frames.append(data.assign(fonte=period, retidos=False))
    retained = f.CACHE / "versoes_retidas.parquet"
    if retained.exists():
        frames.append(pd.read_parquet(retained).assign(fonte="mensal", retidos=True))
    else:
        print("Sem capturas antigas. O diagnóstico de disponibilidade pode mudar.")
    reports = pd.concat(frames, ignore_index=True)
    # Cada versão vale a partir do dia seguinte à entrega. Uma nova entrega
    # encerra a anterior mesmo quando a revisão troca ou omite o ISIN.
    reports["mes"] = reports.Data_Referencia.dt.to_period("M")
    group = ["CNPJ", "fonte", "mes"]
    reports = reports.dropna(subset=[*group, "Data_Entrega", "Versao"])
    reports = reports.sort_values([*group, "Data_Entrega", "Versao"])
    reports["proxima"] = reports.groupby(group).Data_Entrega.shift(-1)
    return reports


def event_months(rows, docs):
    """Mesmo vínculo do painel. Conta a presença do tipo, inclusive parcelas em dúvida."""
    events = []
    for ticker, isin, code, linked in rows[IDENTITY + ["vinculo"]].drop_duplicates().itertuples(index=False):
        name = ticker
        if name not in docs and name.endswith("11B") and docs.get(name[:-1], {}).get("isin") == isin:
            name = name[:-1]
        doc = docs.get(name)
        if p.matches(doc, ticker, isin, code, False) != linked:
            raise ValueError(f"Vínculo diferente do painel em {ticker}")
        if not linked:
            continue
        for e in p.supplement(doc, isin)["proventos"]:
            if e["tipo"] in {"REND", "AMORT"}:
                events.append((ticker, isin, code, e["dataCom"][:7], e["tipo"] == "REND",
                               e["tipo"] == "REND" and "id_fnet" not in e, e["tipo"] == "AMORT"))
    keys = [*IDENTITY, "mes"]
    table = pd.DataFrame(events, columns=keys + ["rend", "rend_g20", "amortizacao_g20"])
    table["mes"] = pd.PeriodIndex(table.mes, freq="M")
    return table.groupby(keys, as_index=False).any()


def expand(rows, reports, events):
    """Um registro por mês civil anterior ao sinal, sem incluir o mês em curso."""
    starts = reports.loc[~reports.ambiguo, REPORT + ["Data_Funcionamento"]]
    rows = rows.merge(starts.drop_duplicates(REPORT, keep=False), on=REPORT, how="left", validate="m:1")
    rows["dia"] = pd.to_datetime(rows[p.DATE])
    if rows.Data_Entrega.ge(rows.dia).any() or rows.Data_Referencia.dt.to_period("M").ge(
            rows.dia.dt.to_period("M")).any():
        raise ValueError("Informe de partida indisponível na data")
    rows["inicio"] = rows.Data_Funcionamento.where(rows.Data_Funcionamento.le(rows.dia))
    fields = ["dia", "inicio", *IDENTITY, "CNPJ", "vinculo", "demais_pisos"]
    grid = rows[fields].loc[rows.index.repeat(12)].rename_axis("i").reset_index()
    grid["mes"] = grid.dia.dt.to_period("M") - np.tile(np.arange(12, 0, -1), len(rows))
    grid = grid.merge(events, how="left", on=[*IDENTITY, "mes"], validate="m:1")
    for col in ["rend", "rend_g20", "amortizacao_g20"]:
        grid[col] = grid[col].eq(True)
    if grid.groupby("i").rend.sum().loc[rows.motivo.eq("menos_de_12_meses")].ge(12).any():
        raise ValueError("As janelas divergem do painel")
    return grid


def visible(table):
    return table.Data_Entrega.lt(table.dia) & (table.proxima.isna() | table.proxima.ge(table.dia))


def diagnose(grid, reports):
    """Não aceita CNPJ sem ISIN correspondente, conflito de regimes ou ISIN reutilizado."""
    grid = grid.reset_index(drop=True).rename_axis("j").reset_index()
    key = ["CNPJ", "mes"]
    clock = ["Data_Entrega", "proxima"]
    candidates = grid[["j", "ISIN", "dia", "mes"]].merge(
        reports[["ISIN", "mes", *clock]], on=["ISIN", "mes"])
    hits = candidates.loc[visible(candidates)].groupby("j").size()
    fields = [*key, *clock, "ISIN", "Versao", "ambiguo", "DY_CVM", "retidos", "fonte",
              "Percentual_Amortizacao_Cotas_Mes"]
    pending = grid[["j", "dia", *key]].merge(reports[fields], on=key)
    live = pending.loc[visible(pending)].copy()
    live["ambiguo"] |= live.j.duplicated(keep=False)
    current = live.drop_duplicates("j").set_index("j")
    no_report = ~grid.j.isin(current.index)
    current = current.reindex(grid.index)
    correct = current.ISIN.eq(grid.ISIN).fillna(False) & hits.reindex(grid.index).eq(1)
    valid = correct & current.ambiguo.eq(False)
    value = current.DY_CVM
    before = grid.mes.lt(grid.inicio.dt.to_period("M"))
    grid["estado"] = np.select(
        [no_report & before, no_report, ~valid | before, value.eq(0), value.gt(0) & np.isfinite(value)],
        ["pre_inicio", "sem_informe", "ambiguo", "zero", "positivo"], default="invalido")
    grid["revisados"] = valid & current.Versao.gt(1)
    grid["retidos"] = valid & current.retidos.eq(True)
    grid["fiagro"] = valid & current.fonte.eq("fiagro")
    grid["amortizacao_cvm"] = valid & current.Percentual_Amortizacao_Cotas_Mes.gt(0)
    # Somente auditoria posterior. Estes campos nunca entram no diagnóstico no corte.
    future = pending.loc[pending.Data_Entrega.ge(pending.dia)]
    first = future.sort_values(["Data_Entrega", "Versao"]).drop_duplicates("j").set_index("j").reindex(grid.index)
    grid["entrega_posterior"] = no_report & first.Data_Entrega.notna()
    grid["posterior_sem_v1"] = no_report & first.Versao.gt(1)
    grid["entrega_no_dia"] = no_report & first.Data_Entrega.eq(first.dia)
    grid["grupo"] = np.select([~grid.vinculo, grid.rend, grid.amortizacao_g20],
                              ["sem_vinculo", "com_rend", "so_amort_sem_rend"], default="sem_rend")
    return grid


def summarize(rows, grid):
    result = rows[KEY + ["CNPJ", "demais_pisos", "motivo", "vinculo"]].copy()
    sums = grid.groupby("i")[["rend_g20", "rend"]].sum().where(result.vinculo).astype("Int8")
    result[["meses_rend_g20", "meses_rend"]] = sums
    result["meses_sem_rend"] = 12 - result.meses_rend
    target = grid.loc[~grid.rend]
    counts = pd.crosstab(target.i, target.estado).reindex(columns=STATUSES, fill_value=0)
    detail = counts.join(target.groupby("i")[FLAGS].sum()).add_prefix("meses_")
    result = result.join(detail.reindex(result.index, fill_value=0).astype("int8"))
    result["meses_examinados"] = result.meses_sem_rend.fillna(12)
    if not result.filter(items=["meses_" + s for s in STATUSES]).sum(axis=1).eq(result.meses_examinados).all():
        raise ValueError("Há meses sem diagnóstico")
    conditions = [result.meses_examinados.eq(0), result.meses_positivo.gt(0),
                  result.meses_zero.eq(result.meses_examinados), result.meses_pre_inicio.gt(0),
                  result.meses_ambiguo.gt(0), result.meses_invalido.gt(0)]
    labels = ["doze_meses_com_rend", "dy_positivo", "todos_zero", "inicio_recente",
              "identidade_ambigua", "dy_invalido"]
    result["classificacao_cvm"] = np.select(conditions, labels, default="sem_informe")
    no_link = ~result.vinculo
    result.loc[no_link, "classificacao_cvm"] = "sem_vinculo_" + result.loc[no_link, "classificacao_cvm"]
    return result


def main():
    docs, digest = p.read_archive(p.BASE / "g20.zip")
    manifest = json.loads((p.OUTPUT / "proventos_manifesto.json").read_text(encoding="utf8"))
    if digest != manifest["hash_conteudo"]:
        raise ValueError("Revisão de proventos divergente")
    panel = pd.read_parquet(p.BASE / "fiis.parquet")
    rows = panel.loc[panel.segunda & panel.bruto.isna()].reset_index(drop=True)
    if rows.duplicated(KEY).any():
        raise ValueError("Chave semanal duplicada")
    rows["demais_pisos"] = p.without_yield(rows, "fiis", p.load_config())
    reports = load_reports()
    grid = diagnose(expand(rows, reports, event_months(rows, docs)), reports)
    result = summarize(rows, grid)
    CACHE.mkdir(parents=True, exist_ok=True)
    result.to_parquet(CACHE / "cvm_fii.parquet", index=False)
    for scope, subset in [("todos", False), ("pisos", True)]:
        block = result.loc[result.demais_pisos] if subset else result
        months = grid.loc[grid.demais_pisos] if subset else grid
        groups = block.groupby(["motivo", "classificacao_cvm"])
        stats = groups.agg(pares=("ISIN", "size"), isins=("ISIN", "nunique"))
        stats.join(groups[["meses_" + c for c in STATUSES + FLAGS]].sum()).to_csv(
            p.OUTPUT / f"lacunas_cvm_fii_{scope}.csv")
        keys = ["grupo", "estado"]
        obs = months.drop_duplicates(["ISIN", "CNPJ", "mes", *keys])
        grouped = months.groupby(keys)
        stats = grouped.agg(meses_janela=("ISIN", "size"), isins=("ISIN", "nunique"))
        stats["competencias_distintas"] = obs.groupby(keys).size()
        stats.join(grouped[FLAGS].sum()).to_csv(p.OUTPUT / f"lacunas_cvm_fii_meses_{scope}.csv")
        print(scope, len(block), block.classificacao_cvm.value_counts().to_dict())
    result.loc[result.demais_pisos].groupby([p.DATE, "classificacao_cvm"]).size().unstack(
        fill_value=0).to_csv(p.OUTPUT / "lacunas_cvm_fii_semanas.csv")


if __name__ == "__main__":
    main()

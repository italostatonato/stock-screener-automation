"""Audita os universos V1 sem alimentar a V2, publicar, coletar ou alterar o lake."""
from __future__ import annotations

import argparse
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src import psyche15 as model

LAKE = ROOT / "data/lake/snapshots"
START = "2026-08-31"
FILES = {"acoes": "acoes_universe.parquet", "fiis": "fii_universe.parquet"}
TICKER = {"acoes": "Ação", "fiis": "FUNDOS"}
# Sem equivalência presumida. A coluna de nota ou Status da V1 não entra em nenhuma máscara.
FIELDS = {
    "acoes": {"preco": "Preço", "liquidez": "Volume Diário Médio (3 meses)",
              "tamanho": "Market Cap Empresa", "valor": "EV/EBIT", "qualidade": "ROInvC",
              "solidez": "Passivo/Patrimônio Líquido", "dy": "Dividend Yield"},
    "fiis": {"preco": "PREÇO ATUAL (R$)", "liquidez": "LIQUIDEZ DIÁRIA (R$)",
             "tamanho": "PATRIMÔNIO LÍQUIDO", "valor": "P/VP", "dy": "DY (12M) ACUMULADO",
             "dy_medio_mensal": "DY (12M) MÉDIA", "vpa": "VPA"},
}
BLOCKERS = {
    "comuns": ["CNPJ e ISIN históricos por classe", "pregão, unidade e calendário",
               "referência, entrega e versão dos saldos", "eventos regulares, ajustes e origem do DY"],
    "acoes": ["EBIT operacional de 12 meses", "quantidade e escala de ações", "EV, capital investido e DL/PL"],
    "fiis": ["ativo e PL da mesma competência", "caixa financeiro reconciliado de quatro trimestres",
             "vínculo e atualização para o DY estrito", "identificação temporal da classe FIAGRO"],
}


def iso(day):
    try:
        return date.fromisoformat(day).isoformat() == day
    except (TypeError, ValueError):
        return False


def read_snapshot(folder, cls):
    """Caminhos fixos. Nunca seguir um path recebido do manifesto."""
    manifest = json.loads((folder / "manifest.json").read_bytes())
    if manifest["data_execucao"] != folder.name or manifest["layer"] != "lake_snapshot":
        raise ValueError("manifesto")
    name = FILES[cls]
    entry, = [r for r in manifest["files"] if r["name"] == name]
    path = folder / name
    if sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
        raise ValueError("integridade")
    df = pd.read_parquet(path)
    if (df.empty or df.shape != (entry["rows"], entry["columns"]) or not df.columns.is_unique
            or not df.Data_Execucao.eq(folder.name).fillna(False).all() or TICKER[cls] not in df):
        raise ValueError("universo")
    return df


def numbers(df, field):
    if field not in df:
        return pd.Series(np.nan, index=df.index)
    s = pd.to_numeric(df[field], errors="coerce").astype(float)
    return s.where(np.isfinite(s))


def mapped(df, cls):
    data = pd.DataFrame({"data": df.Data_Execucao,
                         "ticker": df[TICKER[cls]].astype("string").str.strip().str.upper()})
    for field, name in FIELDS[cls].items():
        data[field] = numbers(df, name)
    if cls == "acoes":
        data["valor"] = 1 / data.valor.where(data.valor.ne(0))
    return data


def summarize(df, cls):
    proxy = mapped(df, cls)
    valid = proxy.ticker.str.fullmatch(model.TICKER.pattern, na=False)
    unique = ~proxy.duplicated(["data", "ticker"], keep=False)
    liquid, size = model.FLOORS[cls]
    floor = valid & unique & proxy.preco.gt(0) & proxy.liquidez.gt(liquid) & proxy.tamanho.gt(size)
    row = {"linhas": len(df), "codigos": int(proxy.loc[valid, "ticker"].nunique()),
           "sem_codigo_valido": int((~valid).sum()), "linhas_ambiguas": int((~unique & valid).sum()),
           "campos_v1_ausentes": sorted(set(FIELDS[cls].values()) - set(df)),
           "campos_v2_sem_coluna": sorted(model.REQUIRED - {"data", "ticker"} - set(FIELDS[cls]) - set(df)),
           "campos_v2_aproximados": sorted(set(FIELDS[cls]) & model.REQUIRED),
           "campos": {}, "pisos_nominais": int(floor.sum()),
           "dy_nominal_positivo_apos_pisos": int((floor & proxy.dy.gt(0)).sum())}
    for key, source in FIELDS[cls].items():
        s = numbers(df, source)
        row["campos"][source] = dict(finitos=int(s.count()), nulos_ou_invalidos=int(s.isna().sum()),
                                     zeros=int(s.eq(0).sum()), pct_nulos=round(100 * s.isna().mean(), 4))
    if cls == "acoes":
        row["fundamentus"] = int(df.get("Fonte Dados", pd.Series(dtype=str)).eq(
            "Fundamentus (tabela pública)").sum())
        row["empresa_repete_codigo"] = int(df.Empresa.eq(df[TICKER[cls]]).sum()) if "Empresa" in df else 0
        row["inverso_ev_ebit"] = int(proxy.valor.notna().sum())
    return row


def read_comparison(base, cls):
    name = f"pre_score_{cls}.parquet"
    source = next((p for p in (base / "auditoria" / name, base / name, base / f"{cls}.parquet")
                   if p.is_file()), None)
    if source is None:
        raise FileNotFoundError(cls)
    digest = sha256(source.read_bytes()).hexdigest()
    hashes = source.parent / "hashes.json"
    if hashes.is_file():
        known = json.loads(hashes.read_bytes())
        if [h for k, h in known.items() if k.replace("\\", "/").split("/")[-1] == source.name] != [digest]:
            raise ValueError("hash_pre_score")
    fields = model.REQUIRED | {"dy_estrito"}
    panel = pd.read_parquet(source)
    if not fields.issubset(panel):
        raise ValueError("contrato_pre_score")
    panel = panel[sorted(fields | ({"defasado_g20", "vinculo_estrito"} & set(panel)))]
    if (panel.empty or panel.duplicated(["data", "ticker"]).any() or panel.ticker.isna().any()
            or not all(iso(day) for day in panel.data.unique())):
        raise ValueError("painel_local")
    return panel, digest


def compare(df, cls, panel):
    left = mapped(df, cls)
    left = left.loc[left.ticker.str.fullmatch(model.TICKER.pattern, na=False)].drop_duplicates(
        ["data", "ticker"], keep=False)
    days = sorted(set(left.data) & set(panel.data))
    if not days:
        return {"datas": 0}
    left = left[left.data.isin(days)]
    right = panel[panel.data.isin(days)]
    matched = left.merge(right, on=["data", "ticker"], validate="1:1", suffixes=("_v1", "_v2"))
    result = dict(datas=len(days), v1_unicos=len(left), v2=len(right), pares=len(matched),
                  so_v1=len(left)-len(matched), so_v2=len(right)-len(matched), campos={})
    for key in ("preco", "liquidez", "tamanho", *model.KEYS, "dy_estrito"):
        if key != "dy_estrito" and key not in FIELDS[cls]:
            continue
        x = matched["dy_v1" if key == "dy_estrito" else key + "_v1"]
        y = matched["dy_estrito" if key == "dy_estrito" else key + "_v2"]
        difference = (x-y).abs()
        error = difference.dropna()
        # Escalas de leitura, sem declarar paridade. Um centavo, 1% do valor V2 ou 0,0001.
        tolerance = (y.abs() * .01 if key in {"liquidez", "tamanho"} else .01 if key == "preco" else .0001)
        result["campos"][key] = dict(com_valor_em_ambos=len(error), divergentes=int(error.gt(1e-8).sum()),
                                     acima_da_escala=int((difference > tolerance + 1e-12).sum()),
                                     erro_absoluto_mediano=float(error.median()) if len(error) else None,
                                     sem_v1=int(x.isna().sum()), sem_v2=int(y.isna().sum()),
                                     zero_v1_ausente_v2=int((x.eq(0) & y.isna()).sum()))
        if key in {"preco", "liquidez", "tamanho", "dy", "dy_estrito"}:
            cut = dict(zip(["liquidez", "tamanho"], model.FLOORS[cls])).get(key, 0)
            result["campos"][key]["mudanca_no_piso"] = int((x.gt(cut) != y.gt(cut)).loc[error.index].sum())
    result["dy_v2"] = int(right.dy.notna().sum())
    result["dy_v2_estrito"] = int(right.dy_estrito.notna().sum())
    result["dy_sem_estrito"] = int((right.dy.notna() & right.dy_estrito.isna()).sum())
    if cls == "fiis" and {"defasado_g20", "vinculo_estrito"}.issubset(right):
        lost = right[right.dy.notna() & right.dy_estrito.isna()]
        result["dy_restrito_fii"] = dict(
            so_defasagem=int((lost.defasado_g20 & lost.vinculo_estrito).sum()),
            so_vinculo=int((~lost.defasado_g20 & ~lost.vinculo_estrito).sum()),
            ambos=int((lost.defasado_g20 & ~lost.vinculo_estrito).sum()))
    # Medir o custo da restrição no próprio painel. Nunca calcular quartis na interseção.
    for column, label in [("dy", "principal"), ("dy_estrito", "estrito")]:
        rows = []
        for day, group in right.groupby("data"):
            block = group.assign(dy=group[column]).astype(object)
            inputs = block.where(block.notna(), None).to_dict("records")
            rows.append(model.screen(inputs, cls, day)["funil"])
        result[label] = {key: sum(r[key] for r in rows) for key in ["base", "aprovados", "selecionados"]}
    return result


def audit(lake=LAKE, *, weekly=False, comparison=None, minimum=None):
    report = dict(metodo=model.VERSION, modo="semanal" if weekly else "historico", pronto=False,
                  publicavel=False, pendencias=BLOCKERS, erros=[], datas=[], classes={})
    if not lake.is_dir():
        report["erros"].append("lake_ausente")
        return report
    folders = [p for p in sorted(lake.iterdir()) if p.is_dir() and p.name >= START and iso(p.name)]
    if weekly:
        folders = folders[-1:]
    report["datas"] = [p.name for p in folders]
    if not folders:
        report["erros"].append("sem_particoes")
        return report
    if minimum and (not iso(minimum) or folders[-1].name < minimum):
        report["erros"].append("particao_defasada")
    for cls in FILES:
        out = report["classes"][cls] = {"por_data": {}}
        frames = []
        for folder in folders:
            try:
                frame = read_snapshot(folder, cls)
                item = summarize(frame, cls)
                if item["campos_v1_ausentes"] or not item["campos"][FIELDS[cls]["preco"]]["finitos"]:
                    report["erros"].append(f"{cls}/{folder.name}/campos_v1")
                out["por_data"][folder.name] = item
                frames.append(frame)
            except Exception as exc:
                report["erros"].append(f"{cls}/{folder.name}/universo/{type(exc).__name__}")
        if not frames:
            continue
        observed = pd.concat(frames, ignore_index=True)
        out["total"] = summarize(observed, cls)
        if comparison is not None:
            try:
                panel, digest = read_comparison(comparison, cls)
                out["sha256_pre_score"] = digest
                out["comparacao"] = compare(observed, cls, panel)
                common = set(panel.data)
                out["por_data_pareada"] = {day: compare(frame, cls, panel)
                                          for day, frame in observed.groupby("Data_Execucao")
                                          if day in common}
            except Exception as exc:
                report["erros"].append(f"{cls}/comparacao/{type(exc).__name__}")
    return report


def summary(report):
    days = report["datas"]
    title = "Diagnóstico incompleto" if report["erros"] else "Fontes V2 pendentes"
    lines = [f"### Psyche 15 • {title}", ""]
    if days:
        lines.append(f"Coleta do lake de {days[0]}." if len(days) == 1 else
                     f"{len(days)} coletas do lake entre {days[0]} e {days[-1]}.")
    for cls, label in [("acoes", "Ações"), ("fiis", "FIIs")]:
        row = report["classes"].get(cls, {}).get("total")
        if row:
            lines.append(f"- {label} com {row['linhas']} registros V1 e {row['pisos_nominais']} acima dos "
                         f"pisos nominais. Há {len(row['campos_v2_sem_coluna'])} campos sem correspondente "
                         f"e {len(row['campos_v2_aproximados'])} sem equivalência comprovada.")
    lines += ["", "A coleta atual não autoriza a publicação da V2. Faltam identidade histórica, datas de entrega, "
              "eventos, reconciliação do EBIT e caixa dos FIIs. O DY estrito dos FIIs exige vínculo e atualização."]
    if report["erros"]:
        lines.append("Falhas de diagnóstico • " + ", ".join(report["erros"]))
    return "\n".join(lines) + "\n"


def main(args=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weekly", action="store_true", help="Só a partição mais recente")
    parser.add_argument("--minimum-date", help="Detecta lake antigo sem escolher uma data anterior")
    parser.add_argument("--compare", type=Path, help="Diretório local dos painéis pré-score opcionais")
    parser.add_argument("--json", type=Path, help="Destino do relatório agregado, fora de docs/ e data/")
    opts = parser.parse_args(args)
    report = audit(weekly=opts.weekly, comparison=opts.compare, minimum=opts.minimum_date)
    if opts.json:
        target = opts.json.resolve()
        if target.suffix != ".json" or any(target.is_relative_to(ROOT / d) for d in ["docs", "data"]):
            parser.error("Escolha um arquivo .json fora de docs/ e data/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf8")
    text = summary(report)
    print(text)
    if opts.weekly and os.getenv("GITHUB_STEP_SUMMARY"):
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a", encoding="utf8") as stream:
            stream.write(text)
    # Bloqueio de publicação é esperado. Somente falha na auditoria sinaliza erro ao operador.
    return int(bool(report["erros"]))


if __name__ == "__main__":
    raise SystemExit(main())

"""Evidência privada da V2. Nunca chama o screener, o exportador ou o append."""
from __future__ import annotations

import argparse
from datetime import date, datetime, time, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from research.radar import psyche_cvm_semanal as cvm, psyche_ipe as ipe
from scripts import psyche15_readiness as readiness
from src import psyche15 as model
from src.raw_archive import RawArchive

BR = ZoneInfo("America/Sao_Paulo")
ROOT = Path(__file__).resolve().parents[1]
NOTICE = ("https://b3.com.br/pt_br/noticias/"
          "confira-o-funcionamento-da-b3-nos-feriados-de-natal-e-ano-novo.htm")
ASSETS = ("acoes", "fiis")


def iso_now():
    return datetime.now(timezone.utc).isoformat()


def file_record(path):
    if not path.is_file() or path.is_symlink() or not path.stat().st_size:
        raise ValueError("Arquivo inexistente ou inválido")
    return dict(bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest())


def clock(day, started, ended):
    """O horário de fechamento vale só para este caso com calendário documentado."""
    info = dict(corte_avisos_exclusivo=datetime.combine(day, time.min, BR).isoformat(),
                inicio_utc=started, fim_utc=ended, pregao_preco_esperado=None,
                pregao_preco_comprovado=None, janela="nao_verificada")
    if not started or not ended:
        return info
    start, end = [datetime.fromisoformat(t) for t in (started, ended)]
    if not start.tzinfo or not end.tzinfo or end < start:
        raise ValueError("Intervalo da coleta inválido")
    start, end = start.astimezone(BR), end.astimezone(BR)
    if start.date() != day or end.date() != day:
        info["janela"] = "outra_data"
    elif day == date(2027, 1, 4):
        info["calendario"] = NOTICE
        if end.hour < 18:
            info.update(janela="antes_do_fechamento_04_01", pregao_preco_esperado="2026-12-30")
        else:
            info["janela"] = ("apos_fechamento_outro_sinal" if start.hour >= 18
                              else "atravessou_fechamento_nao_reutilizar_sinal")
    return info


def parent(day, run, attempt, root=ROOT, *, committed=False):
    """Um push, republicação ou retry sem os dois envelopes não é nova observação."""
    if not all(re.fullmatch("[1-9][0-9]*", v or "") for v in (run, attempt)):
        raise ValueError("Execução sem identificação")
    folder = root / "data/raw-archive" / str(day) / f"{run}-{attempt}"
    if not folder.is_dir():
        return None
    paths = [folder / f"{cls}.zip.cms" for cls in ASSETS]
    files = {p.name: file_record(p) for p in paths}
    result = dict(run=run, attempt=attempt, metodo="TOP20", envelopes=files)
    if committed:
        def git(*args):
            return subprocess.check_output(["git", *args], cwd=root)
        rel = [p.relative_to(root).as_posix() for p in paths]
        revision = git("log", "-1", "--diff-filter=A", "--format=%H", "--", *rel).decode().strip()
        if not re.fullmatch("[a-f0-9]{40}", revision):
            raise ValueError("Sem commit da coleta")
        for name in [*rel, f"data/lake/snapshots/{day}/manifest.json", f"docs/data/{day}.json"]:
            committed_bytes = git("show", f"{revision}:{name}")
            local_bytes = (root / name).read_bytes()
            if name.endswith(".json"):
                local_bytes = local_bytes.replace(b"\r\n", b"\n")
                committed_bytes = committed_bytes.replace(b"\r\n", b"\n")
            if committed_bytes != local_bytes:
                raise ValueError("Arquivo posterior ao commit de origem")
        result["commit_dados"] = revision
    return result


def _ipe(day, inputs, logs):
    """Só triagem de documentos. Não inferir direitos a partir de entregas."""
    start = (pd.Timestamp(day) - pd.DateOffset(years=1)).date()
    tables, unavailable = [], []
    for y in range(start.year, day.year+1):
        try:
            buf = cvm.fetch("ipe", y, day, logs)
        except ValueError:
            if y == day.year and logs and logs[-1].get("http") == 404:
                unavailable.append(y)
                continue
            raise
        inputs[f"ipe-{y}.zip"] = buf.getvalue()
        with ZipFile(buf) as z:
            tables.append(ipe.read_table(z, "ipe", y))
    docs = pd.concat(tables, ignore_index=True)
    summary = ipe.resumo(docs, start, day)
    _, rel, other = ipe.categorias(docs, start, day)
    def issuers(x):
        return set(x.CNPJ_Companhia.str.replace(r"\D", "", regex=True))
    return dict(**summary, anos_ausentes=unavailable), issuers(rel), issuers(other)


def cross(day, cls, panel, lake, reports, announcements):
    """Mede interseção nominal. Nunca substitui o pregão do sinal ou a data-com."""
    if panel.empty or panel["id"].isna().any() or not panel["id"].str.fullmatch(r"\d{14}").all():
        raise ValueError("Painel CVM sem identidade")
    frame = panel.copy()
    for k in model.KEYS:
        if k not in frame:
            raise ValueError("Fator sem coluna")
    flags = pd.DataFrame({k: np.isfinite(pd.to_numeric(frame[k], errors="coerce").astype(float))
                          for k in model.KEYS})
    if flags[["valor", "dy"]].any().any():
        raise ValueError("CVM sem evidência de mercado não pode atribuir valor ou DY")
    totals = dict(linhas_cvm=len(frame), emissores_cvm=frame.id.nunique(),
                  calculaveis={k: int(flags[k].sum()) for k in model.KEYS},
                  qualidade_e_solidez=int((flags.qualidade & flags.solidez).sum()),
                  quatro_fatores=int(flags.all(axis=1).sum()), candidatos_v1=None,
                  ticker_comum=None, base_elegivel=None, aprovados=None, selecionados=None,
                  cortes=None, score=None, resultado="bloqueado_por_evidencia",
                  faltam=["preco_por_pregao", "liquidez", "negocios", "vinculo_cnpj_isin_ticker",
                          "ajustes", "consulta_integral_de_eventos", "versoes_no_corte"])
    if cls == "acoes":
        totals["faltam"].append("escala_acoes")
        for name, codes in (("relatorio_ipe", reports), ("outro_assunto_ipe", announcements)):
            frame[name] = frame.id.isin(codes) if codes is not None else None
            totals[name] = int(frame.loc[frame[name].eq(True), "id"].nunique()) if codes is not None else None
    if lake is not None:
        totals["candidatos_v1"] = len(lake)
        if cls == "acoes":
            quotes = readiness.mapped(lake, cls)[["ticker", "preco", "liquidez", "tamanho"]]
            quotes = quotes.drop_duplicates("ticker", keep=False).dropna(subset=["ticker"])
            quotes = quotes.rename(columns={k: "v1_"+k for k in ("preco", "liquidez", "tamanho")})
            if frame.ticker.isna().any() or frame.ticker.duplicated().any():
                raise ValueError("Ticker de ação ambíguo")
            frame = frame.merge(quotes, on="ticker", how="left", validate="1:1", indicator=True)
            totals["ticker_comum"] = int(frame.pop("_merge").eq("both").sum())
        # A V1 de FIIs não fornece o ISIN. Nunca inferir ticker pelo nome ou pelas letras do ISIN.
    if not frame.data.astype(str).eq(str(day)).all():
        raise ValueError("Data incompatível")
    return frame, totals


def serialize(obj):
    return json.dumps(obj, allow_nan=False, ensure_ascii=False, sort_keys=True).encode()


def execute(day, root, phase, *, run="", attempt="", started="", ended="", upstream_sha="",
            weekly_ok=True, committed=False, project=ROOT):
    root = cvm.private_root(root)
    if phase not in ("lake", "sombra", "ensaio"):
        raise ValueError("Fase inválida")
    report = dict(schema=1, fase=phase, data=str(day), metodo=model.VERSION,
                  fingerprint=model.fingerprint(), run=os.getenv("GITHUB_RUN_ID"),
                  attempt=os.getenv("GITHUB_RUN_ATTEMPT"), sha=os.getenv("GITHUB_SHA"),
                  coletado_utc=iso_now(), publicavel=False, pronto=False, point_in_time=False,
                  eventos_verificados=False, ranking=None, erros=[], classes={},
                  backup=dict(status="aguarda_confirmacao_externa", retencao_actions_dias=14),
                  origem=dict(run=run, attempt=attempt, sha_gatilho=upstream_sha),
                  qualidade_acoes="EBIT 12m / capital investido final, antes de impostos")
    pending = {}
    panels, lake, outputs, logs = {}, {}, {}, []
    errors = report["erros"]

    def fail(label, exc):
        errors.append(f"{label}/{type(exc).__name__}")

    try:
        report["tempos"] = clock(day, started, ended)
    except Exception as exc:
        fail("tempos", exc)
    if phase != "ensaio":
        try:
            evidence = parent(day, run, attempt, project, committed=committed)
            if not started or not ended or report.get("tempos", {}).get("janela") in (
                    "outra_data", "apos_fechamento_outro_sinal", "atravessou_fechamento_nao_reutilizar_sinal"):
                errors.append("v1/janela_ausente_ou_incompativel")
            if not evidence or not weekly_ok:
                errors.append("v1/coleta_ausente_ou_incompleta")
            if evidence:
                report["origem"].update(evidence)
        except Exception as exc:
            fail("v1/envelopes", exc)
    lake_root = project / "data/lake/snapshots"
    try:
        check = readiness.audit(lake=lake_root, weekly=True, minimum=str(day))
        if check["datas"] != [str(day)] or check["erros"]:
            errors.append("v1/lake_ausente_defasado_ou_invalido")
        report["readiness"] = check
        report["manifesto_lake"] = file_record(lake_root / str(day) / "manifest.json")
        for cls in ASSETS:
            try:
                lake[cls] = readiness.read_snapshot(lake_root / str(day), cls)
            except Exception as exc:
                fail("lake/"+cls, exc)
    except Exception as exc:
        fail("lake", exc)
    if phase != "lake":
        report["ipe_downloads"] = logs
        reports = announcements = None
        try:
            report["cvm"] = cvm.audit(day, root/"cvm", panels=panels)
            if not report["cvm"]["completo"]:
                errors.append("cvm/diagnostico_parcial")
        except Exception as exc:
            fail("cvm", exc)
        try:
            report["ipe"], reports, announcements = _ipe(day, pending, logs)
            if report["ipe"]["anos_ausentes"]:
                errors.append("ipe/ano_ainda_ausente")
        except Exception as exc:
            fail("ipe", exc)
        for cls in ASSETS:
            report["classes"][cls] = dict(calculaveis=None, resultado="fonte_ausente_ou_invalida",
                                          quatro_fatores=None, selecionados=None)
            try:
                frame, item = cross(day, cls, panels[cls], lake.get(cls), reports, announcements)
                parcel = BytesIO()
                frame.to_parquet(parcel, index=False)
                pending[f"pre-score-{cls}.parquet"] = parcel.getvalue()
                report["classes"][cls] = item
            except Exception as exc:
                fail("painel/"+cls, exc)
    report["situacao"] = ("falha_ou_cobertura_parcial" if errors else
                          "diagnostico_concluido_quatro_fatores_pendentes")
    report["retentativa"] = bool(errors)
    report["fim_utc"] = iso_now()
    report["cms_cvm"] = {p.relative_to(root).as_posix(): file_record(p)
                         for p in sorted((root/"cvm").rglob("*.zip.cms"))}
    report["conteudos"] = {name: dict(bytes=len(buf), sha256=sha256(buf).hexdigest())
                            for name, buf in pending.items()}
    for cls in ASSETS:
        archive = RawArchive(str(root/"top15"), str(cvm.RECIPIENT), str(day))
        for name, buf in pending.items():
            if name.endswith(cls+".parquet") or (cls == "acoes" and name.startswith("ipe-")):
                archive.capture(name, buf)
        archive.capture("diagnostico.json", serialize(report))
        path = archive.save(cls, "psyche15-"+phase, pd.DataFrame([dict(
            data=str(day), classe=cls, fase=phase, pronto=False, publicavel=False)]),
            required_input="diagnostico.json")
        outputs[path.relative_to(root).as_posix()] = file_record(path)
    return report, outputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fase", required=True, choices=["lake", "sombra", "ensaio"])
    parser.add_argument("--arquivo", required=True, type=Path)
    parser.add_argument("--data", type=date.fromisoformat)
    args = parser.parse_args()
    now = datetime.now(BR)
    day = args.data or now.date()
    if day > now.date():
        parser.error("Data futura")
    local = args.fase == "lake"
    prefix = "GITHUB_" if local else "ORIGIN_"
    report, cms = execute(day, args.arquivo, args.fase, run=os.getenv(prefix+"RUN_ID", ""),
                          attempt=os.getenv(prefix+"RUN_ATTEMPT", ""), started=os.getenv("ORIGIN_START"),
                          ended=iso_now() if local else os.getenv("ORIGIN_END"),
                          upstream_sha=os.getenv("ORIGIN_SHA"), weekly_ok=os.getenv("WEEKLY_OK", "true") == "true",
                          committed=args.fase == "sombra")
    # Somente estado agregado e identificação dos envelopes. Relatório e universos ficam cifrados.
    lines = [f"### Top 15 • {day} • {args.fase}", report["situacao"],
             "Sem autorização de publicação ou de treino. Backup externo pendente de conferência."]
    for cls, counts in report["classes"].items():
        lines.append(f"- {cls} • calculáveis na CVM {counts['calculaveis']} • quatro fatores "
                     f"{counts['quatro_fatores']} • seleção não executada")
    for name, item in {**report["cms_cvm"], **cms}.items():
        lines.append(f"- {name} • {item['bytes']} bytes • SHA-256 {item['sha256']}")
    if report["erros"]:
        lines.append("Falhas de fonte ou diagnóstico • " + ", ".join(report["erros"]))
    # O copiador externo recebe identificadores e checksums, sem abrir nenhum envelope.
    index = dict(schema=1, fase=args.fase, data=str(day), run=report["run"], attempt=report["attempt"],
                 run_origem=report["origem"]["run"], tentativa_origem=report["origem"]["attempt"],
                 commit_dados=report["origem"].get("commit_dados"), situacao=report["situacao"],
                 arquivos={**report["cms_cvm"], **cms}, backup=report["backup"]["status"])
    print("PSYCHE15_CMS=" + serialize(index).decode())
    print("\n".join(lines))
    if os.getenv("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as out:
            out.write("\n".join(lines)+"\n")
    return int(bool(report["erros"]))


if __name__ == "__main__":
    raise SystemExit(main())

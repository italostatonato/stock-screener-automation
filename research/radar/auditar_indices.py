"""Auditoria privada e somente leitura. Nenhuma chamada ao OBM ou à bolsa."""
from __future__ import annotations

import argparse
from datetime import date, datetime
from decimal import Decimal as D
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from .indices_obm import (BRT, CODES, HALF_UNIT, Receipt, bounds, compare, inspect_pair,
                          request_url, session, sessions)
from .referencias import normalize

ROOT = Path(__file__).resolve().parents[2] / "docs/data"
G20_HASH = "127ee07acbc077a1781b9ad71b3f64f9ede86401e4ed0c33befa9a190e2ed628"
IPEA = "https://www.ipeadata.gov.br/api/odata4/ValoresSerie(SERCODIGO='GM366_IBVSP366')"


def through(history, end):
    """Remover observações posteriores antes de escolher a base do ensaio."""
    return {"versao": history["versao"], "series": {
        code: [r for r in history["series"][code] if r["data"] <= end]
        for code in CODES}}


def difference(baseline, other):
    common = sorted(baseline.keys() & other.keys())
    if len(common) < 2:
        return dict(datas=len(common), intervalos=0, motivo="sem_par_comparavel")
    errors = [(100*abs(baseline[b]/baseline[a]-other[b]/other[a]), b)
              for a, b in zip(common, common[1:])]
    maximum, day = max(errors)
    return dict(datas=len(common), inicio=common[0], fim=common[-1], intervalos=len(errors),
                ate_0001_pp=sum(v <= D("0.001") for v, _ in errors),
                acima_001_pp=sum(v > D("0.01") for v, _ in errors),
                maior_erro_pp=float(round(maximum, 8)), fim_maior_erro=day)


def legacy(captures, code):
    series = {d: {r["data"]: D(str(r["valor"])) for r in b.get(code, [])}
              for d, b in sorted(captures.items())}
    same = [d for d, pts in series.items() if d in pts]
    later = [(series[d][d], next((pts[d] for k, pts in series.items() if k > d and d in pts), None))
             for d in same]
    return series, dict(capturas=len(series), ausente=sum(not pts for pts in series.values()),
                        contem_data=len(same), revisitado=sum(y is not None for _, y in later),
                        mudou=sum(y is not None and x != y for x, y in later))


def g20_check(path, code, rows, captured, end_date):
    with ZipFile(path) as z:
        name, = (n for n in z.namelist() if n.endswith(f"/bcb/b3-indice-{code}.json"))
        block = json.loads(z.read(name))
    if block["indice"] != code or block["fonte"] != "B3":
        raise ValueError("Identidade do arquivo G20 inválida")
    prices = {d: D(p) for d, p in block["dados"]}
    if len(prices) != len(block["dados"]) or max(prices) != block["ate"]:
        raise ValueError("Duplicidade ou data final incorreta")
    old = [r for r in rows if r["data"] <= min(end_date, "2026-12-21")]
    if not old or normalize(block["dados"], {r["data"] for r in old}) != old:
        raise ValueError("Arquivo não reproduz o histórico")
    # Retira uma data de cada vez. Usa dados G20, não uma suposta resposta OBM.
    base = Fraction(prices[old[0]["data"]])
    withheld, unique = 0, 0
    for i, row in enumerate(old):
        if row["data"] < "2026-11-16":
            continue
        end = date.fromisoformat(row["data"])
        anchors, _ = bounds(old[:i], end)
        days = sessions(min(anchors), end)
        pts = {d: Fraction(prices[d.isoformat()]) for d in days}
        low, high = compare(anchors, pts, end)
        if not low-HALF_UNIT < Fraction(str(row["valor"])) < high+HALF_UNIT:
            raise ValueError("Nível omitido não reconciliou")
        exact, _ = compare(anchors, pts, end, base_points=base)
        if round(exact, 9) != Fraction(str(row["valor"])):
            raise ValueError("Divisor histórico não reproduz o fechamento")
        withheld += 1
        unique += round(low*10**9) == round(high*10**9)
    result = dict(fim_arquivo=max(prices), niveis=len(old), omitidos_conciliados=withheld,
                  arredondamento_unico=unique, exatos_com_divisor=withheld)
    if code == "IBOV":
        days = sorted(d for d in prices.keys() & captured.keys() if d <= end_date)
        result["diarios_comuns"] = len(days)
        result["divergencia_acima_de_um_ponto"] = [
            d for d in days if abs(prices[d]-captured[d]) > 1]
    return result, base


def ipea_check(content, ibov, captures, end):
    raw = json.loads(content, parse_float=D)
    if raw.get("@odata.nextLink"):
        raise ValueError("Resposta Ipea incompleta")
    pts = {}
    for row in raw["value"]:
        d = row["VALDATA"].split("T")[0]
        if row["SERCODIGO"] != "GM366_IBVSP366" or d in pts or date.fromisoformat(d).isoformat() != d:
            raise ValueError("Identidade, duplicidade ou data Ipea inválida")
        pts[d] = row["VALVALOR"]
    sample = {d: v for d, v in pts.items() if d <= end}
    prices = {d: D(v) for d, v in sample.items() if v is not None}
    if not prices or any(not v.is_finite() or v <= 0 for v in prices.values()):
        raise ValueError("Série Ipea inválida")
    yahoo = captures[end]
    overlap = sorted(yahoo.keys() & prices.keys())
    same = [d for d, rows in captures.items() if d in rows and d in prices]
    return dict(sha256=sha256(content).hexdigest(), linhas_resposta=len(pts), fim_resposta=max(pts),
                validos=len(prices), nulos=len(sample)-len(prices),
                inicio=min(prices), fim=max(prices), historico=difference(ibov, prices),
                recente=difference({d: v for d, v in ibov.items() if "2026-11-16" <= d <= "2026-12-21"}, prices),
                datas_yahoo=len(overlap), iguais_yahoo=sum(yahoo[d] == prices[d] for d in overlap),
                divergencias_yahoo=[d for d in overlap if yahoo[d] != prices[d]],
                datas_na_coleta=len(same), diferenca_maior_que_um=sum(
                    abs(captures[d][d]-prices[d]) > 1 for d in same))


def audit(history, end, root, archive=None, ipea=None):
    index = json.loads((root / "index.json").read_bytes())
    if end not in index:
        raise ValueError("Coleta inexistente")
    captures = {}
    for d in index:
        if d <= end:
            snapshot = json.loads((root / f"{d}.json").read_bytes())
            if snapshot["data"] != d or d in captures:
                raise ValueError("Data de coleta inválida")
            captures[d] = snapshot.get("benchmarks") or {}
    report, bases = dict(coleta=end, publicar=False), {}
    if archive:
        with archive.open("rb") as f:
            digest = sha256()
            for chunk in iter(lambda: f.read(1 << 20), b""):
                digest.update(chunk)
        if digest.hexdigest() != G20_HASH:
            raise ValueError("Revisão G20 não reconhecida")
    for code in CODES:
        rows = history["series"][code]
        published = {r["data"]: D(str(r["valor"])) for r in rows if r["data"] <= end}
        series, result = legacy(captures, code)
        result["contra_painel"] = difference(published, series[end])
        if archive:
            result["g20"], bases[code] = g20_check(archive, code, rows, series[end], end)
        if ipea and code == "IBOV":
            result["ipeadata"] = ipea_check(ipea, published, series, end)
        report[code] = result
    return report, bases


def plan(history, end):
    if not session(end):
        return dict(publicar=False, motivo="sem_pregao", requisicoes=[])
    urls = []
    for code in CODES:
        anchors, existing = bounds(history["series"][code], end)
        if existing is None:
            urls.append(request_url(code, min(anchors), end))
    if len(urls) == 1:
        raise ValueError("Apenas uma referência registrada")
    return dict(publicar=False, motivo="ensaio" if urls else "ja_registrado", requisicoes=urls)


def read_receipts(folder):
    records = {}
    for code in CODES:
        body = (folder / f"{code}.json").read_bytes()
        meta = json.loads((folder / f"{code}.meta.json").read_bytes())
        if meta["sha256"] != sha256(body).hexdigest():
            raise ValueError("Hash divergente")
        records[code] = Receipt(meta["url"], datetime.fromisoformat(meta["received"]),
                                meta["status"], body)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", default="2026-12-28", type=date.fromisoformat)
    parser.add_argument("--g20", type=Path, help="ZIP histórico privado, somente leitura")
    ipea_mode = parser.add_mutually_exclusive_group()
    ipea_mode.add_argument("--ipea", action="store_true", help="Uma consulta pública para diagnóstico privado")
    ipea_mode.add_argument("--ipea-arquivo", type=Path, help="Rever resposta Ipea autorizada em disco")
    parser.add_argument("--obm", type=Path, help="Respostas locais já autorizadas, sem HTTP")
    args = parser.parse_args()
    try:
        history = through(json.loads((ROOT / "historico/indices.json").read_bytes()), str(args.data))
        proposal = plan(history, args.data)
        ipea = args.ipea_arquivo.read_bytes() if args.ipea_arquivo else None
        if args.ipea:
            import requests
            response = requests.get(IPEA, timeout=30, allow_redirects=False)
            if response.status_code != 200:
                raise ValueError("Ipea indisponível")
            ipea = response.content
        result, bases = audit(history, args.data.isoformat(), ROOT, args.g20, ipea)
        result["plano_sem_rede_obm"] = proposal
        if args.obm:
            result["conferencia_obm"] = inspect_pair(
                history, read_receipts(args.obm), args.data, datetime.now(BRT), bases=bases or None)
    except (ValueError, KeyError, TypeError, AttributeError, OSError, ArithmeticError, BadZipFile) as err:
        # Não registrar conteúdo do provedor, caminhos privados ou cabeçalhos.
        parser.exit(2, f"Ensaio interrompido ({type(err).__name__}). Publicação bloqueada.\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

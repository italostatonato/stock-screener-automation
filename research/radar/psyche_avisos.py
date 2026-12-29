"""Piloto privado de avisos estruturados. Um download por ID documentado, sem varrer o FNET."""
import argparse
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

import requests

CACHE = Path(".radar-cache/psyche15/avisos")
URL = "https://fnet.bmfbovespa.com.br/fnet/publico/downloadDocumento?id="
# IDs descobertos pela lista https://carteira3.com.br/fundos/VGIR11/proventos
VGIR = (1081156, 1108690, 1133327, 1160301, 1189037, 1217947, 1244240, 1285953,
        1316161, 1347596, 1379870, 1407524)
CONTROLS = (1415158, 1417971, 1397211, 1414271, 1397199, 1272055)
PAPEL = ("29852732000191", "BRVGIRCTF008", "VGIR11")


def instant(text):
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        raise ValueError("Fuso da consulta não documentado")
    return value.astimezone(timezone.utc)


def xml(doc, folder=CACHE, online=False):
    if type(doc) is not int or doc <= 0:
        raise ValueError("Identificação FNET inválida")
    path = folder / f"{doc}.downloadDocumento"
    metadata = path.with_suffix(path.suffix + ".json")
    url = URL + str(doc)
    if not path.exists() and not metadata.exists() and online:
        folder.mkdir(parents=True, exist_ok=True)
        r = requests.get(url, timeout=(10, 30), allow_redirects=False)
        if r.status_code != 200 or "xml" not in r.headers.get("Content-Type", "").lower():
            raise ValueError(f"Documento {doc} indisponível ou fora do formato")
        info = dict(url=url, sha256=sha256(r.content).hexdigest(),
                    arquivo=r.headers["Content-Disposition"], data_http=r.headers.get("Date"),
                    acesso=datetime.now(timezone.utc).isoformat())
        with path.open("xb") as f:
            f.write(r.content)
        with metadata.open("x", encoding="utf8") as f:
            json.dump(info, f)
    raw = path.read_bytes()
    info = json.loads(metadata.read_bytes())
    if info["url"] != url or info["sha256"] != sha256(raw).hexdigest():
        raise ValueError("Arquivo alterado")
    return raw, info


def parse(raw, info, receipt):
    """Preserva classe, ISIN e tipo. Recusa XML não reconhecido ou divergente do protocolo."""
    doc = receipt["id_fnet"]
    if (len(raw) > 4_000_000 or b"<!" in raw or sha256(raw).hexdigest() != info["sha256"]
            or info["url"] != URL + str(doc)):
        raise ValueError("Formato ou identidade de documento inválida")
    code = receipt["protocolo"]
    identifier = re.fullmatch(r"(\d{14})-ACE(\d{8})V(\d+)-(\d+)", code)
    if (not identifier or not info["arquivo"].endswith(f'"{code}.xml"')
            or int(identifier[4]) != doc or int(identifier[3]) != receipt["versao"]
            or datetime.strptime(identifier[2], "%d%m%Y").date().isoformat() != receipt["entrega"][:10]):
        raise ValueError("Versão, código ou entrega divergente")
    root = ET.fromstring(raw)
    issuer = root.findtext("DadosGerais/CNPJFundo", "").strip()
    ref = root.findtext("DadosGerais/DataInformacao")
    if (not issuer or issuer != identifier[1] or issuer != (receipt["cnpj_classe"] or receipt["cnpj_fundo"])
            or ref != receipt["referencia"] or receipt["status"] != "entregue"):
        raise ValueError(f"Identidade ou competência incompatível em {doc}")
    groups = root.findall("InformeRendimentos/Provento")
    if (not groups or len(root.findall("InformeRendimentos")) != 1
            or len(root.find("InformeRendimentos")) != len(groups)):
        raise ValueError("Esquema de proventos incompatível")
    seen_at = max(instant(info["acesso"]), instant(receipt["captura"])).isoformat()
    result = {}
    for group in groups:
        ticker = group.findtext("CodNegociacao", "").strip()
        isin = group.findtext("CodISIN", "").strip()
        if (not re.fullmatch("[A-Z0-9]{4,12}", ticker) or not re.fullmatch("[A-Z]{2}[A-Z0-9]{9}[0-9]", isin)
                or any(len(group.findall(k)) != 1 for k in ("CodNegociacao", "CodISIN"))):
            raise ValueError("Instrumento inválido")
        if len(group) < 3:
            raise ValueError("Instrumento sem parcela")
        for item in group:
            if item.tag in ("CodISIN", "CodNegociacao"):
                continue
            if item.tag not in ("Rendimento", "Amortizacao"):
                raise ValueError("Natureza não reconhecida")
            if any(len(item.findall(k)) != 1 for k in ("DataBase", "DataPagamento", "ValorProvento")):
                raise ValueError("Parcela sem campos unívocos")
            com = date.fromisoformat(item.findtext("DataBase"))
            pay = date.fromisoformat(item.findtext("DataPagamento"))
            value = Decimal(item.findtext("ValorProvento"))
            if not value.is_finite() or value <= 0 or pay < com:
                raise ValueError("Parcela ou calendário inválido")
            key = (issuer, isin, item.tag, com, pay, item.findtext("PeriodoReferencia"), item.get("tipo"))
            row = dict(id_fnet=doc, versao=receipt["versao"], cnpj=issuer, ticker=ticker, isin=isin,
                       tipo=item.tag, subtipo=item.get("tipo"), data_com=str(com), pagamento=str(pay),
                       periodo=item.findtext("PeriodoReferencia"), valor=str(value), referencia=ref,
                       entrega=receipt["entrega"], primeira_entrega=receipt["primeira_entrega"],
                       evidencia_local=seen_at, sha256=info["sha256"], protocolo_sha256=receipt["sha256"])
            if key in result and result[key] != row:
                raise ValueError("Parcelas conflitantes")
            result[key] = row
    return list(result.values())


def window(events, instrument, start, day, cutoff):
    """Apenas conciliação documental. A entrega não atesta disponibilidade no mercado."""
    start, day = date.fromisoformat(start), date.fromisoformat(day)
    asof = instant(cutoff)
    by_key = {}
    for e in events:
        if instrument != (e["cnpj"], e["isin"], e["ticker"]):
            continue
        if not start <= date.fromisoformat(e["data_com"]) < day:
            continue
        # O protocolo não identifica fuso. Exclui entregas no próprio dia do sinal.
        if date.fromisoformat(e["entrega"][:10]) >= day:
            continue
        if e["versao"] != 1 or not e["primeira_entrega"]:
            raise ValueError("Cadeia de versões incompleta")
        key = tuple(e[k] for k in ("tipo", "data_com", "pagamento", "periodo", "subtipo"))
        if key in by_key and by_key[key] != e:
            raise ValueError("Possível duplicação ou revisão entre avisos")
        by_key[key] = e
    events = list(by_key.values())
    amounts = [Decimal(e["valor"]) for e in events if e["tipo"] == "Rendimento"]
    return dict(parcelas=len(amounts), rendimentos=str(sum(amounts)) if amounts else None,
                amortizacoes=sum(e["tipo"] == "Amortizacao" for e in events),
                ultima_data_com=max((e["data_com"] for e in events), default=None),
                capturadas_ate_corte=sum(instant(e["evidencia_local"]) <= asof for e in events),
                dy_verificado=None)


def coverage(log, instrument, start, last_session, cutoff):
    """Consulta integral por instrumento. Uma captura de aviso avulso não é uma consulta integral."""
    limit = instant(cutoff)
    checks = [q for q in log if (q["cnpj"], q["isin"], q["ticker"]) == instrument
              and instant(q["consulta"]) <= limit and q["escopo"] == "todos_os_avisos"]
    good = [q for q in checks if q["status"] == "ok" and q["paginas_completas"] is True
            and q["vinculo_conferido"] is True and q["versoes_conferidas"] is True
            and re.fullmatch("[a-f0-9]{64}", q["sha256"]) and type(q["quantidade"]) is int
            and q["quantidade"] >= 0 and q["inicio"] <= start and q["fim"] >= last_session
            and q["fim"] <= q["consulta"][:10]]
    last = max(good, key=lambda q: instant(q["consulta"]), default=None)
    if not last:
        return {"estado": "indisponivel" if checks else "sem_consulta", "consulta": None}
    return {"estado": "com_avisos" if last["quantidade"] else "vazia_valida", "consulta": last["consulta"]}


def pilot(online=False):
    from research.radar.psyche_indice_avisos import protocolo
    import pandas as pd

    events = []
    for doc in (*VGIR, *CONTROLS):
        raw, info = xml(doc, online=online)
        events.extend(parse(raw, info, protocolo(doc)))
    panel = pd.read_parquet(CACHE.parent / "fiis.parquet")
    row, = panel.loc[(panel.data == "2026-12-21") & (panel.ticker == "VGIR11")].to_dict("records")
    assert (row["id"], row["isin"], row["ticker"]) == PAPEL and row["estavel_pos_g20"]
    assert pd.isna(row["dy_estrito"]) and row["vinculo_estrito"]
    cutoff = "2026-12-21T10:07:00-03:00"
    sample = window(events, PAPEL, "2025-12-21", "2026-12-21", cutoff)
    sample["cobertura"] = coverage([], PAPEL, "2025-12-21", row["pregao"], cutoff)
    sample["preco"] = row["preco"]
    sample["dy_reconciliado_retrospectivo"] = float(sample["rendimentos"]) / row["preco"]
    if sample["parcelas"] != 12 or abs(sample["dy_reconciliado_retrospectivo"]-row["dy"]) > 1e-10:
        raise ValueError("Divergência na reconciliação do VGIR11")
    sample["documentos"] = len({e["id_fnet"] for e in events})
    sample["parcelas_totais"] = len(events)
    (CACHE / "auditoria.json").write_text(json.dumps(dict(amostra=sample, eventos=events), indent=2),
                                           encoding="utf8")
    print(json.dumps(sample, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baixar-xml", action="store_true")
    pilot(parser.parse_args().baixar_xml)

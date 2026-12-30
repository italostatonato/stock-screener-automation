"""Amostras artificiais explícitas. Nenhuma chave, requisição ou gravação no painel."""
import copy
from dataclasses import replace
from datetime import date, datetime
from fractions import Fraction
from hashlib import sha256
import json

import pytest

from research.radar.auditar_indices import ROOT, audit, ipea_check, plan, read_receipts, through
from research.radar.indices_obm import (BRT, CODES, Receipt, bounds, compare, inspect_pair,
                                        request_url, session, sessions)

DAY = date(2026, 12, 28)
START = date(2026, 11, 16)
AFTER = datetime(2026, 12, 29, 9, tzinfo=BRT)
DATES = ["2026-11-16", "2026-11-23", "2026-11-30", "2026-12-07", "2026-12-14", "2026-12-21"]


def synthetic():
    # Contadores para testar o protocolo. Não modelam preços ou retornos reais.
    days = sorted(sessions(START, DAY))
    history = {"versao": 1, "series": {}}
    receipts = {}
    for scale, code in enumerate(CODES, 1):
        data = [{"date": d.isoformat(), "value": scale*(100+i), "is_projected": False}
                for i, d in enumerate(days)]
        history["series"][code] = [{"data": x["date"], "valor": x["value"]//scale}
                                   for x in data if x["date"] in DATES]
        body = dict(data=data[::-1], reference_date=str(DAY),
                    meta=dict(page=1, page_size=200, total=len(data)),
                    source=dict(code="b3", name="B3",
                                url="https://www.b3.com.br/pt_br/market-data-e-indices.htm"))
        receipts[code] = Receipt(request_url(code, START, DAY), AFTER, 200, json.dumps(body).encode())
    return history, receipts


def test_replay_offline_private_files(tmp_path):
    history, receipts = synthetic()
    before = copy.deepcopy(history)
    assert plan(history, DAY)["requisicoes"] == [r.url for r in receipts.values()]
    for code, r in receipts.items():
        (tmp_path/f"{code}.json").write_bytes(r.body)
        meta = dict(url=r.url, status=r.status, received=r.received.isoformat(),
                    sha256=sha256(r.body).hexdigest())
        (tmp_path/f"{code}.meta.json").write_text(json.dumps(meta))
    report = inspect_pair(history, read_receipts(tmp_path), DAY, AFTER,
                          bases={"IBOV": Fraction(100), "IFIX": Fraction(200)})
    assert not report["publicar"] and not report["utilizavel_no_sinal"]
    # 31 dias de segunda a sexta, exceto 20/11, 24/12 e 25/12.
    assert report["indices"]["IFIX"]["pregoes"] == 28
    assert report["indices"]["IBOV"]["sobreposicao"] == 6
    assert "value" not in json.dumps(report) and "valor" not in json.dumps(report)
    assert history == before
    for code in CODES:
        history["series"][code].append(dict(data=str(DAY), valor=127))
    assert plan(history, DAY)["motivo"] == "ja_registrado"
    assert inspect_pair(history, receipts, DAY, AFTER)["indices"]["IFIX"]["registrado"]
    history["series"]["IFIX"][-1]["valor"] += 1
    with pytest.raises(ValueError, match="Revisão"):
        inspect_pair(history, receipts, DAY, AFTER)
    (tmp_path/"IBOV.json").write_bytes(b"null")
    with pytest.raises(ValueError, match="Hash"):
        read_receipts(tmp_path)


@pytest.mark.parametrize("day", ["2026-11-02", "2026-11-20", "2026-12-24", "2026-12-25",
                                 "2026-12-26", "2026-12-31", "2027-01-01", "2027-02-08"])
def test_no_request_on_closed_day(day):
    assert plan({}, date.fromisoformat(day))["requisicoes"] == []


def test_b3_calendar():
    assert len(sessions(date(2026, 12, 28), date(2027, 1, 4))) == 4
    assert session(date(2027, 2, 10))
    with pytest.raises(ValueError, match="calendário"):
        session(date(2028, 1, 5))


@pytest.mark.parametrize("issue", ["missing", "wrong_url", "same_body", "stale", "source", "page",
                                    "projected", "invalid_flag", "negative", "zero", "nan", "string",
                                    "revised", "truncated", "duplicate", "holiday", "future", "today",
                                    "naive", "after_audit", "source_url", "no_target", "no_anchors",
                                    "incoherent", "bad_base", "duplicate_key", 401, 403, 429, 503])
def test_reject_ambiguous_or_incomplete_response(issue):
    history, receipts = synthetic()
    r = receipts["IFIX"]
    p = json.loads(r.body)
    first = p["data"][0]
    if issue == "stale":
        p["reference_date"] = DATES[-1]
    elif issue == "source":
        p["source"]["code"] = "etf"
    elif issue == "source_url":
        p["source"]["url"] = "https://example.invalid"
    elif issue == "page":
        p["meta"]["page"] = 2
    elif issue in ("projected", "invalid_flag"):
        first["is_projected"] = True if issue == "projected" else 0
    elif issue in ("negative", "zero", "nan", "string"):
        first["value"] = {"negative": -1, "zero": 0, "nan": float("nan"), "string": "1"}[issue]
    elif issue == "revised":
        p["data"][-1]["value"] += 1
    elif issue in ("truncated", "no_target"):
        p["data"].pop(0)
        if issue == "no_target":
            p["meta"]["total"] -= 1
    elif issue in ("duplicate", "holiday", "future"):
        first["date"] = {"duplicate": DATES[0], "holiday": "2026-12-24", "future": "2026-12-29"}[issue]
    elif issue == "no_anchors":
        history["series"]["IFIX"].pop()
    elif issue == "incoherent":
        history["series"]["IFIX"][1]["data"] = "2026-11-24"
    receipts["IFIX"] = replace(r, body=json.dumps(p).encode())
    if issue == "missing":
        receipts.pop("IBOV")
    elif issue == "same_body":
        receipts["IFIX"] = replace(r, body=receipts["IBOV"].body)
    elif issue == "duplicate_key":
        receipts["IFIX"] = replace(r, body=b'{"data":[],' + r.body[1:])
    elif issue == "wrong_url":
        receipts["IFIX"] = replace(r, url=r.url.replace("IFIX", "XFIX11"))
    elif issue == "today":
        receipts["IFIX"] = replace(r, received=datetime.fromisoformat("2026-12-29T00:01:00+00:00"))
    elif issue == "naive":
        receipts["IFIX"] = replace(r, received=AFTER.replace(tzinfo=None))
    elif issue == "after_audit":
        receipts["IFIX"] = replace(r, received=AFTER.replace(hour=10))
    elif isinstance(issue, int):
        receipts["IFIX"] = replace(r, status=issue)
    bases = dict(IBOV=Fraction(100), IFIX=Fraction(300 if issue == "bad_base" else 200))
    with pytest.raises(ValueError):
        inspect_pair(history, receipts, DAY, AFTER, bases=bases)


def test_guard_against_false_precision():
    history, _ = synthetic()
    anchors, _ = bounds(history["series"]["IBOV"], DAY)
    prices = {**anchors, DAY: Fraction(220)}
    low, high = compare(anchors, prices, DAY)
    assert round(low, 9) != round(high, 9)
    assert compare(anchors, prices, DAY, base_points=Fraction(100)) == (220, 220)


def test_published_sample_read_only():
    path = ROOT / "historico/indices.json"
    original = path.read_bytes()
    result, _ = audit(json.loads(original), str(DAY), ROOT)
    assert result["IBOV"]["revisitado"] == result["IBOV"]["mudou"] == 30
    assert result["IFIX"]["contra_painel"]["ate_0001_pp"] == 0
    assert result["IBOV"]["contra_painel"]["ate_0001_pp"] == 88
    assert path.read_bytes() == original


def test_ipea_not_a_substitute():
    row = {"SERCODIGO": "IFIX", "VALDATA": str(DAY), "VALVALOR": 1}
    with pytest.raises(ValueError):
        ipea_check(json.dumps(dict(value=[row])).encode(), {}, {}, str(DAY))


def test_same_points_other_encoding():
    history, receipts = synthetic()
    other = json.dumps(json.loads(receipts["IBOV"].body), indent=4).encode()
    receipts["IFIX"] = replace(receipts["IFIX"], body=other)
    with pytest.raises(ValueError, match="Mesmos pontos"):
        inspect_pair(history, receipts, DAY, AFTER)


def test_future_observations_do_not_change_replay():
    history, _ = synthetic()
    expected = plan(history, DAY)
    for code in CODES:
        history["series"][code].append({"data": "2027-01-04", "valor": 500})
    assert plan(through(history, str(DAY)), DAY) == expected
    values = [dict(SERCODIGO="GM366_IBVSP366", VALDATA=d, VALVALOR=v)
              for d, v in [("2026-12-21", 10), ("2026-12-24", None),
                           ("2026-12-28", 11), ("2026-12-29", 500)]]
    receipt = json.dumps({"value": values}).encode()
    r = ipea_check(receipt, {}, {str(DAY): {}}, str(DAY))
    assert (r["validos"], r["nulos"], r["fim"], r["fim_resposta"]) == (2, 1, str(DAY), "2026-12-29")

"""Ensaio local do contrato /v1/indices/{code}/prices. Não acessa rede nem publica."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from zoneinfo import ZoneInfo

BRT = ZoneInfo("America/Sao_Paulo")
CODES = ("IBOV", "IFIX")
OVERLAP = 6
HALF_UNIT = Fraction(1, 2_000_000_000)  # Níveis do Radar arredondados na 9ª casa.
# Calendário de negociação de renda variável, independente do calendário do DI.
CLOSED = {
    2026: "01-01 02-16 02-17 04-03 04-21 05-01 06-04 09-07 10-12 11-02 11-20 12-24 12-25 12-31".split(),
    2027: "01-01 02-08 02-09 03-26 04-21 05-27 09-07 10-12 11-02 11-15 12-24 12-31".split(),
}


def session(day: date) -> bool:
    if day.year not in CLOSED:
        raise ValueError("Revisar calendário B3")
    return day.weekday() < 5 and day.isoformat()[5:] not in CLOSED[day.year]


def sessions(start, end):
    if not 0 < (end-start).days < 200 or not session(start) or not session(end):
        raise ValueError("Janela inválida, sem pregão ou acima do limite de uma página")
    days = (start+timedelta(days=i) for i in range((end-start).days+1))
    return {d for d in days if session(d)}


def _day(text):
    day = date.fromisoformat(text)
    if day.isoformat() != text:
        raise ValueError("Data sem formato ISO")
    return day


def _positive(value):
    if type(value) not in (int, float, Decimal):
        raise ValueError("Ponto não numérico")
    value = Decimal(str(value))
    if not value.is_finite() or not 0 < value < 10**12 or value.as_tuple().exponent < -12:
        raise ValueError("Ponto fora do contrato")
    return Fraction(value)


def _unique(entries):
    result = dict(entries)
    if len(result) != len(entries):
        raise ValueError("Chave JSON duplicada")
    return result


def request_url(code, first, end):
    if code not in CODES:
        raise ValueError("Código incompatível")
    sessions(first, end)
    return (f"https://api.obm.com.br/v1/indices/{code}/prices"
            f"?start={first}&end={end}&page=1&page_size=200")


@dataclass(frozen=True)
class Receipt:
    # O corpo não repete o ticker. Vincular URL efetiva e bytes na própria captura.
    url: str
    received: datetime
    status: int
    body: bytes


def _parse(receipt, code, first, end, as_of):
    expected = sessions(first, end)
    if receipt.url != request_url(code, first, end) or receipt.status != 200:
        raise ValueError("Rota, instrumento ou status incompatível")
    if (receipt.received.utcoffset() is None or as_of.utcoffset() is None or
            receipt.received > as_of or receipt.received.astimezone(BRT).date() <= end):
        raise ValueError("Exigir consulta posterior ao dia de negociação, até o corte da auditoria")
    data = json.loads(receipt.body, object_pairs_hook=_unique, parse_float=Decimal)
    meta, source = data["meta"], data["source"]
    if (source["code"] != "b3" or not source["name"].strip() or
            source["url"] != "https://www.b3.com.br/pt_br/market-data-e-indices.htm" or
            _day(data["reference_date"]) != end):
        raise ValueError("Origem ou referência diferente da esperada")
    if (not isinstance(data["data"], list) or
            any(type(meta[k]) is not int for k in ("page", "page_size", "total")) or
            meta["page"] != 1 or meta["page_size"] != 200 or meta["total"] != len(data["data"])):
        raise ValueError("Paginação incompleta")
    points = {}
    for row in data["data"]:
        d = _day(row["date"])
        if row["is_projected"] is not False or d not in expected or d in points:
            raise ValueError("Projeção, feriado, data inválida ou repetida")
        points[d] = _positive(row["value"])
    if points.keys() != expected:
        raise ValueError("Falta pregão na resposta")
    return points


def compare(anchors, points, end, *, base_points=None):
    """Testa se uma escala comum explica todos os níveis já arredondados."""
    if (len(anchors) != OVERLAP or max(anchors) >= end or set(anchors) - points.keys()
            or not all(session(d) for d in anchors) or not session(end)):
        raise ValueError("Sobreposição insuficiente")
    # Cada âncora restringe o fator de escala. Usar a interseção evita
    # aceitar uma revisão apenas porque o erro médio ficou baixo.
    lo = max((val-HALF_UNIT)/points[d] for d, val in anchors.items())
    hi = min((val+HALF_UNIT)/points[d] for d, val in anchors.items())
    if lo >= hi:
        raise ValueError("Níveis históricos não reconciliam na precisão publicada")
    if end not in points:
        raise ValueError("Sem fechamento na data")
    if base_points is not None:
        scale = Fraction(100) / base_points
        if not lo <= scale <= hi:
            raise ValueError("Divisor de origem incompatível")
        return scale*points[end], scale*points[end]
    return lo*points[end], hi*points[end]


def bounds(rows, end):
    dates = [_day(r["data"]) for r in rows]
    if dates != sorted(set(dates)) or not dates or dates[-1] > end:
        raise ValueError("Série vazia, fora de ordem ou anterior à última referência")
    known = {d: _positive(r["valor"]) for d, r in zip(dates, rows)}
    anchors = {d: known[d] for d in [d for d in dates if d < end][-OVERLAP:]}
    if len(anchors) != OVERLAP or not all(session(d) for d in anchors):
        raise ValueError("Poucas âncoras")
    return anchors, known.get(end)


def inspect_pair(history, receipts, end, as_of, *, bases=None):
    """Só devolve diagnóstico. Mesmo um par conciliado não autoriza uso no Radar."""
    if (set(receipts) != set(CODES) or history["versao"] != 1 or
            bases is not None and set(bases) != set(CODES)):
        raise ValueError("Lote incompleto ou versão desconhecida")
    evidence, prior, previous_points = {}, None, None
    for code in CODES:
        anchors, existing = bounds(history["series"][code], end)
        if prior is not None and prior != (list(anchors), existing is not None):
            raise ValueError("Bases ou datas incompatíveis entre índices")
        prior = list(anchors), existing is not None
        receipt = receipts[code]
        points = _parse(receipt, code, min(anchors), end, as_of)
        if previous_points == points:
            raise ValueError("Mesmos pontos nas duas rotas")
        previous_points = points
        low, high = compare(anchors, points, end, base_points=bases[code] if bases else None)
        if existing is not None and not low-HALF_UNIT < existing < high+HALF_UNIT:
            raise ValueError("Revisão no ponto já publicado")
        # Não retornar pontos, retornos ou a base. Uma curva reescalada também
        # exige autorização. Se houver ambiguidade, obter o divisor original.
        evidence[code] = dict(
            sha256=sha256(receipt.body).hexdigest(), consulta=receipt.url,
            recebido_em=receipt.received.isoformat(), pregoes=len(points),
            sobreposicao=len(anchors), registrado=existing is not None,
            arredondamento_unico=round(low*10**9) == round(high*10**9),
        )
    return dict(data=end.isoformat(), auditoria_em=as_of.isoformat(), fonte="OBM / B3",
                modo="verificacao_posterior", utilizavel_no_sinal=False, publicar=False,
                indices=evidence)

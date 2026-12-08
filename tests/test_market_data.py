from datetime import datetime, timedelta
import pytest
import requests

from src.market_data import (
    _fetch_asset_names,
    _fetch_bcb_series,
    _fetch_coingecko_top_cryptos,
    _fetch_frankfurter_cambio,
)


def test_fetch_bcb_series_descarta_observacoes_futuras(monkeypatch):
    today = datetime.today().date()
    payload = [
        {"data": today.strftime("%d/%m/%Y"), "valor": "10,50"},
        {
            "data": (today + timedelta(days=7)).strftime("%d/%m/%Y"),
            "valor": "11,00",
        },
    ]

    class Response:
        @staticmethod
        def raise_for_status():
            return None

        @staticmethod
        def json():
            return payload

    monkeypatch.setattr("src.market_data.requests.get", lambda *args, **kwargs: Response())

    result = _fetch_bcb_series(13522, meses=1)

    assert len(result) == 1
    assert result.iloc[0]["valor"] == 10.50
    assert result.iloc[0]["data"].date() == today


def test_fetch_bcb_series_recupera_timeout_sem_esvaziar_indicador(monkeypatch):
    attempts, delays = [], []

    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return [{"data": datetime.today().strftime("%d/%m/%Y"), "valor": "0,29"}]

    def get(*args, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise requests.ReadTimeout("BCB lento")
        return Response()

    monkeypatch.setattr("src.market_data.requests.get", get)
    monkeypatch.setattr("src.market_data.time.sleep", delays.append)
    result = _fetch_bcb_series(189)
    assert result["valor"].tolist() == [0.29]
    assert len(attempts) == 2
    assert delays == [1]


@pytest.mark.parametrize("status,expected", [(403, 1), (429, 3), (503, 3)])
def test_fetch_bcb_series_limita_retenta_apenas_falha_transitoria(monkeypatch, status, expected):
    attempts, delays = [], []

    def fail(*args, **kwargs):
        attempts.append(1)
        response = requests.Response()
        response.status_code = status
        raise requests.HTTPError(response=response)

    monkeypatch.setattr("src.market_data.requests.get", fail)
    monkeypatch.setattr("src.market_data.time.sleep", delays.append)
    assert _fetch_bcb_series(189).empty
    assert len(attempts) == expected
    assert delays == ([1, 2] if expected > 1 else [])


def test_fetch_coingecko_top_cryptos_normaliza_e_limita(monkeypatch):
    payload = [
        {
            "id": f"coin-{rank}",
            "symbol": f"c{rank}",
            "name": f"Coin {rank}",
            "market_cap_rank": rank,
            "current_price": 1000 * rank,
            "price_change_percentage_24h": rank / 10,
            "market_cap": 1_000_000 / rank,
            "image": f"https://example.com/{rank}.png",
            "last_updated": "2026-08-29T12:00:00Z",
        }
        for rank in range(1, 8)
    ]

    class Response:
        status_code = 200

        @staticmethod
        def raise_for_status():
            return None

        @staticmethod
        def json():
            return payload

    monkeypatch.setattr("src.market_data.requests.get", lambda *args, **kwargs: Response())

    result = _fetch_coingecko_top_cryptos(limit=5)

    assert len(result) == 5
    assert result[0]["simbolo"] == "C1"
    assert result[0]["ranking_market_cap"] == 1
    assert result[0]["preco_brl"] == 1000.0
    assert result[-1]["nome"] == "Coin 5"


def test_fetch_frankfurter_cambio_inverte_taxa_brl(monkeypatch):
    class Response:
        @staticmethod
        def raise_for_status():
            return None

        @staticmethod
        def json():
            return {
                "date": "2026-08-28",
                "rates": {"USD": 0.2, "EUR": 0.16, "GBP": 0.14},
            }

    monkeypatch.setattr("src.market_data.requests.get", lambda *args, **kwargs: Response())

    result = _fetch_frankfurter_cambio()

    assert result["USD/BRL"]["valor"] == 5.0
    assert result["EUR/BRL"]["valor"] == 6.25
    assert result["GBP/BRL"]["atualizado_em"] == "2026-08-28"
    assert result["USD/BRL"]["fonte"] == "Frankfurter"


def test_fetch_asset_names_combina_brapi_e_yahoo(monkeypatch):
    monkeypatch.setattr(
        "src.market_data._asset_name_from_brapi",
        lambda ticker: "Petróleo Brasileiro S.A. Petrobras" if ticker == "PETR4" else None,
    )
    monkeypatch.setattr(
        "src.market_data._asset_name_from_yahoo",
        lambda ticker: "Kinea Oportunidades Agro I Fiagro" if ticker == "KOPA11" else None,
    )

    result = _fetch_asset_names(["petr4", "KOPA11", "PETR4"], workers=2)

    assert result == {
        "KOPA11": "Kinea Oportunidades Agro I Fiagro",
        "PETR4": "Petróleo Brasileiro S.A. Petrobras",
    }


def test_frankfurter_compara_taxas_invertidas_com_referencia_anterior(monkeypatch):
    calls = []

    class Response:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            pass

        def json(self):
            return self.payload

    def get(url, **kwargs):
        calls.append(url)
        if url.endswith("/latest"):
            return Response({"date": "2026-08-31", "rates": {"USD": 0.20, "EUR": 0.16, "GBP": 0.14}})
        # The response need not be in date order. Never use the current date.
        return Response({"rates": {
            "2026-08-27": {"USD": 0.21, "EUR": 0.15},
            "2026-08-31": {"USD": 0.22, "EUR": 0.18},
            "2026-08-28": {"USD": 0.22, "EUR": 0.16, "GBP": 0.13},
        }})

    monkeypatch.setattr("src.market_data.requests.get", get)
    result = _fetch_frankfurter_cambio()
    assert calls[1].endswith("/2026-08-21..2026-08-30")
    assert result["USD/BRL"]["variacao_pct"] == pytest.approx(10)
    assert result["USD/BRL"]["referencia_variacao_em"] == "2026-08-28"
    assert result["EUR/BRL"]["variacao_pct"] == pytest.approx(0)
    assert result["GBP/BRL"]["variacao_pct"] == pytest.approx((0.13 / 0.14 - 1) * 100)


def test_frankfurter_mantem_cotacao_se_historico_falha(monkeypatch):
    class Response:
        def raise_for_status(self):
            pass

        def json(self):
            return {"date": "2026-08-31", "rates": {"USD": 0.20}}

    def get(url, **kwargs):
        if url.endswith("/latest"):
            return Response()
        raise requests.ReadTimeout("sem histórico")

    monkeypatch.setattr("src.market_data.requests.get", get)
    result = _fetch_frankfurter_cambio()
    assert result["USD/BRL"]["valor"] == 5.0
    assert result["USD/BRL"]["variacao_pct"] is None
    assert "referencia_variacao_em" not in result["USD/BRL"]

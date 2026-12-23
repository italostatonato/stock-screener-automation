"""Fixtures sintéticas. Nenhum download de dados do provedor."""
from zipfile import ZipFile

import pandas as pd
import pytest

from research.radar import b3


def fixture(tmp_path, *, year=1994, trailer=4, curr="R$"):
    label = f"COTAHIST.{year}BOVESPA {year}1230"
    header = ("00" + label).ljust(245)
    last = ("99" + label + f"{trailer:011}").ljust(245)
    spot = (f"01{year}070402{'EX 3':12}010{'EMPRESA':12}{'ON':10}   {curr:4}" +
            "0"*52 + f"{1234:013}" + "0"*31 + f"{3000:018}{123400:018}" +
            "0"*22 + "0001000" + "0"*13 + "BREXMPACNOR1101")
    assert len(spot) == 245
    path = tmp_path / "sample.zip"
    with ZipFile(path, "w") as z:
        z.writestr("COTAHIST.A1994", "\r\n".join([header, spot, spot.replace("010EMP", "020EMP"), last]))
    return path


def test_offline_reader_handles_old_member_and_units(tmp_path):
    market, meta = b3.read_spot(fixture(tmp_path), 1994)
    assert len(market) == 1
    assert market.iloc[0][b3.PRICE] == pytest.approx(0.01234)
    assert market.iloc[0][b3.VOL] == 1234
    assert market.iloc[0]["Ticker"] == "EX 3"
    assert meta["trailer"] == 4 and meta["geracao"] == "19941230"
    old, _ = b3.read_spot(fixture(tmp_path, curr="CR$"), 1994)
    assert old[[b3.PRICE, b3.VOL]].isna().all().all()


def test_reader_validates_calendar_year_and_trailer(tmp_path):
    with pytest.raises(ValueError, match="Ano"):
        b3.read_spot(fixture(tmp_path), 2000)
    with pytest.raises(ValueError, match="trailer"):
        b3.read_spot(fixture(tmp_path, trailer=2), 1994)
    _, meta = b3.read_spot(fixture(tmp_path, year=2026, trailer=2), 2026)
    assert meta["trailer"] == 2


def sample():
    return pd.DataFrame({
        "Data": pd.to_datetime(["2025-01-02", "2025-05-09", "2025-05-12", "2025-05-13",
                                "2025-05-14", "2025-05-09"]),
        "Ticker": ["TST3", "TST3", "OUT3", "TST3", "TST3", "TST3"],
        "ISIN": ["BRTSTXACNOR1"] * 5 + ["BRTSTYACNOR2"],
        "BDI": ["02"] * 6,
        b3.PRICE: [7.0, 8.0, 1.0, 10.0, 11.0, 400.0],
        b3.VOL: [1.0, 30.0, 9.0, 60.0, 800.0, 40.0],
    })


def test_panel_previous_session_excludes_stale_duplicates_and_future():
    prices = sample()
    result = b3.panel(prices, ["2025-05-14"])
    assert list(result.Ticker) == ["TST3"]
    assert result.iloc[0][b3.PRICE] == 10
    assert result.iloc[0].volume_30d == 60
    assert result.iloc[0].volume_30d_pregoes == 20
    assert result.iloc[0].n_30d == 1
    assert b3.panel(prices, ["2025-01-01", "2025-06-03"]).empty
    partial = b3.panel(prices.iloc[1:], ["2025-05-14"])
    assert pd.isna(partial.iloc[0].volume_30d)


def test_comparison_preserves_unmatched_and_separates_d0(tmp_path):
    date = "2025-05-14"
    directory = tmp_path / date
    directory.mkdir()
    pd.DataFrame({"FUNDOS": ["TST3", "ABS11"], b3.PRICE: [11, 99],
                  "LIQUIDEZ DIÁRIA (R$)": [60, 10]}).to_parquet(directory / "fii_universe.parquet")
    df = sample()
    result, _ = b3.overlap(b3.panel(df, [date]), df, tmp_path)
    row = result.iloc[0]
    assert row.n == 2 and row.pareados == 1
    assert row.preco_igual == 0 and row.d0_igual == 1
    assert row["30d_igual"] == 1


def test_fixed_event_does_not_change_input():
    price = pd.DataFrame({"Ticker": ["MGLU3", "MGLU3"], "ISIN": ["BRMGLUACNOR2"] * 2,
                          "Data": pd.to_datetime(["2024-05-24", "2024-05-27"]),
                          "DISMES": ["123", "124"], b3.PRICE: [1, 10]})
    event, = b3.event_checks(price)
    assert event["retorno_preco_pct"] == 900
    assert event["retorno_evento_pct"] == 0
    assert price[b3.PRICE].to_list() == [1, 10]

"""Teste de navegação do histórico no Chrome, sem escrever no site."""
import argparse
import csv
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import Select, WebDriverWait

DOCS = Path(__file__).resolve().parents[1] / "docs"


def check(origin, images):
    with TemporaryDirectory() as tmp:
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1360,1000")
        options.add_experimental_option("prefs", {"download.default_directory": tmp})
        with webdriver.Chrome(options=options) as browser:
            def item(name):
                return browser.find_element(By.ID, name)

            wait = WebDriverWait(browser, 20)
            browser.get(origin + "/historico-recalculado.html")
            wait.until(lambda _: item("dashboard").is_displayed())
            browser.execute_async_script("document.fonts.ready.then(arguments[0])")
            if images:
                images.mkdir(exist_ok=True, parents=True)
                browser.save_screenshot(str(images / "desktop.png"))
            for series in ("coletas", "simulacao"):
                path = DOCS / "data" / "historico" / f"{series}.json"
                tables = json.loads(path.read_bytes())
                for cls in ("acoes", "fiis"):
                    for button in (series, cls):
                        if item(button).get_attribute("aria-pressed") != "true":
                            item(button).click()
                            wait.until(lambda _: item("dashboard").is_displayed())
                    times = sorted(tables[cls])
                    assert item("count").text.startswith(str(len(times)) + " ")
                    for day in (times[-1], times[0]):
                        Select(item("year")).select_by_value(day[:4])
                        Select(item("ranking-date")).select_by_value(day)
                        rows = browser.execute_script(
                            "return [...document.querySelectorAll('tbody tr')].map(r=>"
                            "[r.cells[1].textContent,Number(r.cells[3].textContent.replace(',','.'))])")
                        assert rows == tables[cls][day]["top"], (cls, day)
                    assert not item("back").is_enabled()
                    item("forward").click()
                    assert item("ranking-date").get_attribute("value") == times[1]
                    item("back").click()
                    assert item("ranking-date").get_attribute("value") == times[0]
                    item("download").click()
                    target = Path(tmp) / f"psyche-{series}-{cls}.csv"
                    wait.until(lambda _: target.exists())
                    with target.open(encoding="utf8") as f:
                        records = list(csv.DictReader(f))
                    assert len(records) == len(times) * 20
                    for r in records:
                        assert r["natureza"] == tables["tipo"] and r["classe"] == cls
                        assert tables[cls][r["data"]]["top"][int(r["posicao"]) - 1] == [r["ticker"], float(r["score"])]
                    print(origin, cls, series, len(records), "posições conferidas", flush=True)
            browser.refresh()
            wait.until(lambda _: item("dashboard").is_displayed())
            assert item("ranking-date").get_attribute("value") == times[0]
            for width in (390, 320):
                browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                    "width": width, "height": 900, "mobile": True, "deviceScaleFactor": 1})
                assert browser.execute_script("return document.documentElement.scrollWidth <= innerWidth"), width
                if images:
                    browser.save_screenshot(str(images / f"mobile-{width}.png"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin")
    parser.add_argument("--images", type=Path)
    args = parser.parse_args()
    if args.origin:
        check(args.origin.rstrip("/"), args.images)
    else:
        handler = partial(SimpleHTTPRequestHandler, directory=str(DOCS))
        with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                check(f"http://127.0.0.1:{server.server_port}", args.images)
            finally:
                server.shutdown()

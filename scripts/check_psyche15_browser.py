"""Regressão local com Chrome e Selenium. Não publica, não escreve em docs."""
from __future__ import annotations

import argparse
import base64
from collections import Counter
from contextlib import contextmanager
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import mimetypes
from pathlib import Path
import sys
import tempfile
import traceback
from threading import Thread
from urllib.parse import unquote, urlsplit

from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import Select, WebDriverWait

ROOT = Path(__file__).resolve().parents[1]
DOCS = (ROOT / "docs").resolve()
BASE = ROOT / ".radar-cache/psyche15"
PREVIEW = BASE / "preview/data/psyche15"
SHOTS = BASE / "shots"
FILES = {"/data/psyche15/" + f: PREVIEW / f for f in (
    "simulacao.json", "retornos.json", "coletas.json", "observados.json")}
FILES.update({"/fichas_" + cls + ".json": BASE / "auditoria" / f"fichas_{cls}.json"
              for cls in ("acoes", "fiis")})
WIDTHS = [(1440, 960), (390, 844), (320, 720)]
TABS = ["psyche", "introducao", "overview", "hibrida", "modelos", "top15", "indicadores"]
LIVE = "/data/psyche15/coletas.json"
OBSERVED = "/data/psyche15/observados.json"


def synthetic_pair():
    """Duas coletas artificiais em memória. Sem gravação em disco ou conexão ao fornecedor."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from src.psyche15 import LIVE as origin, digest, screen
    from src.psyche15_store import series, validate

    data = series(origin)
    first, last = "2026-12-07", "2026-12-14"
    for day, close in [(first, "2026-12-04"), (last, "2026-12-11")]:
        audit = dict(coleta=day, run="teste-sintetico", commit="fixture")
        target = data["datas"][day] = dict(auditoria=audit)
        for cls, size, code in [("acoes", 15, "TSA"), ("fiis", 12, "TSF")]:
            empty = cls == "fiis" and day == last
            rows = []
            for i in range(size):
                ticker = f"{code}{i:02d}"
                row = dict(data=day, ticker=ticker, id=f"{i+size*10:014d}", isin=f"BR{code}{i:07d}",
                           referencia="2026-10-31", entrega="2026-11-13", versao=1,
                           pregao=close, vigente_ate=day, motivo="", preco=10, liquidez=1_000_000,
                           tamanho=300_000_000, pl=300_000_000, qualidade=.1, solidez=0,
                           dy=0 if empty else .1, proventos_12m=0 if empty else 1,
                           origem_dy="zero_confirmado" if empty else "teste",
                           negocios=100, eventos_conferidos=True,
                           sha256_documento=digest(["teste", day, ticker]),
                           sha256_eventos=digest(["teste", "eventos", day, ticker]))
                if cls == "acoes":
                    row.update(grupo="nao_financeira", ebit=30_000_000, dl=0,
                               capital_investido=300_000_000, valor=.1)
                else:
                    row.update(grupo="fii", trimestres_consecutivos=4, caixa_reconciliado=True,
                               entrega_tri="2026-11-13", ativo=300_000_000, fator_vpa=1, vpa=10,
                               caixa_4t=30_000_000, valor=1)
                rows.append(row)
            audit[cls] = digest(rows)
            target[cls] = screen(rows, cls, day, live=True)
    validate(data, origin)
    window = dict(inicio="2026-12-08", fim="2026-12-15")
    curves = dict(origem=origin, metodo=data["metodo"], sha256=digest(data), fimSinal=last,
                  referencias=[dict(**window, BOVA11=.01, XFIX11=.02, CDI=.001, IVVB11=.005)])
    for cls, n, value in [("acoes", 15, .02), ("fiis", 12, -.015)]:
        curves[cls] = [dict(**window, sinal=first, posicoes=n, cobertura=n, retorno=value)]
    return data, curves


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return
        path = unquote(urlsplit(self.path).path)
        file = FILES.get(path)
        if file is None:
            if any(s in path for s in ("\\", "..", ":", "\0")) or path.startswith("/data/psyche15/"):
                self.send_error(404)
                return
            file = (DOCS / (path.lstrip("/") or "index.html")).resolve()
            if not file.is_relative_to(DOCS):
                self.send_error(403)
                return
        if path in self.server.fixtures:
            data = self.server.fixtures[path]
        elif not file.is_file():
            self.send_error(404)
            return
        else:
            data = file.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.end_headers()
        try:
            self.wfile.write(data)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass


@contextmanager
def local(fixtures=None):
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.fixtures = fixtures if fixtures is not None else {}
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            thread.join()


def check(ok, detail):
    if not ok:
        raise AssertionError(detail)


def near(s, expected):
    if expected is None:
        return s == ""
    return math.isclose(float(s.replace(",", ".")), expected, rel_tol=1e-10, abs_tol=1e-10)


class Audit:
    def __init__(self, driver, base, downloads):
        self.driver = driver
        self.url = base
        self.downloads = Path(downloads)
        self.wait = WebDriverWait(driver, 8, poll_frequency=.1)
        self.data = json.loads((PREVIEW / "simulacao.json").read_bytes())
        self.dates = sorted(self.data["datas"])
        self.curves = json.loads((PREVIEW / "retornos.json").read_bytes())
        self.errors = []
        self.download_count = 0

    def js(self, code, *args):
        return self.driver.execute_script(code, *args)

    def el(self, css):
        return self.driver.find_element(By.CSS_SELECTOR, css)

    def text(self, css):
        return self.el(css).text

    def click(self, css):
        # Busca e troca de classe recriam os elementos durante a interação.
        try:
            self.el(css).click()
        except StaleElementReferenceException:
            self.el(css).click()

    def select(self, selector, value):
        Select(self.el(selector)).select_by_value(str(value))

    def tab(self, name):
        selector = f'nav a[href="#{name}"]'
        self.click(selector)
        self.wait.until(lambda _: self.el(selector).get_attribute("aria-current") == "page",
                        f"Aba {name} não abriu")
        check(self.text("#content"), f"Aba {name} vazia")

    def layout(self, title):
        info = self.js("""
            const root = document.documentElement, bad = [];
            for (const el of document.querySelectorAll(
                'main,header,nav,.controls,.panel,.stat,.chart,.card,dialog[open],#assetContent,button,select')) {
              if (!el.clientWidth || el.closest('.scroll')) continue;
              if(el.scrollWidth>el.clientWidth+2)bad.push([el.id||el.className||el.tagName, el.clientWidth, el.scrollWidth]);
            }
            return [innerWidth,root.clientWidth,Math.max(root.scrollWidth,document.body.scrollWidth),bad.slice(0,6)];
        """)
        if info[0] != self.width or info[2] > info[1] + 1 or info[3]:
            self.errors.append((self.width, title, "overflow", info))

    def shot(self, name, viewport=False):
        self.layout(name)
        file = SHOTS / f"{self.width}-{name}.png"
        if viewport:
            self.driver.save_screenshot(str(file))
            return
        self.js("window.scrollTo(0,0)")
        height = self.js("return document.documentElement.scrollHeight")
        shot = self.driver.execute_cdp_cmd("Page.captureScreenshot", {
            "format": "png", "captureBeyondViewport": True,
            "clip": {"x": 0, "y": 0, "width": self.width, "height": height, "scale": 1}})
        file.write_bytes(base64.b64decode(shot["data"]))
        # A captura além da janela pode emitir resize. A página adia a renderização por 150 ms.
        self.driver.execute_async_script("setTimeout(arguments[0], 190)")

    def download(self, key, source=None):
        source = source or self.data
        before = set(self.downloads.glob("*.csv"))
        self.click(f'button[data-csv="{key}"]')
        path = self.wait.until(lambda _: next(iter(set(self.downloads.glob("*.csv"))-before), None),
                               f"CSV ausente {key}")
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f, delimiter=";"))
        check(rows and all(r["metodo"] == source["versao"] and r["origem"] == source["origem"]
                           and r["sha256_metodo"] == source["metodo"] for r in rows),
              f"{key} sem identidade ou linhas")
        self.download_count += 1
        return rows

    def start(self, width, height):
        self.width = width
        self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
            "width": width, "height": height, "mobile": width < 600, "deviceScaleFactor": 1})
        self.driver.get(self.url + "/psyche15.html?fichas#overview")
        self.wait.until(lambda _: self.js("return !!document.querySelector('#threshold svg')"))
        self.driver.execute_async_script("document.fonts.ready.then(arguments[0])")
        check("depois do sinal" in self.text("#notice") and "simulação" in self.text("#notice").lower(),
              "Aviso sobre a entrega posterior ao sinal")
        check(self.js("return [...document.querySelectorAll('nav a')].map(a=>a.hash.slice(1))") == TABS,
              "Navegação V2")
        check(self.js("return [...document.querySelector('#date').options].map(o=>o.value)") ==
              self.dates[::-1] and len(self.dates) == 260, "Calendário do seletor")
        self.shot("overview")
        for name in ("psyche", "introducao", "modelos"):
            self.tab(name)
            check(not self.el(".controls").is_displayed(), f"Controles em aba estática {name}")
            if name == "modelos":
                check("sombra" in self.text("#content").lower(), "ML ativo na simulação")
            if name == "introducao":
                check("entrega anterior ao sinal" in self.text("#content")
                      and "recuperação das versões originais é parcial" in self.text("#content"),
                      "Sem explicação do limite das entregas")
            self.shot(name)

    def overview(self):
        self.tab("overview")
        self.click('[data-kind="acoes"]')
        check(not self.el("#next").is_enabled(), "Avanço além do fim")
        self.select("#date", self.dates[0])
        check(not self.el("#prev").is_enabled() and "Primeira observação" in self.text("#content"),
              "Início da série")
        self.click("#next")
        check(self.el("#date").get_attribute("value") == self.dates[1], "Próxima semana")
        self.click("#prev")
        self.select("#date", self.dates[-1])
        for p in (4, 13, 26, 52, 104, 0):
            self.select("#period", p)
            check(self.el("#threshold input").get_attribute("max") == str((p or len(self.dates))-1),
                  f"Período {p}")
        for cls in ("acoes", "fiis"):
            self.click(f'[data-kind="{cls}"]')
            stress = self.data["datas"][self.dates[-1]]["auditoria"]["sensibilidade"][cls]
            check("Sensibilidade do DY" in self.text("#content")
                  and f'{stress["aprovados"]} aprovados e {stress["selecionados"]} selecionados' in self.text("#content"),
                  f"Sensibilidade de DY {cls}")
            for k in range(4):
                self.select("#factor", k)
                check(self.el(f'[data-factor="{k}"]').get_attribute("aria-pressed") == "true", "Fator")
            cuts = self.download("cortes")
            check(len(cuts) == len(self.dates)*4, "Período do CSV de cortes")
            for n, line in enumerate(cuts):
                k = n % 4
                day = self.dates[n//4]
                snap = self.data["datas"][day][cls]
                prop = snap["fatores"][["valor", "qualidade", "solidez", "dy"][k]]
                scale = 1 if k == 0 and cls == "fiis" else 100
                check(line["sinal"] == day and line["regra"] == f"P{prop['percentil']}"
                      and int(line["empates"]) == prop["empates"] and near(line["nota_15"], snap["corte15"])
                      and all(near(line[c], value*scale if value is not None else None)
                              for c, value in zip(("corte", "p25", "mediana", "p75"),
                                                  [prop["corte"], *prop["quartis"]])),
                      f"Cortes {day} {cls} {k}")
            for key in ("funil", "cobertura"):
                records = self.download(key)
                check(len(records) == len(self.dates), f"Tamanho de {key}")
                for day, line in zip(self.dates, records):
                    snap = self.data["datas"][day][cls]
                    fields = snap["funil" if key == "funil" else "completude"]
                    check(day == line["sinal"] and all(int(line[k]) == n for k, n in fields.items()),
                          f"{key} {day}")
                    if key == "funil":
                        stress = self.data["datas"][day]["auditoria"]["sensibilidade"][cls]
                        check([int(line[k + "_dy_estrito"]) for k in ("base", "aprovados", "selecao")]
                              == [stress[k] for k in ("base", "aprovados", "selecionados")],
                              f"CSV de sensibilidade {cls} {day}")
        self.shot("fiis")
        self.click('[data-curve="misto"]')
        check("50%" in self.text("#performance"), "Carteira mista")
        check({r["classe"] for r in self.download("retorno")} == {"misto"}, "Classe do CSV 50/50")
        self.click('[data-curve="classe"]')
        missing = [r for r in self.curves["fiis"] if r["retorno"] is None]
        returns = self.download("retorno")
        gaps = [r for r in returns if r["lacuna"]]
        check([r["execucao"] for r in gaps] == [r["fim"] for r in missing] and
              all(not r["variacao_pct"] and not r["referencia_pct"] for r in gaps), "Lacunas FII")
        starts = [r for r in returns if r["inicio_trecho"] == r["execucao"]]
        path = self.el('#performance svg path[stroke-width="2.2"]').get_attribute("d")
        check(path.count("M") == len(starts) > 1, "Gráfico ligou trechos independentes")
        check(all(near(r["variacao_pct"], 0) for r in starts), "Trechos não reiniciaram em zero")
        self.select("#date", min(self.dates, key=lambda d: len(self.data["datas"][d]["fiis"]["top"])))
        check("Menos de 15" in self.text("#content"), "Corte fictício em lista incompleta")
        self.shot("curta")
        self.select("#date", self.dates[-1])

    def ranking(self):
        self.tab("top15")
        self.click('[data-kind="fiis"]')
        self.select("#period", 13)
        self.click('[data-freq="0"]')
        expected = [t["ticker"] for t in self.data["datas"][self.dates[-1]]["fiis"]["top"]]
        cards = "return [...document.querySelectorAll('#cards [data-asset]')].map(t=>t.dataset.asset)"
        check(self.js(cards) == expected, "Ranking atual")
        self.shot("top15")
        self.click('[data-freq="1"]')
        count = Counter(t["ticker"] for d in self.dates[-13:] for t in self.data["datas"][d]["fiis"]["top"])
        check(self.js(cards) == sorted(count, key=lambda t: (-count[t], t)), "Recorrentes")
        rows = self.download("ranking")
        check(Counter(r["ticker"] for r in rows) == count, "Frequência no CSV")
        self.shot("recorrentes")
        ticker = self.js(cards)[0]
        search = self.el("#search")
        search.send_keys("inexistente_xyz")
        check(not self.js(cards), "Busca sem resultados")
        search.send_keys(Keys.CONTROL, "a", Keys.NULL, ticker)
        check(self.js(cards) == [ticker], "Busca por ticker")
        self.click("#cards button")
        check(self.el("#asset").is_displayed() and ticker == self.text("#assetContent h2")
              and "Entrega" in self.text("#assetContent"), "Ficha local incompleta")
        self.shot("modal", True)
        rows = self.download("ativo")
        check(len(rows) == 13 and all(s["ticker"] == ticker for s in rows), "Histórico do ativo")
        self.click("#asset form button")
        check(not self.el("#asset").is_displayed(), "Fechar ficha")
        self.click('[data-freq="0"]')
        self.click('[data-kind="acoes"]')
        self.click("#cards button")
        check("Entrega" in self.text("#assetContent"), "Ficha local de ação")
        self.el("#asset form button").send_keys(Keys.ESCAPE)
        self.select("#period", 0)

    def portfolio(self):
        self.tab("hibrida")
        profiles = [[5, 10, 80, 5], [15, 20, 55, 10], [30, 30, 20, 20], [40, 25, 10, 25], [45, 20, 5, 30]]
        for i, weights in enumerate(profiles):
            self.click(f'[data-profile="{i}"]')
            actual = self.js("return [...document.querySelectorAll('[data-group=weights]')].map(n=>+n.value)")
            check(weights == actual and "CDI" in self.text("#performance"), f"Perfil {i}")
        self.click("#example")
        rows = self.download("plano")
        check({r["classe"] for r in rows} == {"hibrida"}, "Classe do plano")
        check({r["classe"] for r in self.download("retorno")} == {"hibrida"}, "Classe do retorno híbrido")
        numbers = lambda k: [round(100*float(r[k].replace(",", "."))) for r in rows]
        buys = numbers("aporte_reais")
        check(min(buys) >= 0 and sum(buys) == 500000 and sum(numbers("final_reais")) == 5500000,
              "Exemplo trimestral")
        self.shot("hibrida")
        self.el('[data-group="weights"]').send_keys(Keys.CONTROL, "a", Keys.NULL, "1")
        check("100%" in self.text("#initial") and not self.text("#quarter"), "Peso inválido aceito")
        self.click('[data-profile="2"]')
        self.click("#resetPlan")
        check(self.js("return [...document.querySelectorAll('[data-group=balances],[data-group=cash]')].every(n=>n.value==='0')"),
              "Limpar plano")

    def indicators(self):
        self.tab("indicadores")
        self.click('[data-kind="fiis"]')
        self.select("#period", 0)
        rows = self.download("indicadores")
        short = sum(int(r["selecionados"]) < 15 for r in rows)
        check(len(rows) == len(self.dates) and f"{short} de {len(rows)}" in self.text("#content"),
              "Contagem das semanas curtas")
        self.shot("indicadores")
        self.click('[data-source="coletas"]')
        self.wait.until(lambda _: "Ainda não há coletas" in self.text("#notice"), "Origem vazia")
        check("Histórico indisponível" in self.text("#content") and "Top 20" in self.text("#notice"),
              "Ausência de coletas confundida com lista de zero aprovados")
        check(not self.el(".controls").is_displayed() and
              not self.driver.find_elements(By.CSS_SELECTOR, "#content [data-csv],#content svg"),
              "Dados residuais na fonte vazia")
        self.shot("coletas")
        self.click('[data-source="simulacao"]')
        self.wait.until(lambda _: self.js("return !!document.querySelector('#eligibility svg')"))
        self.driver.get(self.url + "/psyche15.html#top15")
        self.wait.until(lambda _: self.js("return !!document.querySelector('#cards button')"))
        self.click("#cards button")
        check("indisponível no arquivo agregado" in self.text("#assetContent"), "Ficha agregada")
        self.click("#asset form button")

    def legacy(self):
        self.tab("modelos")
        self.click('#content a[href="index.html#modelos"]')
        self.wait.until(lambda _: self.js("return !!document.querySelector('#mlPerformanceBody tr')"),
                        "Histórico ML não carregado")
        check(self.el("#modelos").is_displayed(), "Aba ML anterior")
        for day in ["2026-12-28", "2026-12-21", "2026-12-28"]:
            if self.js("return window.__radarLatestPayload?.data") != day:
                # O acervo abre na última coleta, sem seletor de snapshot.
                self.driver.execute_async_script(
                    "const [day,done]=arguments; loadDate(day).then(()=>done(true),e=>done(String(e)))", day)
            check(self.js("return window.__radarLatestPayload?.data") == day, f"Snapshot {day}")
            revised = json.loads((DOCS / "data/ml-audit/index.json").read_bytes())
            folder = DOCS / ("data/ml-audit" if day in revised else "data")
            rows = json.loads((folder / f"{day}.json").read_bytes())["modelos_ml"]["performance_historica"]
            for typ in ("FII", "ACAO"):
                self.click(f'[data-ml-type="{typ}"]')
                self.click('[data-ml-metric="Retorno_Top20"]')
                latest = self.js("""
                    const chart=Chart.getChart('mlPerformanceChart').data;
                    return [chart.labels.at(-1),chart.datasets.map(d=>[d.label,d.data.at(-1)])];
                """)
                actual = dict(latest[1])
                expected = [r for r in rows if r["Tipo"] == typ and r["Data_Resultado"] == day
                            and r["Horizonte"] == "7d" and r["Retorno_Top20"] is not None]
                check(expected and {k for k,v in actual.items() if v is not None} ==
                      {r["Modelo"] for r in expected} and all(r["Data_Referencia"] == latest[0]
                      and math.isclose(actual[r["Modelo"]], 100*r["Retorno_Top20"], abs_tol=1e-10)
                      for r in expected), f"ML anterior {day} {typ}")
            self.shot("ml-" + day, True)
        for typ in ("FII", "ACAO"):
            self.click(f'[data-ml-type="{typ}"]')
            for metric in ("Hit_Rate_Top20", "Alpha_vs_Score_Top", "Spearman_IC", "Retorno_Top20"):
                self.click(f'[data-ml-metric="{metric}"]')
                check("active" in self.el(f'[data-ml-metric="{metric}"]').get_attribute("class"),
                      f"ML anterior {metric}")
        self.shot("ml-anterior", True)
        self.js("arguments[0].scrollIntoView({block:'nearest',inline:'center',behavior:'instant'})",
                self.el("#tab-overview"))
        self.click("#tab-overview")
        self.wait.until(lambda _: self.text("#overviewPerformanceStats"), "Variação anterior sem dados")
        for typ in ("fiis", "acoes", "misto"):
            self.click(f'[data-overview-type="{typ}"]')
            check("%" in self.text("#overviewPerformanceStats"), f"Variação {typ}")
        self.el("#overviewPerformanceStats").location_once_scrolled_into_view
        self.shot("variacao-anterior", True)
        self.js("arguments[0].scrollIntoView({block:'nearest',inline:'center',behavior:'instant'})",
                self.el("#tab-indicadores"))
        self.click("#tab-indicadores")
        for chart in ("marketChart", "proxyFiisChart", "proxyAcoesChart"):
            selector = f'.chart-periodbar[data-chart="{chart}"] [data-period="ALL"]'
            self.wait.until(lambda _: self.js("return !!document.querySelector(arguments[0])", selector),
                            f"Período indisponível em {chart}")
            control = self.el(selector)
            self.js("arguments[0].scrollIntoView({block:'center',behavior:'instant'})", control)
            control.click()
            series = self.js("""
                return Chart.getChart(arguments[0]).data.datasets.map(s=>s.data.filter(Number.isFinite));
            """, chart)
            valid = [values for values in series if len(values) > 1]
            check(len(valid) >= 2 and all(abs(values[0]) < 1e-8 for values in valid),
                  f"Variação anterior sem base zero em {chart}")
        self.js("arguments[0].scrollIntoView({block:'center',behavior:'instant'})", self.el("#proxyAcoesChart"))
        self.shot("indicadores-anteriores", True)

    def synthetic(self):
        data, windows = synthetic_pair()
        first, last = sorted(data["datas"])
        fixtures = {LIVE: json.dumps(data).encode(), OBSERVED: json.dumps(windows).encode()}
        with local(fixtures) as url:
            self.driver.get(url + "/psyche15.html#top15")
            self.wait.until(lambda _: self.js("return !!document.querySelector('#cards button')"))
            self.click('[data-source="coletas"]')
            self.wait.until(lambda _: "Coletas registradas" in self.text("#notice"))
            check(self.js("return [...document.querySelectorAll('#date option')].map(o=>o.value)") ==
                  [last, first] and self.el(".controls").is_displayed(), "Seletor das coletas")
            cards = "return document.querySelectorAll('#cards [data-asset]').length"
            check(self.js(cards) == 15, "Segunda coleta de ações")
            self.click('[data-kind="fiis"]')
            check(self.js(cards) == 0 and "Nenhum ativo passou" in self.text("#count")
                  and "15ª posição" in self.text("#count"), "Zero FIIs confundido com arquivo ausente")
            self.shot("sintetico-zero-fiis")
            self.select("#date", first)
            check(self.js(cards) == 12 and "abaixo de 15" in self.text("#count"), "Primeira coleta de FIIs")
            self.click('[data-kind="acoes"]')
            check(self.js(cards) == 15, "Primeira coleta de ações")
            self.click('[data-kind="fiis"]')
            self.click("#next")
            check(self.js(cards) == 0 and self.el("#date").get_attribute("value") == last,
                  "O seletor reteve FIIs da primeira semana")
            ranking = self.download("ranking", data)
            check(len(ranking) == 13 and ranking[-1]["sinal"] == last
                  and not any(ranking[-1][k] for k in ("ticker", "nota", "nota_15")),
                  "CSV criou posição para a data vazia")
            self.tab("overview")
            check("0 / 15" in self.text(".stats") and "Menos de 15" in self.text(".stats")
                  and not self.driver.find_elements(By.CSS_SELECTOR, "#scoreCut svg")
                  and "Sem observações" in self.text("#scoreCut"), "Corte fictício na semana vazia")
            check("—" in self.text("#threshold output") and self.el("#performance input").get_attribute("max") == "1",
                  "Corte ou tamanho da janela divergente")
            returns = self.download("retorno", data)
            check(len(returns) == 2 and returns[1]["posicoes"] == "12" and returns[1]["sinal"] == first
                  and returns[1]["execucao"] == "2026-12-15" and near(returns[1]["variacao_pct"], -1.5),
                  "A carteira deve vir do sinal inicial da janela")
            self.shot("sintetico-janela")
            self.click("#prev")
            check(not self.driver.find_elements(By.CSS_SELECTOR, "#performance svg,button[data-csv=retorno]")
                  and "Sem observações" in self.text("#performance"), "Retorno antes da segunda coleta")
            self.click("#next")
            self.tab("indicadores")
            check("1 com seleção vazia" in self.text("#content"), "Seleção vazia não contabilizada")
            self.tab("hibrida")
            check("Sem seleção" in self.text("#initial"), "Divisão por zero na carteira")
            self.tab("overview")

            # Arquivo malformado e origem vazia são falhas distintas. A detecção não precisa de rede externa.
            fixtures[OBSERVED] = b'{"incompleto":'
            self.click('[data-source="coletas"]')
            self.wait.until(lambda _: "Arquivo de retornos ausente ou incompatível" in self.text("#notice"))
            check(self.el(".controls").is_displayed() and "0 / 15" in self.text(".stats")
                  and not self.driver.find_elements(By.CSS_SELECTOR, "#performance svg,button[data-csv=retorno]"),
                  "Corrupção do retorno apagou a seleção ou manteve a curva")
            self.shot("sintetico-falha-retorno")
            fixtures[LIVE] = b'{"datas":'
            self.click('[data-source="coletas"]')
            self.wait.until(lambda _: "Arquivo de seleção ausente ou incompatível" in self.text("#notice"))
            check(not self.el(".controls").is_displayed() and "zero aprovados" in self.text("#content")
                  and not self.driver.find_elements(By.CSS_SELECTOR, "#content svg,#content [data-csv]"),
                  "Seleção inválida tratada como zero ou resultados antigos mantidos")
            self.shot("sintetico-falha-selecao")
            self.click('[data-source="simulacao"]')
            self.wait.until(lambda _: self.js("return !!document.querySelector('#threshold svg')"))
            check(len(Select(self.el("#date")).options) == len(self.dates), "Falha ao restaurar simulação")

    def audit(self, width, height, only_fixtures=False):
        if only_fixtures:
            self.width = width
            self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                "width": width, "height": height, "mobile": width < 600, "deviceScaleFactor": 1})
            steps = (self.synthetic,)
        else:
            self.start(width, height)
            steps = (self.overview, self.ranking, self.portfolio, self.indicators, self.legacy, self.synthetic)
        for step in steps:
            try:
                step()
                print(width, step.__name__, "ok", flush=True)
            except Exception as exc:
                traceback.print_exc(limit=3)
                self.errors.append((width, step.__name__, str(exc).split("Stacktrace:")[0][:260]))
                self.driver.save_screenshot(str(SHOTS / f"{width}-erro-{step.__name__}.png"))
                print(self.errors[-1], flush=True)
            self.console(step.__name__)

    def console(self, step):
        for log in self.driver.get_log("browser"):
            if log["level"] == "SEVERE":
                self.errors.append((self.width, step, log["message"][:260]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--somente-cenarios", action="store_true", help="Testar apenas as coletas sintéticas")
    args = parser.parse_args()
    SHOTS.mkdir(parents=True, exist_ok=True)
    with local() as url, tempfile.TemporaryDirectory(dir=SHOTS) as folder:
        options = webdriver.ChromeOptions()
        for arg in ("--headless=new", "--disable-background-networking", "--no-first-run", "--lang=pt-BR"):
            options.add_argument(arg)
        options.add_experimental_option("prefs", {"download.default_directory": folder,
                                        "download.prompt_for_download": False,
                                        "profile.default_content_setting_values.automatic_downloads": 1})
        options.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        with webdriver.Chrome(options=options) as browser:
            browser.set_page_load_timeout(30)
            audit = Audit(browser, url, folder)
            for w, h in WIDTHS:
                audit.downloads = Path(folder) / str(w)
                audit.downloads.mkdir()
                browser.execute_cdp_cmd("Browser.setDownloadBehavior", {
                    "behavior": "allow", "downloadPath": str(audit.downloads)})
                audit.audit(w, h, args.somente_cenarios)
            print(json.dumps(dict(chrome=browser.capabilities["browserVersion"],
                                  csv=audit.download_count, erros=audit.errors), ensure_ascii=False))
            if audit.errors:
                raise SystemExit(1)


if __name__ == "__main__":
    main()

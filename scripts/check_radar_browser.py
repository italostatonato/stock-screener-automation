"""Regressão do painel servido. Chrome headless e Selenium, sem ordens nem envios."""
import argparse
import csv
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time

from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait

DOCS = Path(__file__).resolve().parents[1] / "docs"


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def check(origin, images=None):
    with TemporaryDirectory() as tmp:
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1360,1000")
        options.add_experimental_option("prefs", {"download.default_directory": tmp})
        with webdriver.Chrome(options=options) as b:
            js = b.execute_script

            def click(selector):
                js("const e=[...document.querySelectorAll(arguments[0])].find(x=>x.getClientRects().length);if(!e)"
                   "throw Error(arguments[0]);e.click()", selector)

            def wait(condition):
                WebDriverWait(b, 25).until(lambda _: js("return " + condition))

            def image(tag, selector=None):
                if images:
                    images.mkdir(exist_ok=True, parents=True)
                    if selector:
                        js("document.querySelector(arguments[0]).scrollIntoView({block:'center',behavior:'instant'})", selector)
                    time.sleep(.35)
                    b.save_screenshot(str(images / f"{width}-{tag}.png"))

            def period(chart, duration="ALL"):
                click(f'.chart-periodbar[data-chart="{chart}"] [data-period="{duration}"]')

            def chart_info(chart):
                return js("const {labels,datasets}=state.charts[arguments[0]].data;"
                          "return [labels[0],labels.at(-1),datasets.map(d=>d.label),"
                          "datasets[0]?.data.at(-1),labels.filter(d=>d==='Lacuna').length]", chart)

            def fits(label):
                dimensions = js("return [innerWidth,document.documentElement.scrollWidth]")
                assert dimensions[0] >= dimensions[1], (label, dimensions)

            def ml_dates(cls, metric, duration):
                # A largura da página não revela colisões entre textos dentro do canvas.
                info = js("""
                    const chart = state.charts.mlPerformanceChart;
                    const x = chart.scales.x;
                    const ctx = chart.ctx;
                    ctx.save();
                    const dates = x.getLabelItems().map(({label, font, options}) => {
                        ctx.font = font.string;
                        const center = options.translation[0];
                        const half = ctx.measureText(label).width / 2;
                        return [label, center - half, center + half];
                    });
                    ctx.restore();
                    return {dates, width: chart.width, title: x.options.title.text,
                            count: chart.data.labels.length};
                """)
                dates = info["dates"]
                case = (width, cls, metric, duration, info)
                assert info["title"].startswith("Data da previsão"), case
                assert len(dates) >= min(2, info["count"]) > 0, case
                assert dates[0][1] >= 0 and dates[-1][2] <= info["width"], case
                gaps = [right[1] - left[2] for left, right in zip(dates, dates[1:])]
                assert all(gap >= 4 for gap in gaps), (case, gaps)
                return min(gaps, default=float("inf"))

            try:
                b.get(origin + "/")
                wait("typeof state!=='undefined' && state.charts.proxyAcoesChart && !state.data.erroAuditoria")
                js("Chart.defaults.animation=false")
                js("document.documentElement.style.scrollBehavior='auto'")
                assert js("return state.returns.indices.series.IFIX.length>=477")
                print(origin, js("return state.data.data"), flush=True)
                for width in (1360, 390, 320):
                    if width < 1000:
                        b.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", {
                            "width": width, "height": 900, "mobile": True, "deviceScaleFactor": 1})
                    for tab in ("psyche", "introducao", "overview", "hibrida", "modelos", "top20", "indicadores"):
                        click("#tab-" + tab)
                        wait(f"document.getElementById('{tab}').getAttribute('aria-hidden')==='false'")
                        fits(tab)
                        if tab == "overview":
                            chart = "overviewPerformanceChart"
                            for mode in ("acoes", "fiis", "misto"):
                                click(f"[data-overview-type={mode}]")
                                for duration in ("1M", "3M", "6M", "12M", "18M", "24M", "ALL"):
                                    period(chart, duration)
                                    assert chart_info(chart)[3] is not None
                                info = chart_info(chart)
                                print(width, mode, info, flush=True)
                                assert info[0] == ("2017-11-06" if mode == "fiis" else "2021-08-23")
                                assert info[4] >= 1
                                assert "CDI" in info[2] and ("IFIX" if mode == "fiis" else "IBOV") in info[2]
                                image(mode, "#" + chart)
                                fits(mode)
                            click("[data-for=overviewPerformanceChart] [data-origin=coletas]")
                            assert chart_info(chart)[0].startswith("2026-07")
                            click("[data-for=overviewPerformanceChart] [data-origin=simulacao]")
                            if width == 1360:
                                js("document.querySelector('#overviewPerformanceChart').closest('.chart-box')"
                                   ".parentElement.querySelector('.csv-download').click()")
                                WebDriverWait(b, 10).until(lambda _: list(Path(tmp).glob("*.csv")))
                                with next(Path(tmp).glob("*.csv")).open(encoding="utf-8-sig") as f:
                                    rows = list(csv.reader(f, delimiter=";"))
                                assert rows[0][1:3] == ["Origem", "Base do trecho"], rows[0]
                                assert rows[1][1] == "Simulação retrospectiva" and len(rows) > 250
                        if tab == "hibrida":
                            chart = "hybridPortfolioChart"
                            period(chart)
                            results = []
                            for preset in js("return Object.keys(HYBRID_PRESETS)"):
                                click(f"[data-hybrid-preset={preset}]")
                                info = chart_info(chart)
                                assert info[0] == "2021-08-23" and "CDI" in info[2], info
                                results.append(info[3])
                            assert len(set(results)) == 5
                            js("const input=document.querySelector('#hybridWeight-acoes_top20');"
                               "input.value='34';input.dispatchEvent(new Event('input',{bubbles:true}))")
                            assert js("return validHybridWeights(hybridSettings.weights)&&hybridSettings.weights.acoes_top20===.34")
                            image("hybrid", "#" + chart)
                            click("[data-for=hybridPortfolioChart] [data-origin=coletas]")
                            assert chart_info(chart)[3] is not None
                            click("[data-for=hybridPortfolioChart] [data-origin=simulacao]")
                            click('[href="#rebalanceamento"][data-quarter-route]')
                            wait("!document.getElementById('rebalanceamento').hidden")
                            click("#quarter-example")
                            totals = js("return document.querySelector('#quarter-output').innerText")
                            assert "55.000,00" in totals and "1.857,14" in totals and "0,00" in totals
                            fits("trimestre")
                            click("#quarter-clear")
                            assert js("return document.querySelector('#quarter-output').hidden")
                            click("#hybrid-mode-mount")
                            wait("document.getElementById('rebalanceamento').hidden")
                        if tab == "modelos":
                            for cls in ("FII", "ACAO"):
                                click(f"[data-ml-type={cls}]")
                                gaps = []
                                for name in ("Hit_Rate_Top20", "Alpha_vs_Score_Top", "Spearman_IC", "Retorno_Top20"):
                                    click(f"[data-ml-metric={name}]")
                                    for duration in ("1M", "3M", "6M", "12M", "18M", "24M", "ALL"):
                                        period("mlPerformanceChart", duration)
                                        gaps.append(ml_dates(cls, name, duration))
                                print(width, cls, f"menor intervalo entre datas do ML: {min(gaps):.1f} px", flush=True)
                                image("ml-fiis" if cls == "FII" else "ml", "#mlPerformanceChart")
                            note = js("return document.getElementById('mlEvolutionNote').textContent")
                            assert "SEQL3" in note and "TCSA3" in note, note
                            values = js("const d=state.charts.mlPerformanceChart.data;"
                                        "return Object.fromEntries(d.datasets.map(s=>[s.label,s.data[d.labels.indexOf('2026-11-02')]]))")
                            print(width, values, flush=True)
                            assert sum(1 for v in values.values() if v is not None and 1.65 < v < 5.01) >= 4
                        if tab == "top20":
                            for mode in ("acoes", "fiis"):
                                click(f"[data-top20-type={mode}]")
                                grid = "#" + mode + "Grid"
                                assert js("return document.querySelector(arguments[0]).children.length", grid) == 20
                                js("const grid=document.querySelector(arguments[0]),input=grid.parentNode.querySelector('input');"
                                   "input.value=grid.firstElementChild.dataset.assetTicker;"
                                   "input.dispatchEvent(new Event('input'));", grid)
                                assert js("return document.querySelector(arguments[0]).children.length", grid) == 1
                                click(grid + " [data-asset-open]")
                                wait("document.querySelector('dialog[open] .asset-chart-date')")
                                click("dialog[open] [data-asset-origin=simulacao]")
                                wait("[...document.querySelectorAll('dialog[open] svg')].some(e=>e.getClientRects().length)")
                                image("modal-" + mode)
                                fits("modal")
                                js("document.querySelector('dialog[open]').close()")
                                js("const input=document.querySelector(arguments[0]).parentNode.querySelector('input');"
                                   "input.value='';input.dispatchEvent(new Event('input'))", grid)
                            click("[data-top20-type=recorrentes]")
                            for mode in ("simulacao", "coletas"):
                                click(f"[data-recurring-origin={mode}]")
                                wait("document.querySelector('#recorrentes-acoes-grid [data-asset-ticker]')")
                                fits("recorrentes")
                        if tab == "indicadores":
                            for name in ("proxyAcoesChart", "proxyFiisChart", "marketChart", "macroChart"):
                                period(name)
                                if name.startswith("proxy"):
                                    assert chart_info(name)[0].startswith("2017" if "Fiis" in name else "2021")
                                    assert "CDI" in chart_info(name)[2]
                            assert "IMOB indisponível" in js("return document.getElementById('proxyFiisNote').textContent")
                            image("indicadores", "#proxyFiisChart")
                        fits(tab)
                    print(width, "sete abas verificadas", flush=True)
            finally:
                errors = [row["message"][:220] for row in b.get_log("browser") if row["level"] == "SEVERE"]
                if errors:
                    print("Chrome", errors[:8], flush=True)
            assert not [e for e in errors if "Uncaught" in e or "/data/historico/" in e or "/ml-audit/" in e]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--origin")
    parser.add_argument("--images", type=Path)
    args = parser.parse_args()
    if args.origin:
        check(args.origin.rstrip("/"), args.images)
    else:
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(DOCS))) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                check(f"http://127.0.0.1:{server.server_port}", args.images)
            finally:
                server.shutdown()

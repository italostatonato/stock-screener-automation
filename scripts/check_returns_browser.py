"""Selenium no painel real. Sem --origin serve exclusivamente docs em localhost."""
import argparse
import calendar
import csv
from datetime import date
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import time

from selenium import webdriver
from selenium.webdriver.support.ui import WebDriverWait


DOCS = Path(__file__).resolve().parents[1] / "docs"
PERIODS = ("ALL", "1M", "3M", "6M", "12M", "18M", "24M", "ALL", "1M", "3M", "ALL")
OVERVIEW = "overviewPerformanceChart"
ORIGINS = {"legado": "Carteiras legadas", "coletas": "Coletas do Radar", "simulacao": "Simulação retrospectiva"}


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def equal(actual, expected, where):
    if expected is None:
        assert actual is None, (where, actual)
    else:
        assert actual is not None and math.isclose(float(actual), expected, abs_tol=1e-7), (
            where, actual, expected)


def cutoff(end, period):
    if period == "ALL":
        return ""
    day = date.fromisoformat(end)
    year, month = divmod(day.year * 12 + day.month - 1 - int(period[:-1]), 12)
    return date(year, month+1, min(day.day, calendar.monthrange(year, month+1)[1])).isoformat()


def blocks(source, kind, period, refs, weekly, selected, weights):
    """Oráculo independente. Cortar pela última tentativa e encerrar ao perder uma das 20 posições."""
    kinds = ("acoes", "fiis") if kind in ("misto", "hibrida") else (kind,)
    legs = [{(r["inicio"], r["fim"]): r for r in source[k] if r["fim"] <= selected} for k in kinds]
    keys = sorted(set.intersection(*(set(leg) for leg in legs)))
    start = cutoff(keys[-1][1], period)
    spans, current = [], []
    for a, b in keys:
        if a < start:
            continue
        rows = [leg[a, b] for leg in legs]
        if any(r["cobertura"] != 20 or r["retorno"] is None or r.get("falhas") for r in rows):
            current = []
            continue
        if not current or current[-1] != a:
            current = [a]
            spans.append(current)
        current.append(b)
    result = []
    for days in spans:
        if weekly:
            days = list({date.fromisoformat(d).isocalendar()[:2]: d for d in days}.values())
        if kind == "hibrida":
            run = []
            for d in days:
                if any(weights[k.lower()] > 0 and d not in refs[k] for k in ("CDI", "IVVB11")):
                    if len(run) > 1:
                        result.append(run)
                    run = []
                else:
                    run.append(d)
            days = run
        elif weekly:
            first = next((i for i, d in enumerate(days) if all(d in refs[k] for k in ("IBOV", "IFIX", "CDI"))), 0)
            if first < len(days)-1:
                days = days[first:]
        if len(days) > 1:
            result.append(days)
    return result


def expected(source, kind, dates, refs, weights):
    """Compor as janelas diretamente dos retornos simples, sem chamar o renderizador."""
    result = {name: [] for name in [kind, "Top 20 Ações", "Top 20 FIIs", *refs]}
    levels = {"acoes": 1., "fiis": 1., "misto": 1.}
    previous = dates[0]
    windows = {k: {r["inicio"]: r for r in source[k]} for k in ("acoes", "fiis")}
    for day in dates:
        for name, data in refs.items():
            value = data[day]/data[dates[0]] if day in data and dates[0] in data else None
            result[name].append(None if value is None else 100*(value-1))
        factors = {}
        for k, label in (("acoes", "Top 20 Ações"), ("fiis", "Top 20 FIIs")):
            if kind not in (k, "misto", "hibrida"):
                continue
            cursor, factor = previous, 1.
            while cursor < day:
                r = windows[k][cursor]
                assert r["cobertura"] == 20 and r["retorno"] is not None and cursor < r["fim"] <= day, r
                factor *= 1 + r["retorno"]
                cursor = r["fim"]
            levels[k] *= factor
            factors[k] = factor
            result[label].append(100*(levels[k]-1))
        if kind == "misto":
            levels[kind] *= (factors["acoes"] + factors["fiis"])/2
        if kind == "hibrida":
            names = dict(acoes_top20="Top 20 Ações", fiis_top20="Top 20 FIIs", cdi="CDI", ivvb11="IVVB11")
            value = sum(w * result[names[k]][-1] for k, w in weights.items() if w)
        else:
            value = 100*(levels[kind]-1)
        result[kind].append(value)
        previous = day
    return result


def run(browser, origin, shots, downloads):
    js = browser.execute_script
    wait = WebDriverWait(browser, 15, poll_frequency=.08)
    browser.get(origin.rstrip("/") + "/")
    wait.until(lambda _: js("return typeof state!=='undefined' && !!state.charts.proxyAcoesChart"))
    js("Chart.defaults.animation=false; document.documentElement.style.scrollBehavior='auto'")
    sources = js("return {simulacao:state.returns.history,coletas:state.returns.observed}")
    observed = sources["coletas"]
    sources["legado"] = {k: [r for r in observed[k] if r["fim"] <= "2026-08-31"] for k in ("acoes", "fiis")}
    sources["coletas"] = {k: [r for r in observed[k] if r["inicio"] >= "2026-08-31"] for k in ("acoes", "fiis")}
    levels = js("return state.returns.indices.series")
    selected = js("return state.selectedDate")
    etf = js("return state.data.benchmarks.IVVB11")
    print(origin, selected, flush=True)

    def click(selector):
        js("""const e=[...document.querySelectorAll(arguments[0])].find(x=>x.getClientRects().length);
            if(!e || e.disabled) throw Error('Controle indisponível '+arguments[0]); e.click()""", selector)

    def shot(name):
        if shots:
            shots.mkdir(exist_ok=True, parents=True)
            time.sleep(.16)
            browser.save_screenshot(str(shots / f"{width}-{name}.png"))

    def export(view):
        before = set(downloads.glob("*.csv"))
        click(panel + " .csv-download")
        path = wait.until(lambda _: next(iter(set(downloads.glob("*.csv")) - before), None))
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f, delimiter=";"))
        dates, series = view["dates"], view["series"]
        assert rows[0][:5] == ["Data", "Origem", "Base do trecho", "Fim do trecho", "Método"], rows[0]
        assert len(rows[0]) == 5 + len(series) and len(rows) == len(dates)+1, (rows[0], len(rows))
        for h, (name, _) in zip(rows[0][5:], series):
            assert h.startswith(name), (h, name)
        for i, r in enumerate(rows[1:]):
            assert len(r) == len(rows[0]) and (r[0], r[2], r[3]) == (dates[i], dates[0], dates[-1]), r
            assert r[1] == ORIGINS[mode] and r[4] == "Top 20", r
            for value, (name, values) in zip(r[5:], series):
                equal(value.replace(",", ".") if value else None, values[i], (name, dates[i], "CSV"))

    def tooltip(view):
        # Acionar o plugin do Chart.js no último ponto e verificar o texto realmente exibido.
        js("""const c=state.charts[arguments[0]], index=c.data.labels.length-1;
          c.canvas.scrollIntoView({block:'center',behavior:'instant'});
          const p=c.getDatasetMeta(0).data[index];
          c.tooltip.setActiveElements([{datasetIndex:0,index}],{x:p.x,y:p.y});c.update('none')""", chart)
        tip = js("""const t=state.charts[arguments[0]].tooltip;
          return [t.opacity, t.title.join(' '),t.body.flatMap(b=>b.lines).join(' ')]""", chart)
        day = date.fromisoformat(view["dates"][-1])
        assert tip[0] and (day.strftime("%d/%m/%Y") in tip[1] or str(day) in tip[1]), tip
        assert "%" in tip[2], tip
        shown = float(tip[2].split("·")[-1].replace("%", "").replace(",", ".").replace("−","-").strip())
        assert abs(shown - view["series"][0][1][-1]) <= .05001, tip
        assert js("return state.charts[arguments[0]].tooltip.footer[0]", chart) == (
            "Base "+date.fromisoformat(view["dates"][0]).strftime("%d/%m/%Y"))
        js("""const slider=document.querySelector(arguments[0]+" input[type=range]");
          slider.value=0;slider.dispatchEvent(new Event("input",{bubbles:true}))""", panel)
        assert js("return document.querySelector(arguments[0]+' .rr-readout b').textContent", panel) == (
            date.fromisoformat(view["dates"][0]).strftime("%d/%m/%Y"))
        js("""const slider=document.querySelector(arguments[0]+" input[type=range]");
          slider.value=slider.max;slider.dispatchEvent(new Event("input",{bubbles:true}))""", panel)

    def read():
        return js("""const [chart,panel]=arguments;
          const one=s=>document.querySelector(panel+' '+s);
          const c=state.charts[chart], range=one('[data-range]'), sel=one('[data-segments]');
          return {dates:c?.data.labels,series:c?.data.datasets.map(d=>[d.label,d.data]),
            ticks:c?.scales.x.ticks.map(t=>t.value),
            metrics:[...document.querySelectorAll(panel+' [data-kpi]')].map(e=>[e.dataset.kpi,e.dataset.value]),
            start:range?.dataset.start,end:range?.dataset.end,n:sel?.options.length,index:sel?.selectedIndex,
            ret:one('[data-kpi=return]')?.dataset.value, dd:one('[data-kpi=drawdown]')?.dataset.value,
            empty:!!one('[data-empty]')?.getClientRects().length,disabled:one('.csv-download')?.disabled,
            refs:[...document.querySelectorAll(panel+' [data-ref][aria-pressed=true]')].map(e=>e.dataset.ref),
            mode:one('[data-origin][aria-pressed=true]')?.dataset.origin,
            period:document.querySelector('.chart-periodbar[data-chart='+chart+'] [aria-pressed=true]')?.dataset.period,
            overflow:document.documentElement.scrollWidth-innerWidth, weights:hybridSettings.weights};""", chart, panel)

    def validate(period, default=True):
        view = read()
        case = (width, chart, kind, mode, period)
        assert view["mode"] == mode and view["period"] == period, case
        assert view["overflow"] <= 0, (case, view["overflow"])
        assert not view["empty"] and not view["disabled"], case
        dates, series = view["dates"], view["series"]
        assert dates == sorted(set(dates)) and dates[-1] <= selected, case
        assert [view["start"], view["end"]] == [dates[0], dates[-1]], case
        assert view["ticks"][0] == 0 and view["ticks"][-1] == len(dates)-1, (case,view["ticks"])
        assert len(view["metrics"]) == 1+len(series), case
        for (name, value), (display, values) in zip(view["metrics"][2:], series[1:]):
            assert name == display
            equal(value or None, values[-1], (case, name, "KPI"))
        source = sources[mode]
        index = dict(levels, IVVB11=source["ivvb11"] if mode == "simulacao" else etf)
        refs = {k: {r["data"]: r["valor"] for r in rows if r["valor"]} for k, rows in index.items()}
        spans = blocks(source, kind, period, refs, mode != "simulacao", selected, view["weights"])
        assert len(spans) == view["n"] and dates in spans, (case, view["n"], len(spans), dates[:2])
        if default:
            longest = max(spans, key=lambda s: (len(s), s[-1]))
            assert dates == longest, (case, dates[:1], longest[:1])
        oracle = expected(source, kind, dates, refs, view["weights"])
        for i, (name, values) in enumerate(series):
            want = oracle[name if i else kind]
            assert len(values) == len(want) == len(dates), (case, name)
            for d, a, b in zip(dates, values, want):
                equal(a, b, (case, name, d))
        portfolio = oracle[kind]
        peak, dd = 100, 0
        for value in portfolio:
            peak = max(peak, 100+value)
            dd = min(dd, 100*((100+value)/peak-1))
        equal(view["ret"], portfolio[-1], (case, "retorno"))
        equal(view["dd"], dd, (case, "queda"))
        return view

    for width in (1360, 390, 320):
        checked_month = False
        browser.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                                dict(width=width, height=1000, mobile=width<1000, deviceScaleFactor=1))
        for tab, chart, kinds in (("overview", OVERVIEW, ("acoes", "fiis", "misto")),
                                  ("hibrida", "hybridPortfolioChart", ("hibrida",)),
                                  ("indicadores", "proxyAcoesChart", ("acoes",)),
                                  ("indicadores", "proxyFiisChart", ("fiis",))):
            click("#tab-"+tab)
            panel = f"[data-for={chart}]"
            for kind in kinds:
                if tab == "overview":
                    click(f"[data-overview-type={kind}]")
                for mode in ORIGINS:
                    click(f"{panel} [data-origin={mode}]")
                    for period in PERIODS:
                        click(f'.chart-periodbar[data-chart={chart}] [data-period="{period}"]')
                        view = validate(period)
                        if (selected == "2026-12-28" and tab == "overview" and
                                kind == "fiis" and mode == "coletas" and period in ("1M", "ALL")):
                            note = js("return document.querySelector(arguments[0]+' .mini-note').textContent", panel)
                            curves = dict(view["series"])
                            assert curves["IFIX"][-1] is None
                            if period == "ALL":
                                assert view["end"] == "2026-11-02" and "Finados" in note
                                assert curves["CDI"][-1] is None
                            else:
                                assert view["end"] == "2026-12-28" and "24/12/2026" in note
                                equal(curves["CDI"][-1], 100*((1+.050788/100)**19-1), "CDI 1M")
                                if not checked_month:
                                    js("document.querySelector(arguments[0]+' .rr-summary')"
                                       ".scrollIntoView({block:'center',behavior:'instant'})", panel)
                                    shot("fiis-cdi-1m")
                                    export(view)
                                    checked_month = True
                    desc = f"{chart}-{kind}-{mode}"
                    print(width, desc, view["n"], view["start"], view["end"], view["ret"], flush=True)
                    if mode == "simulacao" and kind == "misto":
                        js("""const r=document.querySelector(arguments[0]).getBoundingClientRect();
                              scrollBy(0,r.top-180)""", panel)
                        shot(desc+"-filtros")
                    tooltip(view)
                    shot(desc)
                    if width == 1360 or kind == "fiis" and tab == "overview":
                        export(view)
                    if view["n"] > 1:
                        js("""const s=document.querySelector(arguments[0]+' [data-segments]');
                            s.selectedIndex=(s.selectedIndex+1)%s.options.length;
                            s.dispatchEvent(new Event('change',{bubbles:true}))""", panel)
                        other = validate("ALL", False)
                        assert other["start"] != view["start"], desc
                        if tab == "overview" and kind == "fiis":
                            export(other)
                            shot(desc+"-alternativo")
                        # Revisit the same selection after a round trip, then
                        # restore the default segment before changing device.
                        for duration in ("1M", "3M", "ALL"):
                            click(f'.chart-periodbar[data-chart={chart}] [data-period="{duration}"]')
                        assert validate("ALL", False)["dates"] == other["dates"]
                        js("""const s=document.querySelector(arguments[0]+' [data-segments]');
                            s.selectedIndex=arguments[1];s.dispatchEvent(new Event('change',{bubbles:true}))""",
                           panel, view["index"])
                    current = read()
                    cdi = f'{panel} [data-ref="CDI"]'
                    click(cdi)
                    changed = validate("ALL", False)
                    assert ("CDI" in changed["refs"]) != ("CDI" in current["refs"]), desc
                    assert any(n == "CDI" for n, _ in changed["series"][1:]) == ("CDI" in changed["refs"]), desc
                    assert current["dates"] == changed["dates"] and current["ret"] == changed["ret"], desc
                    click(cdi)
                    if tab == "overview" and mode == "simulacao" and kind == "misto":
                        # Todas as oito combinações, inclusive nenhuma referência.
                        for label in ("CDI", "IFIX", "CDI", "IBOV", "CDI", "IFIX", "CDI", "IBOV"):
                            click(f'{panel} [data-ref="{label}"]')
                            compared = validate("ALL")
                            assert compared["dates"] == current["dates"]
                            assert [n for n, _ in compared["series"][1:]] == compared["refs"]
                            if not compared["refs"]:
                                export(compared)
        click("#tab-overview")
        chart, panel = OVERVIEW, f"[data-for={OVERVIEW}]"
        click(panel+" [data-origin=simulacao]")
        js("window.__before=state.returns.history;state.returns.history={...window.__before,acoes:[],fiis:[]};renderOverviewPerformance()")
        try:
            empty = read()
            assert empty["empty"] and empty["disabled"] and not empty.get("dates"), empty
            js("document.querySelector(arguments[0]+' [data-empty]').scrollIntoView({block:'center'})", panel)
            shot("sem-dados")
        finally:
            js("state.returns.history=window.__before;delete window.__before;renderOverviewPerformance()")
        assert read()["dates"]
        errors = [e["message"][:200] for e in browser.get_log("browser") if e["level"] == "SEVERE"]
        assert not errors, errors


def check(origin, shots):
    with TemporaryDirectory() as tmp:
        options = webdriver.ChromeOptions()
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1360,1000")
        options.add_experimental_option("prefs", {"download.default_directory": tmp, "profile.default_content_setting_values.automatic_downloads": 1})
        with webdriver.Chrome(options=options) as browser:
            run(browser, origin, shots, Path(tmp))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--origin")
    parser.add_argument("--shots", type=Path)
    args = parser.parse_args()
    if args.origin:
        check(args.origin, args.shots)
    else:
        with ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(DOCS))) as server:
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                check(f"http://127.0.0.1:{server.server_port}", args.shots)
            finally:
                server.shutdown()

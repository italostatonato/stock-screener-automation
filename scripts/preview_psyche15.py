"""Gera HTML portátil privado no cache. Sem acesso à rede para abrir o painel."""
from base64 import b64encode
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if __package__ in (None, ""):
    sys.path.insert(0, str(ROOT))
from src.psyche15_store import BUNDLE, health

CACHE = ROOT / ".radar-cache/psyche15"
DOCS = ROOT / "docs"
ASSETS = DOCS / "assets/psyche"


def asset(name, mime):
    return "data:" + mime + ";base64," + b64encode((ASSETS / name).read_bytes()).decode()


def build():
    data = CACHE / "preview/data"
    health(data)
    payload = {"data/psyche15/" + f.name: json.loads(f.read_bytes())
               for f in (data/BUNDLE).glob("*.json")}
    for cls in ("acoes", "fiis"):
        name = "fichas_" + cls + ".json"
        payload[name] = json.loads((CACHE/"auditoria"/name).read_bytes())
    css = (ASSETS/"psyche15.css").read_text(encoding="utf8")
    for font in ASSETS.glob("*.ttf"):
        css = css.replace("url(" + font.name + ")", "url(" + asset(font.name, "font/ttf") + ")")
    js = (ASSETS/"psyche15.js").read_text(encoding="utf8")
    start = js.index("  async function get(path)")
    end = js.index("  async function load(source)", start)
    embedded = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    js = (js[:start] + "  const files=" + embedded +
          ";\n  async function get(path){ if(!Object.hasOwn(files,path)) throw Error(path);return files[path]; }\n"
          + js[end:]).replace("if(trial&&['localhost','127.0.0.1'].includes(location.hostname)&&"
                              "new URLSearchParams(location.search).has('fichas'))", "if(trial)")
    if "fetch(" in js or "</script" in js.lower():
        raise ValueError("A prévia precisa ser autocontida")
    html = (DOCS/"psyche15.html").read_text(encoding="utf8")
    html = html.replace('<link rel="stylesheet" href="assets/psyche/psyche15.css">', "<style>"+css+"</style>")
    html = html.replace('<script defer src="assets/psyche/psyche15.js"></script>', "")
    html = html.replace("assets/psyche/psyche-symbol.png", asset("psyche-symbol.png", "image/png"))
    html = html.replace("</body>", "<script>" + js + "</script></body>")
    html = html.replace('href="index.html#', 'href="https://italostatonato.github.io/stock-screener-automation/#')
    html = html.replace("Prévia em validação.", "Prévia privada em validação. Não redistribuir.")
    target = CACHE/"Radar-Psyche-15.html"
    target.write_text(html, encoding="utf8", newline="\n")
    print(target)


if __name__ == "__main__":
    build()

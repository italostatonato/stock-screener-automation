"""Projeção pública dos rankings. A série retrospectiva nunca recebe coletas."""
from __future__ import annotations

from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile

KEYS = {"acoes": "Ação", "fiis": "FUNDOS"}
START = {"acoes": "2021-08-23", "fiis": "2017-11-06"}
END = "2026-12-21"
COLLECTION = "RECALCULO_COLETA"
TRIAL = "SIMULACAO_RETROSPECTIVA"
FILES = {COLLECTION: "coletas.json", TRIAL: "simulacao.json"}
SOURCES = {"fundamentus", "legado", "fundsexplorer", "local", "investsite", "brapi"}
# A conciliação depende de versões de coleta que não foram recuperadas.
CONFLICTS = {"acoes": "2026-06-24", "fiis": "2026-06-23"}


def method(cfg):
    h = hashlib.sha256(json.dumps(cfg["filters"], sort_keys=True).encode())
    for name in ("scorer.py", "filters.py", "cleaner.py"):
        h.update(Path(__file__).with_name(name).read_text(encoding="utf8").encode())
    return h.hexdigest()


def empty(kind, cfg):
    return {"schema": 1, "tipo": kind, "metodo": method(cfg), "acoes": {}, "fiis": {}}


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def write(path, data):
    text = json.dumps(data, ensure_ascii=False, allow_nan=False, sort_keys=True, separators=(",", ":"))
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write((text + "\n").encode("utf8"))
    tmp = Path(f.name)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def validate_record(row, trial):
    fields = {"universo", "elegiveis", "pisos", "dy", "top", "sensibilidade" if trial else "fonte"}
    if set(row) != fields:
        raise ValueError("Campos públicos inesperados no histórico")
    counts = [row[k] for k in ("universo", "pisos", "dy", "elegiveis")]
    if not all(type(n) is int for n in counts) or counts != sorted(counts, reverse=True) or counts[-1] < 20:
        raise ValueError("Cobertura ou elegibilidade inválida")
    if trial:
        n = row["sensibilidade"]
        if type(n) is not int or not 0 <= n <= 20:
            raise ValueError("Sensibilidade inválida")
    elif row["fonte"] not in SOURCES:
        raise ValueError("Fonte de coleta desconhecida")
    top = row["top"]
    if len(top) != 20 or len({t for t, _ in top}) != 20:
        raise ValueError("Top 20 incompleto ou duplicado")
    for ticker, score in top:
        if not re.fullmatch(r"[A-Z][A-Z0-9]{3,11}", ticker) or type(score) not in (int, float) or not 0 <= score <= 100:
            raise ValueError("Código ou nota inválida")
    if top != sorted(top, key=lambda x: (-x[1], x[0])):
        raise ValueError("Ordenação do ranking inválida")


def validate(data, kind, *, latest=None):
    if (set(data) != {"tipo", "schema", "metodo", *KEYS} or data["schema"] != 1
            or data["tipo"] != kind or not re.fullmatch("[0-9a-f]{64}", data["metodo"])):
        raise ValueError("Identidade do histórico inválida")
    for cls, key in KEYS.items():
        series = data[cls]
        if not series or (CONFLICTS[cls] in series and kind == COLLECTION):
            raise ValueError("Série vazia ou conflito de versão não resolvido")
        if kind == TRIAL:
            first = date.fromisoformat(START[cls])
            weeks = (date.fromisoformat(END) - first).days // 7 + 1
            expected = [(first + timedelta(weeks=i)).isoformat() for i in range(weeks)]
            if sorted(series) != expected:
                raise ValueError("Calendário retrospectivo divergente")
        for day, row in series.items():
            if date.fromisoformat(day).isoformat() != day:
                raise ValueError("Data de ranking inválida")
            validate_record(row, kind == TRIAL)
        if latest is not None:
            day = latest["data"]
            if max(series) != day or series[day]["top"] != [[r[key], r["score"]] for r in latest[cls]]:
                raise ValueError(f"Recálculo de {cls} diverge da última coleta")


def collection_row(cls, top, base, cfg, source):
    """Contagens depois da limpeza da classe e antes da nota de corte."""
    floors = cfg["filters"]
    if cls == "acoes":
        rules = floors["acoes"]
        ok = (base["Preço/VPA"].gt(0) & base["EV/EBITDA"].gt(0)
              & base["Volume Diário Médio (3 meses)"].gt(rules["volume_min"])
              & base["Market Cap Empresa"].gt(rules["market_cap_min"]))
        dy = "Dividend Yield"
    else:
        ok = (base["P/VP"].gt(0) & base["LIQUIDEZ DIÁRIA (R$)"].gt(floors["liquidez_min"])
              & base["PATRIMÔNIO LÍQUIDO"].gt(floors["patrimonio_min"]))
        dy = "DY (12M) MÉDIA"
    row = dict(fonte=source, universo=len(base), pisos=int(ok.sum()), dy=int(base.loc[ok, dy].count()),
               elegiveis=int(base.Status.str.startswith(("Rank #", "Aprovado")).sum()),
               top=[[t, float(s)] for t, s in top[[KEYS[cls], "Score"]].itertuples(index=False, name=None)])
    validate_record(row, False)
    return row


def append_collection(directory, day, cfg, inputs):
    """Atualização atômica das duas classes no mesmo corte, sem consultar a simulação."""
    path = directory / "historico" / FILES[COLLECTION]
    data = read(path)
    if data["metodo"] != method(cfg):
        raise ValueError("A regra mudou. Gere uma nova revisão do histórico antes de publicar.")
    snapshot = read(directory / f"{day}.json")
    if snapshot["data"] != day:
        raise ValueError("Snapshot de outra data")
    for cls in KEYS:
        top, base, source = inputs[cls]
        data[cls][day] = collection_row(cls, top, base, cfg, source)
    validate(data, COLLECTION, latest=snapshot)
    write(path, data)


def check_release(directory, latest):
    histories = {kind: read(directory / "historico" / name) for kind, name in FILES.items()}
    validate(histories[TRIAL], TRIAL)
    validate(histories[COLLECTION], COLLECTION, latest=latest)
    if histories[COLLECTION]["metodo"] != histories[TRIAL]["metodo"]:
        raise ValueError("Versões do método incompatíveis")
    index = set(read(directory / "index.json"))
    for cls in KEYS:
        dates = set(histories[COLLECTION][cls])
        if dates - index or any(d > END and d not in dates for d in index):
            raise ValueError(f"Coletas de {cls} inconsistentes com o índice publicado")
    return histories

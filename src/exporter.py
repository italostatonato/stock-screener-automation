"""exporter.py — Exporta os dados do screener para JSON consumido pelo dashboard web."""

import json
import logging
import os
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src.ml_confidence import add_confidence_to_performance_records, build_ml_confidence_summary
from src.ml_horizons import prediction_horizons, predictions_for_horizon
from src.scorer import score_breakdown_acao, score_breakdown_fii
logger = logging.getLogger(__name__)


HYBRID_PORTFOLIO_WEIGHTS = {
    "acoes_top20": 0.30,
    "fiis_top20": 0.30,
    "cdi": 0.20,
    "ivvb11": 0.20,
}

ML_MIN_VALID_WINDOWS = 3
ML_MAX_ABS_EXPECTED_RETURN = 0.50
DASHBOARD_KPI_HISTORY_FILENAME = "kpi-history.json"


def _safe(val):
    if val is None or val is pd.NA or val is pd.NaT:
        return None
    if isinstance(val, (float, np.floating)) and not np.isfinite(val):
        return None
    if isinstance(val, (np.integer,)):
        return int(val)
    if isinstance(val, (np.floating,)):
        return round(float(val), 4)
    if isinstance(val, (np.bool_,)):
        return bool(val)
    return val


def _finite_number(value):
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return round(number, 4) if np.isfinite(number) else None


def _record_mean(records: list[dict], keys: tuple[str, ...]):
    values = []
    for record in records or []:
        value = next((record.get(key) for key in keys if record.get(key) is not None), None)
        number = _finite_number(value)
        if number is not None:
            values.append(number)
    return round(float(np.mean(values)), 4) if values else None


def _dashboard_kpi_history_row(payload: dict, fallback_date: str) -> dict:
    """Extrai apenas as métricas necessárias para comparativos e sparklines."""
    kpis = payload.get("kpis") or {}
    fiis = payload.get("fiis") or []
    acoes = payload.get("acoes") or []
    return {
        "data": str(payload.get("data") or fallback_date)[:10],
        "dyFiis": _finite_number(kpis.get("dy_medio_fiis_carteira"))
        if kpis.get("dy_medio_fiis_carteira") is not None
        else _record_mean(fiis, ("DIVIDEND YIELD",)),
        "pvpFiis": _finite_number(kpis.get("pvp_medio_fiis_carteira"))
        if kpis.get("pvp_medio_fiis_carteira") is not None
        else _record_mean(fiis, ("P/VP",)),
        "scoreFiis": _finite_number(kpis.get("score_medio_fiis_carteira"))
        if kpis.get("score_medio_fiis_carteira") is not None
        else _record_mean(fiis, ("score", "Score")),
        "scoreAcoes": _finite_number(kpis.get("score_medio_acoes_carteira"))
        if kpis.get("score_medio_acoes_carteira") is not None
        else _record_mean(acoes, ("score", "Score")),
    }


def rebuild_dashboard_kpi_history(output_dir: str) -> list[dict]:
    """Gera um histórico compacto para evitar baixar todos os snapshots no navegador."""
    rows = []
    for filename in os.listdir(output_dir):
        if not filename.endswith(".json") or filename in {"index.json", DASHBOARD_KPI_HISTORY_FILENAME}:
            continue
        stem = filename[:-5]
        try:
            normalized_date = pd.to_datetime(stem).strftime("%Y-%m-%d")
        except Exception:
            continue
        path = os.path.join(output_dir, filename)
        try:
            with open(path, encoding="utf-8") as source:
                payload = json.load(source)
            rows.append(_dashboard_kpi_history_row(payload, normalized_date))
        except (OSError, ValueError, TypeError) as exc:
            logger.warning("Snapshot ignorado no histórico compacto (%s): %s", filename, exc)

    rows.sort(key=lambda row: row["data"])
    history_path = os.path.join(output_dir, DASHBOARD_KPI_HISTORY_FILENAME)
    temp_path = f"{history_path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as target:
        json.dump({"version": 1, "items": rows}, target, ensure_ascii=False, separators=(",", ":"))
    os.replace(temp_path, history_path)
    return rows


def _usable_asset_name(value, ticker: str) -> str | None:
    text = str(value or "").strip()
    if not text:
        return None
    normalized = text.upper().replace(".SA", "")
    return text if normalized != str(ticker or "").strip().upper() else None


def _enrich_asset_names(
    fiis_records: list[dict],
    acoes_records: list[dict],
    market_data: dict,
    prev_data: dict,
) -> tuple[list[dict], list[dict]]:
    """Preenche nomes completos sem apagar um nome válido já coletado.

    A consulta de nomes é best-effort. Se a fonte externa falhar em uma semana,
    o último snapshot preserva a denominação conhecida do ativo.
    """
    names = {
        str(ticker).strip().upper(): str(name).strip()
        for ticker, name in (market_data.get("asset_names", {}) or {}).items()
        if _usable_asset_name(name, ticker)
    }
    prev_fiis = {
        str(row.get("FUNDOS") or "").strip().upper(): row
        for row in prev_data.get("fiis", [])
    }
    prev_acoes = {
        str(row.get("Ação") or "").strip().upper(): row
        for row in prev_data.get("acoes", [])
    }

    enriched_fiis = []
    for original in fiis_records:
        row = dict(original)
        ticker = str(row.get("FUNDOS") or "").strip().upper()
        previous = prev_fiis.get(ticker, {})
        candidates = [
            row.get("NOME"), row.get("Nome"), row.get("NOME DO FUNDO"),
            row.get("RAZÃO SOCIAL"), names.get(ticker),
            previous.get("NOME"), previous.get("Nome"),
            previous.get("NOME DO FUNDO"), previous.get("RAZÃO SOCIAL"),
        ]
        full_name = next(
            (candidate for candidate in candidates if _usable_asset_name(candidate, ticker)),
            None,
        )
        if full_name:
            row["NOME"] = full_name
        enriched_fiis.append(row)

    enriched_acoes = []
    for original in acoes_records:
        row = dict(original)
        ticker = str(row.get("Ação") or "").strip().upper()
        previous = prev_acoes.get(ticker, {})
        candidates = [row.get("Empresa"), names.get(ticker), previous.get("Empresa")]
        full_name = next(
            (candidate for candidate in candidates if _usable_asset_name(candidate, ticker)),
            None,
        )
        if full_name:
            row["Empresa"] = full_name
        enriched_acoes.append(row)

    return enriched_fiis, enriched_acoes


def _df_to_records(df: pd.DataFrame, cols: list) -> list:
    if df is None or df.empty:
        return []

    existing = [c for c in cols if c in df.columns]
    records = []

    for _, row in df[existing].iterrows():
        records.append({col: _safe(row[col]) for col in existing})

    return records


def _serie_to_records(df_serie) -> list:
    if df_serie is None or (hasattr(df_serie, "empty") and df_serie.empty):
        return []

    out = []
    for _, r in df_serie.iterrows():
        out.append({
            "data": pd.to_datetime(r["data"]).strftime("%Y-%m-%d"),
            "valor": _safe(r["valor"]),
        })
    return out


def _base100_records(df_serie) -> list:
    """Converte uma série de valores absolutos em base 100.

    Uso principal: IBOV/IFIX/IMOB. Isso evita comparar índice em pontos
    contra carteira em retorno percentual/proxy. Tudo passa a ser crescimento.
    """
    records = _serie_to_records(df_serie)
    clean = [r for r in records if r.get("valor") is not None]

    if not clean:
        return []

    first = float(clean[0]["valor"])
    if first == 0:
        return []

    return [
        {
            "data": r["data"],
            "valor": round(float(r["valor"]) / first * 100, 4),
        }
        for r in clean
    ]


def _calc_tendencia(val_hoje, val_anterior, threshold_pct=2.0) -> str:
    if val_hoje is None or val_anterior is None:
        return "neutro"

    try:
        variacao = (float(val_hoje) - float(val_anterior)) / abs(float(val_anterior)) * 100
        if variacao > threshold_pct:
            return "subindo"
        if variacao < -threshold_pct:
            return "caindo"
        return "estavel"
    except (ZeroDivisionError, TypeError, ValueError):
        return "neutro"


def _load_previous_json(data_dir: str, data_hoje: str, days_back: int = 1) -> dict:
    try:
        index_path = os.path.join(data_dir, "index.json")
        if not os.path.exists(index_path):
            return {}

        with open(index_path, encoding="utf-8") as f:
            datas = json.load(f)

        cutoff = (date.fromisoformat(data_hoje) - timedelta(days=days_back)).isoformat()
        datas_anteriores = [d for d in sorted(datas, reverse=True) if d <= cutoff]
        if not datas_anteriores:
            return {}

        prev_path = os.path.join(data_dir, f"{datas_anteriores[0]}.json")
        if not os.path.exists(prev_path):
            return {}

        with open(prev_path, encoding="utf-8") as f:
            return json.load(f)

    except Exception as e:
        logger.warning(f"Nao foi possivel carregar JSON anterior: {e}")
        return {}


def _add_tendencias_fiis(records: list, prev_data: dict) -> list:
    prev_fiis = {r["FUNDOS"]: r for r in prev_data.get("fiis", []) if "FUNDOS" in r}
    cols_tendencia = ["DIVIDEND YIELD", "P/VP", "LIQUIDEZ DIÁRIA (R$)", "VOLATILIDADE"]

    for rec in records:
        ticker = rec.get("FUNDOS")
        prev = prev_fiis.get(ticker, {})
        rec["tendencias"] = {
            col: _calc_tendencia(rec.get(col), prev.get(col))
            for col in cols_tendencia
            if col in rec
        }

    return records


def _add_tendencias_acoes(records: list, prev_data: dict) -> list:
    prev_acoes = {r["Ação"]: r for r in prev_data.get("acoes", []) if "Ação" in r}
    cols_tendencia = ["Dividend Yield", "Preço/VPA", "ROA", "Margem Líquida"]

    for rec in records:
        ticker = rec.get("Ação")
        prev = prev_acoes.get(ticker, {})
        rec["tendencias"] = {
            col: _calc_tendencia(rec.get(col), prev.get(col))
            for col in cols_tendencia
            if col in rec
        }

    return records


def _mean_numeric(df: pd.DataFrame, col: str):
    if df is None or df.empty or col not in df.columns:
        return None
    serie = pd.to_numeric(df[col], errors="coerce").dropna()
    if serie.empty:
        return None
    return _safe(serie.mean())


def _calc_kpis(top_fiis, top_acoes, fii_universe, acoes_universe) -> dict:
    """Calcula KPIs do dashboard com comparativo Top 20 vs universo geral.

    Convenção:
    - *_carteira: média dos ativos selecionados no Top 20 do dia.
    - *_mercado e *_geral: média do universo completo analisado no mesmo dia.

    Exportamos *_mercado e *_geral como aliases para evitar quebra no frontend
    caso snapshots antigos ou componentes diferentes usem nomenclaturas distintas.
    """
    kpis = {}

    kpis["dy_medio_fiis_carteira"] = _mean_numeric(top_fiis, "DIVIDEND YIELD")
    kpis["dy_medio_fiis_mercado"] = _mean_numeric(fii_universe, "DIVIDEND YIELD")
    kpis["dy_medio_fiis_geral"] = kpis["dy_medio_fiis_mercado"]

    kpis["pvp_medio_fiis_carteira"] = _mean_numeric(top_fiis, "P/VP")
    kpis["pvp_medio_fiis_mercado"] = _mean_numeric(fii_universe, "P/VP")
    kpis["pvp_medio_fiis_geral"] = kpis["pvp_medio_fiis_mercado"]

    kpis["score_medio_fiis_carteira"] = _mean_numeric(top_fiis, "Score")
    kpis["score_medio_fiis_mercado"] = _mean_numeric(fii_universe, "Score")
    kpis["score_medio_fiis_geral"] = kpis["score_medio_fiis_mercado"]

    kpis["dy_medio_acoes_carteira"] = _mean_numeric(top_acoes, "Dividend Yield")
    kpis["dy_medio_acoes_mercado"] = _mean_numeric(acoes_universe, "Dividend Yield")
    kpis["dy_medio_acoes_geral"] = kpis["dy_medio_acoes_mercado"]

    kpis["score_medio_acoes_carteira"] = _mean_numeric(top_acoes, "Score")
    kpis["score_medio_acoes_mercado"] = _mean_numeric(acoes_universe, "Score")
    kpis["score_medio_acoes_geral"] = kpis["score_medio_acoes_mercado"]

    kpis["total_fiis_universo"] = int(len(fii_universe)) if fii_universe is not None else 0
    kpis["total_acoes_universo"] = int(len(acoes_universe)) if acoes_universe is not None else 0

    return kpis

def _base100_records_from_date(df_serie, start_date: pd.Timestamp | None = None) -> list:
    """Converte série absoluta em base 100 a partir de uma data de início.

    Se a carteira começa em uma data posterior ao último ponto disponível do
    benchmark, devolve pelo menos um ponto em 100 na data de início. Isso evita
    gráfico em branco no primeiro dia de histórico real.
    """
    records = _serie_to_records(df_serie)
    clean_all = []

    for r in records:
        if r.get("valor") is None:
            continue
        try:
            data = pd.to_datetime(r["data"]).normalize()
            valor = float(r["valor"])
        except (TypeError, ValueError):
            continue
        clean_all.append({"data_ts": data, "data": data.strftime("%Y-%m-%d"), "valor": valor})

    clean_all = sorted(clean_all, key=lambda x: x["data_ts"])
    # Um único fechamento não contém variação e não pode ser apresentado como
    # benchmark plano. É melhor sinalizar indisponibilidade do que sugerir 0%.
    if len({r["data"] for r in clean_all}) < 2:
        return []

    if start_date is None:
        clean = clean_all
        base_value = float(clean[0]["valor"])
        base_date = clean[0]["data_ts"]
    else:
        start_date = pd.Timestamp(start_date).normalize()
        anteriores = [r for r in clean_all if r["data_ts"] <= start_date]
        posteriores = [r for r in clean_all if r["data_ts"] >= start_date]

        if anteriores:
            base_value = float(anteriores[-1]["valor"])
        elif posteriores:
            base_value = float(posteriores[0]["valor"])
        else:
            return []

        base_date = start_date
        clean = [r for r in clean_all if r["data_ts"] >= start_date]

        # Se ainda não existe fechamento de benchmark após a data da carteira,
        # mantém o ponto inicial em 100. O próximo pregão preencherá a sequência.
        if not clean:
            return [{"data": start_date.strftime("%Y-%m-%d"), "valor": 100.0}]

        # Garante que todas as séries comparativas nasçam exatamente na mesma data.
        if clean[0]["data_ts"] != start_date:
            clean = [{"data_ts": start_date, "data": start_date.strftime("%Y-%m-%d"), "valor": base_value}] + clean

    if base_value == 0:
        return []

    out = []
    for r in clean:
        out.append({
            "data": r["data"],
            "valor": round(float(r["valor"]) / base_value * 100, 4),
        })

    if start_date is not None and (not out or out[0]["data"] != base_date.strftime("%Y-%m-%d")):
        out.insert(0, {"data": base_date.strftime("%Y-%m-%d"), "valor": 100.0})

    return out


def _normalize_ticker_series(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.upper()


def _load_parquet_safe(path: str) -> pd.DataFrame:
    try:
        if not os.path.exists(path):
            return pd.DataFrame()
        return pd.read_parquet(path)
    except Exception as e:
        logger.warning(f"Nao foi possivel carregar parquet {path}: {e}")
        return pd.DataFrame()


def _ranking_movements(output_dir, data_dir, date, acoes, fiis):
    previous = _load_previous_json(output_dir, date, days_back=7)
    previous_date = previous.get("data")
    if not previous_date:
        return {}
    movements = {"data_anterior": previous_date}
    snapshots = os.path.join(data_dir, "lake", "snapshots")
    classes = (
        ("acoes", "Ação", "acoes_universe.parquet", acoes, score_breakdown_acao),
        ("fiis", "FUNDOS", "fii_universe.parquet", fiis, score_breakdown_fii),
    )
    for key, ticker_col, filename, current, breakdown in classes:
        current_tickers = {row[ticker_col] for row in current if row.get(ticker_col)}
        previous_tickers = {row[ticker_col] for row in previous.get(key, []) if row.get(ticker_col)}
        changed = current_tickers ^ previous_tickers
        if not current_tickers or not previous_tickers or not changed:
            continue
        before = _load_parquet_safe(os.path.join(snapshots, previous_date, filename))
        after = _load_parquet_safe(os.path.join(snapshots, date, filename))
        if any(not {ticker_col, "Status", "Score"}.issubset(frame.columns) for frame in (before, after)):
            continue
        entries = {}
        for ticker in sorted(changed):
            first = before[before[ticker_col].eq(ticker)]
            last = after[after[ticker_col].eq(ticker)]
            detail = {}
            for name, rows in (("anterior", first), ("atual", last)):
                if len(rows) == 1:
                    detail[name] = {"status": _safe(rows.iloc[0]["Status"]), "score": _safe(rows.iloc[0]["Score"])}
                elif rows.empty:
                    detail[name] = {"status": "Ativo ausente do universo coletado"}
            if len(first) == len(last) == 1:
                factors = []
                initial = breakdown(first.iloc[0], before)
                final = breakdown(last.iloc[0], after)
                # Guard against applying today's formula to snapshots scored with other weights.
                reconstructed = [_finite_number(row.iloc[0]["Score"]) for row in (first, last)]
                values = [sum((item["percentil"] if item["percentil"] is not None else 50.0) * item["peso"]
                              for item in parts.values()) for parts in (initial, final)]
                if all(score is not None and abs(score - value) <= 0.10 for score, value in zip(reconstructed, values)):
                    for indicator, old in initial.items():
                        new = final[indicator]
                        if old["percentil"] is None or new["percentil"] is None:
                            continue
                        points = round((new["percentil"] - old["percentil"]) * new["peso"], 2)
                        if points:
                            factors.append({"indicador": indicator, "pontos": points})
                    detail["fatores"] = sorted(factors, key=lambda factor: -abs(factor["pontos"]))[:2]
            if detail:
                entries[ticker] = detail
        movements[key] = entries
    return movements


def _combine_current_frames(*frames: pd.DataFrame) -> pd.DataFrame:
    """Combina universo atual e Top 20 para buscar indicadores correntes."""
    valid = [f for f in frames if isinstance(f, pd.DataFrame) and not f.empty]
    if not valid:
        return pd.DataFrame()
    return pd.concat(valid, ignore_index=True, sort=False)


def _current_indicator_lookup(df: pd.DataFrame, ticker_col: str, field_map: dict) -> dict:
    """Cria lookup ticker -> indicadores atuais para a aba Recorrentes.

    A recorrência vem do histórico de carteiras; os indicadores atuais vêm do
    último universo processado no dia. Assim, um ativo recorrente exibe preço,
    DY e múltiplo de valuation do snapshot mais recente, quando disponível.
    """
    if df is None or df.empty or ticker_col not in df.columns:
        return {}

    current = df.copy()
    current["Ticker_norm"] = _normalize_ticker_series(current[ticker_col])
    current = current.dropna(subset=["Ticker_norm"])
    current = current[current["Ticker_norm"].ne("")]
    current = current.drop_duplicates("Ticker_norm", keep="last")

    out = {}
    for _, row in current.iterrows():
        ticker = row.get("Ticker_norm")
        payload = {}
        for out_key, col in field_map.items():
            payload[out_key] = _safe(row.get(col)) if col in current.columns else None
        out[ticker] = payload
    return out


def _build_portfolio_base100_from_history(
    tipo: str,
    carteira_path: str,
    historico_path: str,
    ticker_col: str,
    price_col: str,
    rebalance_dates: list[pd.Timestamp] | None = None,
) -> list:
    """
    Calcula a evolução da carteira Top 20 em base 100.

    Para cada intervalo entre snapshots, usa a composição da
    carteira no início do período e a última cotação disponível
    até cada uma das datas.
    """

    carteiras = _load_parquet_safe(carteira_path)
    historico = _load_parquet_safe(historico_path)

    required_carteira = {
        "Data_Carteira",
        "Tipo",
        "Ticker",
    }

    required_hist = {
        "Data_Execucao",
        ticker_col,
        price_col,
    }

    if carteiras.empty or historico.empty:
        return []

    if not required_carteira.issubset(carteiras.columns):
        logger.warning(
            "Carteiras sem colunas esperadas para %s",
            tipo,
        )
        return []

    if not required_hist.issubset(historico.columns):
        logger.warning(
            "Histórico sem colunas esperadas para %s",
            tipo,
        )
        return []

    c = carteiras.copy()
    h = historico.copy()

    c["Tipo"] = (
        c["Tipo"]
        .astype(str)
        .str.upper()
        .str.strip()
    )

    c = c[
        c["Tipo"].eq(tipo.upper())
    ].copy()

    if c.empty:
        return []

    c["Data_Carteira"] = (
        pd.to_datetime(
            c["Data_Carteira"],
            errors="coerce",
        )
        .dt.normalize()
    )

    c["Ticker_norm"] = _normalize_ticker_series(
        c["Ticker"]
    )

    c = c.dropna(
        subset=["Data_Carteira"]
    )

    c = c[
        c["Ticker_norm"].ne("")
    ]

    c = c.drop_duplicates(
        subset=[
            "Data_Carteira",
            "Ticker_norm",
        ],
        keep="last",
    )

    if rebalance_dates is not None:
        allowed_dates = pd.DatetimeIndex(pd.to_datetime(rebalance_dates)).normalize()
        c = c[c["Data_Carteira"].isin(allowed_dates)].copy()
        if c.empty:
            return []

    h["Data_Execucao"] = (
        pd.to_datetime(
            h["Data_Execucao"],
            errors="coerce",
        )
        .dt.normalize()
    )

    h["Ticker_norm"] = _normalize_ticker_series(
        h[ticker_col]
    )

    h["Preco_norm"] = pd.to_numeric(
        h[price_col],
        errors="coerce",
    )

    h = h.dropna(
        subset=[
            "Data_Execucao",
            "Ticker_norm",
            "Preco_norm",
        ]
    )

    h = h[
        h["Preco_norm"] > 0
    ]

    h = (
        h.sort_values(
            [
                "Data_Execucao",
                "Ticker_norm",
            ]
        )
        .drop_duplicates(
            subset=[
                "Data_Execucao",
                "Ticker_norm",
            ],
            keep="last",
        )
    )

    if h.empty:
        return []

    price_matrix = (
        h.pivot(
            index="Data_Execucao",
            columns="Ticker_norm",
            values="Preco_norm",
        )
        .sort_index()
        .ffill()
    )

    dates = sorted(
        c["Data_Carteira"]
        .dropna()
        .unique()
    )

    dates = [
        pd.Timestamp(d).normalize()
        for d in dates
    ]

    if not dates:
        return []

    valor = 100.0

    out = [
        {
            "data": dates[0].strftime("%Y-%m-%d"),
            "valor": 100.0,
        }
    ]

    for i in range(len(dates) - 1):
        inicio = dates[i]
        fim = dates[i + 1]

        tickers = (
            c.loc[
                c["Data_Carteira"].eq(inicio),
                "Ticker_norm",
            ]
            .dropna()
            .unique()
            .tolist()
        )

        if not tickers:
            out.append(
                {
                    "data": fim.strftime("%Y-%m-%d"),
                    "valor": round(valor, 4),
                }
            )
            continue

        hist_inicio = price_matrix.loc[
            price_matrix.index <= inicio
        ]

        hist_fim = price_matrix.loc[
            price_matrix.index <= fim
        ]

        if hist_inicio.empty or hist_fim.empty:
            out.append(
                {
                    "data": fim.strftime("%Y-%m-%d"),
                    "valor": round(valor, 4),
                }
            )
            continue

        p0 = (
            hist_inicio
            .iloc[-1]
            .reindex(tickers)
        )

        p1 = (
            hist_fim
            .iloc[-1]
            .reindex(tickers)
        )

        valid = (
            p0.notna()
            & p1.notna()
            & (p0 > 0)
            & (p1 > 0)
        )

        if not valid.any():
            out.append(
                {
                    "data": fim.strftime("%Y-%m-%d"),
                    "valor": round(valor, 4),
                }
            )
            continue

        retorno_periodo = float(
            ((p1[valid] / p0[valid]) - 1.0).mean()
        )

        valor *= (
            1.0 + retorno_periodo
        )

        out.append(
            {
                "data": fim.strftime("%Y-%m-%d"),
                "valor": round(valor, 4),
            }
        )

    return out

def _series_start_date(series: list) -> pd.Timestamp | None:
    if not series:
        return None
    try:
        return pd.to_datetime(series[0]["data"]).normalize()
    except Exception:
        return None


def _benchmark_dict_from_start(benchmarks: dict, names: list[str], start_date: pd.Timestamp | None) -> dict:
    out = {}
    for name in names:
        serie = benchmarks.get(name)
        out[name] = _base100_records_from_date(serie, start_date)
    return out


def _records_as_series(records: list) -> pd.Series:
    """Normaliza uma lista ``data/valor`` como série temporal numérica."""
    if not records:
        return pd.Series(dtype=float)

    frame = pd.DataFrame(records)
    if not {"data", "valor"}.issubset(frame.columns):
        return pd.Series(dtype=float)

    frame["data"] = pd.to_datetime(frame["data"], errors="coerce").dt.normalize()
    frame["valor"] = pd.to_numeric(frame["valor"], errors="coerce")
    frame = frame.dropna(subset=["data", "valor"])
    frame = frame[frame["valor"] > 0]
    if frame.empty:
        return pd.Series(dtype=float)

    return (
        frame.sort_values("data")
        .drop_duplicates("data", keep="last")
        .set_index("data")["valor"]
        .astype(float)
    )


def _align_and_rebase_series(series: pd.Series, dates: pd.DatetimeIndex) -> list:
    """Alinha por último valor conhecido e rebasa a série para 100."""
    if series.empty or dates.empty:
        return []

    full_index = series.index.union(dates).sort_values()
    aligned = series.reindex(full_index).ffill().reindex(dates)
    if aligned.empty or aligned.isna().any() or float(aligned.iloc[0]) == 0:
        return []

    rebased = aligned / float(aligned.iloc[0]) * 100.0
    return [
        {"data": date.strftime("%Y-%m-%d"), "valor": round(float(value), 4)}
        for date, value in rebased.items()
    ]


def _build_hybrid_portfolio(
    acoes_series: list,
    fiis_series: list,
    benchmarks: dict,
    top_acoes: pd.DataFrame,
    top_fiis: pd.DataFrame,
) -> dict:
    """Monta a Carteira Híbrida Equilibrada e suas contribuições.

    Os quatro componentes são rebaseados na primeira data em que todos têm
    observação. Em cada novo snapshot das carteiras Top 20, os pesos-alvo são
    reaplicados antes de medir o intervalo seguinte. Assim, mudanças semanais
    na seleção de ações e FIIs entram dinamicamente no desempenho. O CDI usa
    o último acumulado conhecido até cada composição, inclusive quando a
    observação da segunda-feira ainda não está disponível, sem projetar juros.
    """
    component_records = {
        "acoes_top20": acoes_series,
        "fiis_top20": fiis_series,
        "cdi": _base100_records_from_date(benchmarks.get("CDI")),
        "ivvb11": _base100_records_from_date(benchmarks.get("IVVB11")),
    }
    raw_series = {key: _records_as_series(value) for key, value in component_records.items()}
    missing = [key for key, series in raw_series.items() if series.empty]
    labels = {
        "acoes_top20": "Top 20 Ações BR",
        "fiis_top20": "Top 20 FIIs",
        "cdi": "CDI",
        "ivvb11": "IVVB11",
    }

    base_payload = {
        "nome": "Carteira Híbrida Equilibrada",
        "pesos": HYBRID_PORTFOLIO_WEIGHTS,
        "metodologia": (
            "Pesos-alvo reaplicados a cada nova composição registrada; sem custos "
            "e impostos; séries Top 20 baseadas em preços, sem reinvestir proventos. "
            "Na ausência de CDI na data da composição, mantém-se o último "
            "acumulado disponível, sem estimar juros após essa referência."
        ),
        "rebalanceamento": "A cada nova composição das carteiras Top 20",
    }
    if missing:
        return {
            **base_payload,
            "disponivel": False,
            "motivo": "Sem histórico suficiente para: " + ", ".join(labels[key] for key in missing),
            "serie": [],
            "componentes": [],
            "comparativos": {},
            "ativos": {},
        }

    first_common = max(series.index.min() for series in raw_series.values())
    # O CDI é divulgado com defasagem: seu último acumulado pode ser mantido
    # até a composição atual. Ações, FIIs e IVVB11 ainda limitam o fim da curva.
    last_common = min(
        series.index.max() for key, series in raw_series.items() if key != "cdi"
    )
    portfolio_dates = raw_series["acoes_top20"].index.union(raw_series["fiis_top20"].index)
    portfolio_dates = portfolio_dates[(portfolio_dates >= first_common) & (portfolio_dates <= last_common)]
    if portfolio_dates.empty:
        return {
            **base_payload,
            "disponivel": False,
            "motivo": "As séries dos quatro componentes não possuem um período em comum.",
            "serie": [],
            "componentes": [],
            "comparativos": {},
            "ativos": {},
        }

    aligned = {
        key: _align_and_rebase_series(series, portfolio_dates)
        for key, series in raw_series.items()
    }
    if any(not records for records in aligned.values()):
        return {
            **base_payload,
            "disponivel": False,
            "motivo": "Não foi possível alinhar todas as séries no período comum.",
            "serie": [],
            "componentes": [],
            "comparativos": {},
            "ativos": {},
        }

    # Guarda a data efetivamente usada, sem transformar o valor mantido em
    # uma nova observação do CDI nem antecipar uma divulgação posterior.
    for record in aligned["cdi"]:
        reference = raw_series["cdi"].index.asof(pd.Timestamp(record["data"]))
        record["data_referencia"] = reference.strftime("%Y-%m-%d")

    # Rebalanceamento dinâmico: em cada intervalo, o retorno de cada bloco é
    # aplicado novamente ao seu peso-alvo. Isso evita que uma alta passada faça
    # o bloco "derivar" de peso nas semanas seguintes.
    hybrid_value = 100.0
    contribution_values = {key: 0.0 for key in HYBRID_PORTFOLIO_WEIGHTS}
    hybrid_series = [{"data": portfolio_dates[0].strftime("%Y-%m-%d"), "valor": 100.0}]
    contribution_series = {
        key: [{"data": portfolio_dates[0].strftime("%Y-%m-%d"), "valor": 0.0}]
        for key in HYBRID_PORTFOLIO_WEIGHTS
    }
    for idx in range(1, len(portfolio_dates)):
        previous_value = hybrid_value
        for key, weight in HYBRID_PORTFOLIO_WEIGHTS.items():
            start_value = float(aligned[key][idx - 1]["valor"])
            end_value = float(aligned[key][idx]["valor"])
            period_return = end_value / start_value - 1.0
            contribution_values[key] += previous_value * weight * period_return

        hybrid_value = 100.0 + sum(contribution_values.values())
        date_text = portfolio_dates[idx].strftime("%Y-%m-%d")
        hybrid_series.append({"data": date_text, "valor": round(hybrid_value, 4)})
        for key in HYBRID_PORTFOLIO_WEIGHTS:
            contribution_series[key].append({
                "data": date_text,
                "valor": round(contribution_values[key], 4),
            })

    componentes = []
    for key, weight in HYBRID_PORTFOLIO_WEIGHTS.items():
        records = aligned[key]
        component_return = (float(records[-1]["valor"]) / float(records[0]["valor"]) - 1.0) * 100.0
        componentes.append({
            "chave": key,
            "nome": labels[key],
            "peso_pct": round(weight * 100.0, 2),
            "retorno_pct": round(component_return, 4),
            "contribuicao_pct": round(contribution_values[key], 4),
            "serie": records,
            "contribuicao_serie": contribution_series[key],
        })

    comparisons = {
        "CDI": aligned["cdi"],
        "Top 20 FIIs": aligned["fiis_top20"],
        "Top 20 Ações BR": aligned["acoes_top20"],
    }
    for name in ["IFIX", "IPCA"]:
        benchmark_records = _base100_records_from_date(benchmarks.get(name))
        benchmark_series = _records_as_series(benchmark_records)
        aligned_benchmark = _align_and_rebase_series(benchmark_series, portfolio_dates)
        if aligned_benchmark:
            comparisons[name] = aligned_benchmark

    action_tickers = []
    if top_acoes is not None and not top_acoes.empty and "Ação" in top_acoes.columns:
        action_tickers = [str(value).strip().upper() for value in top_acoes["Ação"].dropna().tolist()]
    fii_tickers = []
    if top_fiis is not None and not top_fiis.empty and "FUNDOS" in top_fiis.columns:
        fii_tickers = [str(value).strip().upper() for value in top_fiis["FUNDOS"].dropna().tolist()]

    return {
        **base_payload,
        "disponivel": True,
        "inicio": portfolio_dates[0].strftime("%Y-%m-%d"),
        "fim": portfolio_dates[-1].strftime("%Y-%m-%d"),
        "serie": hybrid_series,
        "componentes": componentes,
        "comparativos": comparisons,
        "ativos": {
            "acoes_top20": {
                "peso_total_pct": HYBRID_PORTFOLIO_WEIGHTS["acoes_top20"] * 100.0,
                "peso_por_ativo_pct": round(
                    HYBRID_PORTFOLIO_WEIGHTS["acoes_top20"] * 100.0 / len(action_tickers), 4
                ) if action_tickers else None,
                "tickers": action_tickers,
            },
            "fiis_top20": {
                "peso_total_pct": HYBRID_PORTFOLIO_WEIGHTS["fiis_top20"] * 100.0,
                "peso_por_ativo_pct": round(
                    HYBRID_PORTFOLIO_WEIGHTS["fiis_top20"] * 100.0 / len(fii_tickers), 4
                ) if fii_tickers else None,
                "tickers": fii_tickers,
            },
            "cdi": {
                "peso_total_pct": HYBRID_PORTFOLIO_WEIGHTS["cdi"] * 100.0,
                "tickers": ["CDI"],
            },
            "ivvb11": {
                "peso_total_pct": HYBRID_PORTFOLIO_WEIGHTS["ivvb11"] * 100.0,
                "tickers": ["IVVB11"],
            },
        },
    }


def _calc_carteira_vs_benchmarks(
    top_fiis: pd.DataFrame,
    top_acoes: pd.DataFrame,
    benchmarks: dict,
    data_hoje: str,
    data_dir: str = "data",
) -> dict:
    """Monta séries comparativas em base 100 tecnicamente consistentes.

    As carteiras Top 20 só começam quando existe histórico real salvo em
    data/backtest/carteiras_historicas.parquet. Os benchmarks de comparação
    são rebaseados para 100 na mesma data inicial da carteira.

    - FIIs: Top 20 FIIs vs IFIX, IMOB e CDI
    - Ações: Top 20 Ações vs IBOV, IPCA e CDI
    """
    resultado = {}

    # Séries longas para gráficos de mercado, independentes das carteiras.
    for name in ["IBOV", "IFIX", "IMOB", "CDI", "IPCA", "IVVB11"]:
        if name in benchmarks:
            resultado[f"{name.lower()}_base100"] = _base100_records_from_date(benchmarks.get(name))

    carteira_path = os.path.join(data_dir, "backtest", "carteiras_historicas.parquet")
    fii_hist_path = os.path.join(data_dir, "ml", "historico_fiis.parquet")
    acoes_hist_path = os.path.join(data_dir, "ml", "historico_acoes.parquet")

    # Só rebalanceia quando o snapshot contém simultaneamente os dois Top 20.
    # Isso impede que uma coleta parcial troque apenas metade da carteira.
    portfolio_history = _load_parquet_safe(carteira_path)
    complete_dates = None
    if {"Data_Carteira", "Tipo"}.issubset(portfolio_history.columns):
        coverage = portfolio_history[["Data_Carteira", "Tipo"]].copy()
        coverage["Data_Carteira"] = pd.to_datetime(
            coverage["Data_Carteira"], errors="coerce"
        ).dt.normalize()
        coverage["Tipo"] = coverage["Tipo"].astype(str).str.upper().str.strip()
        complete_dates = [
            date
            for date, group in coverage.dropna(subset=["Data_Carteira"]).groupby("Data_Carteira")
            if {"FII", "ACAO"}.issubset(set(group["Tipo"]))
        ]

    fiis_series = _build_portfolio_base100_from_history(
        tipo="FII",
        carteira_path=carteira_path,
        historico_path=fii_hist_path,
        ticker_col="FUNDOS",
        price_col="PREÇO ATUAL (R$)",
        rebalance_dates=complete_dates,
    )
    acoes_series = _build_portfolio_base100_from_history(
        tipo="ACAO",
        carteira_path=carteira_path,
        historico_path=acoes_hist_path,
        ticker_col="Ação",
        price_col="Preço",
        rebalance_dates=complete_dates,
    )

    # Fallback honesto para o primeiro dia: se o parquet ainda não tiver sido
    # lido por qualquer motivo, cria apenas o ponto inicial em 100. Não inventa
    # performance; só evita um gráfico vazio.
    if not fiis_series and top_fiis is not None and not top_fiis.empty:
        fiis_series = [{"data": data_hoje, "valor": 100.0}]
    if not acoes_series and top_acoes is not None and not top_acoes.empty:
        acoes_series = [{"data": data_hoje, "valor": 100.0}]

    resultado["carteira_fiis_base100"] = fiis_series
    resultado["carteira_acoes_base100"] = acoes_series

    fiis_start = _series_start_date(fiis_series)
    acoes_start = _series_start_date(acoes_series)

    resultado["comparativo_fiis"] = {
        "inicio": fiis_start.strftime("%Y-%m-%d") if fiis_start is not None else None,
        "carteira": fiis_series,
        "benchmarks": _benchmark_dict_from_start(benchmarks, ["IFIX", "IMOB", "CDI"], fiis_start),
    }
    resultado["comparativo_acoes"] = {
        "inicio": acoes_start.strftime("%Y-%m-%d") if acoes_start is not None else None,
        "carteira": acoes_series,
        "benchmarks": _benchmark_dict_from_start(benchmarks, ["IBOV", "IPCA", "CDI"], acoes_start),
    }

    resultado["carteira_hibrida"] = _build_hybrid_portfolio(
        acoes_series=acoes_series,
        fiis_series=fiis_series,
        benchmarks=benchmarks,
        top_acoes=top_acoes,
        top_fiis=top_fiis,
    )

    return resultado



def _calc_recorrentes(
    top_n: int | None = None,
    top_fiis: pd.DataFrame = None,
    top_acoes: pd.DataFrame = None,
    fii_universe: pd.DataFrame = None,
    acoes_universe: pd.DataFrame = None,
    data_dir: str = "data",
) -> dict:
    """Calcula ativos mais recorrentes no Top 20 a partir da carteira histórica.

    Usa data/backtest/carteiras_historicas.parquet, que registra por data de coleta:
    Data_Carteira, Tipo, Ticker, Preco_Entrada, Score e Posicao.

    Também enriquece a saída com indicadores do universo do snapshot:
    preço, Dividend Yield e P/VPA para ações; preço, Dividend Yield e P/VP para FIIs.
    """
    carteira_path = os.path.join(data_dir, "backtest", "carteiras_historicas.parquet")
    df = _load_parquet_safe(carteira_path)

    if df.empty:
        return {"acoes": [], "fiis": []}

    required = {"Data_Carteira", "Tipo", "Ticker", "Score"}
    if not required.issubset(df.columns):
        logger.warning(f"Carteira historica sem colunas esperadas para recorrentes: {required}")
        return {"acoes": [], "fiis": []}

    base = df.copy()
    base["Tipo"] = base["Tipo"].astype(str).str.upper().str.strip()
    base["Ticker"] = base["Ticker"].astype(str).str.upper().str.strip()
    base["Score"] = pd.to_numeric(base["Score"], errors="coerce")
    base["Posicao"] = pd.to_numeric(base.get("Posicao"), errors="coerce")
    base["Data_Carteira"] = pd.to_datetime(base["Data_Carteira"], errors="coerce")
    base = base.dropna(subset=["Ticker"])
    base = base[base["Ticker"].ne("")]

    acoes_lookup = _current_indicator_lookup(
        _combine_current_frames(acoes_universe, top_acoes),
        "Ação",
        {
            "empresa": "Empresa",
            "preco_atual": "Preço",
            "dy_atual": "Dividend Yield",
            "multiplo_atual": "Preço/VPA",
            "multiplo_label": "Preço/VPA",
        },
    )
    fiis_lookup = _current_indicator_lookup(
        _combine_current_frames(fii_universe, top_fiis),
        "FUNDOS",
        {
            "setor": "SETOR",
            "preco_atual": "PREÇO ATUAL (R$)",
            "dy_atual": "DIVIDEND YIELD",
            "multiplo_atual": "P/VP",
            "multiplo_label": "P/VP",
        },
    )

    def build(tipo: str) -> list:
        parte = base[base["Tipo"].eq(tipo)].copy()
        if parte.empty:
            return []

        grouped = (
            parte.groupby("Ticker", as_index=False)
            .agg(
                aparicoes=("Ticker", "size"),
                score_medio=("Score", "mean"),
                melhor_posicao=("Posicao", "min"),
                ultima_aparicao=("Data_Carteira", "max"),
            )
            .sort_values(
                by=["aparicoes", "score_medio", "melhor_posicao", "Ticker"],
                ascending=[False, False, True, True],
            )
        )
        if top_n is not None:
            grouped = grouped.head(top_n)

        current_lookup = acoes_lookup if tipo == "ACAO" else fiis_lookup
        out = []
        for _, row in grouped.iterrows():
            ultima = row.get("ultima_aparicao")
            ticker = str(row.get("Ticker", "")).upper().strip()
            payload = {
                "ticker": _safe(ticker),
                "aparicoes": int(row.get("aparicoes", 0)),
                "score_medio": _safe(row.get("score_medio")),
                "melhor_posicao": int(row.get("melhor_posicao")) if pd.notna(row.get("melhor_posicao")) else None,
                "ultima_aparicao": ultima.strftime("%Y-%m-%d") if pd.notna(ultima) else None,
            }
            payload.update(current_lookup.get(ticker, {}))
            out.append(payload)
        return out

    return {
        "acoes": build("ACAO"),
        "fiis": build("FII"),
    }


def _latest_records_from_predictions(path: str, top_n: int = 50, data_hoje: str | None = None, horizon: int = 7) -> list:
    """Lê parquet de previsões ML e devolve o snapshot mais recente para o dashboard."""
    df = _load_parquet_safe(path)
    if df.empty or "Data_Execucao" not in df.columns or "Ticker" not in df.columns:
        return []

    base = df.copy()
    base["Data_Execucao"] = pd.to_datetime(base["Data_Execucao"], errors="coerce")
    base = base.dropna(subset=["Data_Execucao", "Ticker"])
    base = base[prediction_horizons(base).eq(f"{horizon}d")]
    if data_hoje is not None:
        base = base[base["Data_Execucao"].eq(pd.Timestamp(data_hoje))]
    if base.empty:
        return []

    latest_date = base["Data_Execucao"].max()
    latest = base[base["Data_Execucao"].eq(latest_date)].copy()

    # Ordena pelo ensemble quando existir; caso contrário usa o score oficial.
    if "score_ensemble" in latest.columns and pd.to_numeric(latest["score_ensemble"], errors="coerce").notna().any():
        latest["_rank_score"] = pd.to_numeric(latest["score_ensemble"], errors="coerce")
    else:
        latest["_rank_score"] = pd.to_numeric(latest.get("score_top"), errors="coerce")

    latest = latest.sort_values(["_rank_score", "Ticker"], ascending=[False, True]).head(top_n)

    cols = [
        "Data_Execucao", "Tipo", "Ticker", "Nome", "preco_atual", "dy_atual", "multiplo_atual",
        "score_top", "score_ridge", "score_random_forest", "score_extra_trees", "score_xgboost",
        "score_lightgbm", "score_catboost", "score_ensemble", "retorno_esperado_7d",
        "retorno_esperado_30d",
        "modelo_lider", "modelo_projecao", "Horizonte", "status_modelos", "motivo_status",
    ]
    existing = [c for c in cols if c in latest.columns]
    records = []
    for pos, (_, row) in enumerate(latest[existing].iterrows(), start=1):
        payload = {col: _safe(row[col]) for col in existing}
        if isinstance(payload.get("Data_Execucao"), pd.Timestamp):
            payload["Data_Execucao"] = payload["Data_Execucao"].strftime("%Y-%m-%d")
        payload["rank_modelo"] = pos
        records.append(payload)
    return records


def _performance_records(path: str) -> list:
    df = _load_parquet_safe(path)
    if df.empty:
        return []

    preferred_order = ["Score Top", "Ridge", "Random Forest", "Extra Trees", "XGBoost", "LightGBM", "CatBoost", "Ensemble"]
    if "Modelo" in df.columns:
        df["_modelo_ordem"] = df["Modelo"].apply(lambda x: preferred_order.index(x) if x in preferred_order else 999)
    else:
        df["_modelo_ordem"] = 999

    sort_cols = [c for c in ["Tipo", "Horizonte", "_modelo_ordem", "Modelo"] if c in df.columns]
    if sort_cols:
        df = df.sort_values(sort_cols)

    cols = [
        "Tipo", "Modelo", "Horizonte", "Janelas_Validas", "Retorno_Medio_Top20",
        "Hit_Rate_Top20", "Spearman_IC", "Alpha_vs_Score_Top", "Confiabilidade_Pct", "Nivel_Confiabilidade", "Status",
    ]
    existing = [c for c in cols if c in df.columns]
    return [{col: _safe(row[col]) for col in existing} for _, row in df[existing].iterrows()]


def _apply_ml_prediction_guardrails(records: list, performance_records: list) -> list:
    """Separa score de ranking de projeção de retorno ainda imatura.

    O ranking continua disponível em modo sombra, mas a projeção só é exibida
    depois de três janelas realizadas do mesmo modelo/horizonte. Projeções com
    magnitude acima de 50% também ficam ocultas e marcadas como outlier; o
    valor bruto é preservado no JSON para auditoria.
    """
    windows_by_model = {
        (
            str(row.get("Tipo") or "").upper(),
            str(row.get("Modelo") or "").strip().casefold(),
            str(row.get("Horizonte") or "").lower(),
        ): int(row.get("Janelas_Validas") or 0)
        for row in (performance_records or [])
    }

    guarded = []
    for original in records or []:
        row = dict(original)
        explicit_horizon = str(row.get("Horizonte") or "").lower()
        if explicit_horizon in {"7d", "30d"}:
            horizon = explicit_horizon
            raw_return = row.get(f"retorno_esperado_{horizon}")
        elif row.get("retorno_esperado_7d") is not None:
            raw_return = row.get("retorno_esperado_7d")
            horizon = "7d"
        else:
            raw_return = row.get("retorno_esperado_30d")
            horizon = "30d"

        try:
            numeric_return = float(raw_return) if raw_return is not None else None
            if numeric_return is not None and not np.isfinite(numeric_return):
                numeric_return = None
        except (TypeError, ValueError):
            numeric_return = None

        model = str(row.get("modelo_projecao") or row.get("modelo_lider") or "").strip()
        model_key = model.casefold()
        tipo = str(row.get("Tipo") or "").upper()
        windows = windows_by_model.get((tipo, model_key, horizon), 0)
        is_outlier = numeric_return is not None and abs(numeric_return) > ML_MAX_ABS_EXPECTED_RETURN
        enough_history = windows >= ML_MIN_VALID_WINDOWS
        reliable = numeric_return is not None and enough_history and not is_outlier

        if numeric_return is None:
            reason = "Projeção ainda não calculada para este ativo."
        elif is_outlier:
            reason = (
                f"Projeção bruta de {numeric_return:+.2%} ocultada por exceder o limite "
                f"de ±{ML_MAX_ABS_EXPECTED_RETURN:.0%}."
            )
        elif not enough_history:
            reason = (
                f"{model or 'Modelo'} possui {windows} de {ML_MIN_VALID_WINDOWS} "
                f"janelas válidas de {horizon}; projeção ainda em validação."
            )
        else:
            reason = f"Projeção respaldada por {windows} janelas válidas de {horizon}."

        row.update({
            "retorno_esperado_exibicao": round(numeric_return, 4) if reliable else None,
            "retorno_esperado_horizonte": horizon,
            "projecao_confiavel": reliable,
            "projecao_outlier": is_outlier,
            "janelas_validas_modelo": windows,
            "min_janelas_validas_projecao": ML_MIN_VALID_WINDOWS,
            "motivo_projecao": reason,
        })
        guarded.append(row)
    return guarded


def _mark_immature_ml_performance(performance_records: list) -> list:
    marked = []
    for original in performance_records or []:
        row = dict(original)
        windows = int(row.get("Janelas_Validas") or 0)
        model = str(row.get("Modelo") or "")
        if model != "Score Top" and windows < ML_MIN_VALID_WINDOWS:
            row["Status_Exibicao"] = "Em validação"
        else:
            row["Status_Exibicao"] = row.get("Status")
        marked.append(row)
    return marked


_ML_HISTORY_SCORE_COLUMNS = {
    "score_top": "Score Top",
    "score_ridge": "Ridge",
    "score_random_forest": "Random Forest",
    "score_extra_trees": "Extra Trees",
    "score_xgboost": "XGBoost",
    "score_lightgbm": "LightGBM",
    "score_catboost": "CatBoost",
    "score_ensemble": "Ensemble",
}


def _ml_champion_portfolios(ml_dir: str, file_suffix: str, ticker_col: str, as_of: str) -> dict:
    """Compare fixed Top 20 selections on the same fully observed 7-day windows."""
    if not as_of:
        return {}
    predictions = _load_parquet_safe(os.path.join(ml_dir, f"model_predictions_{file_suffix}.parquet"))
    dataset = _load_parquet_safe(os.path.join(ml_dir, f"dataset_{file_suffix}.parquet"))
    return_col, result_col = "Retorno_Futuro_7d", "Data_Futura_7d"
    if not {"Data_Execucao", "Ticker", "score_top"}.issubset(predictions):
        return {}
    if not {"Data_Execucao", ticker_col, return_col, result_col}.issubset(dataset):
        return {}

    predicted = predictions_for_horizon(predictions, 7).copy()
    actual = dataset[["Data_Execucao", ticker_col, return_col, result_col]].rename(columns={ticker_col: "Ticker"})
    for frame in (predicted, actual):
        frame["Data_Execucao"] = pd.to_datetime(frame["Data_Execucao"], errors="coerce").dt.strftime("%Y-%m-%d")
        frame["Ticker"] = frame["Ticker"].astype("string").str.strip().str.upper()
    actual[result_col] = pd.to_datetime(actual[result_col], errors="coerce").dt.strftime("%Y-%m-%d")
    actual[return_col] = pd.to_numeric(actual[return_col], errors="coerce")
    actual = actual.dropna(subset=["Data_Execucao", "Ticker"]).drop_duplicates(["Data_Execucao", "Ticker"], keep="last")
    predicted = predicted.dropna(subset=["Data_Execucao", "Ticker"])
    predicted = predicted[predicted["Data_Execucao"].le(as_of) & predicted["Ticker"].ne("")]
    samples = predicted.drop_duplicates(["Data_Execucao", "Ticker"], keep="last").merge(
        actual, on=["Data_Execucao", "Ticker"], how="left"
    )
    current = {}
    realized = {name: {} for name in _ML_HISTORY_SCORE_COLUMNS.values()}
    for reference_date, group in samples.groupby("Data_Execucao", sort=True):
        expected = (date.fromisoformat(reference_date) + timedelta(days=7)).isoformat()
        for column, model in _ML_HISTORY_SCORE_COLUMNS.items():
            if column not in group:
                continue
            scores = pd.to_numeric(group[column], errors="coerce")
            top = (group.assign(_score=scores).loc[np.isfinite(scores)]
                   .sort_values(["_score", "Ticker"], ascending=[False, True]).head(20))
            if len(top) < 20:
                continue
            assets = [{"ticker": row.Ticker, "score": round(float(score), 2)}
                      for row, score in zip(top.itertuples(), top["_score"])]
            if reference_date == as_of:
                current[model] = {"data_previsao": reference_date, "ativos": assets}
            result_dates = top[result_col]
            returns = top[return_col]
            if result_dates.isna().any() or result_dates.nunique() != 1 or not np.isfinite(returns).all():
                continue
            result_date = result_dates.iloc[0]
            if not expected <= result_date <= as_of:
                continue
            realized[model][reference_date, result_date] = {
                "data_previsao": reference_date, "data_resultado": result_date, "retorno": float(returns.mean()),
                "ativos": [dict(asset, retorno=float(value)) for asset, value in zip(assets, returns)],
            }

    baseline = realized["Score Top"]
    candidates = {model: windows for model, windows in realized.items() if model != "Score Top"
                  and len(windows.keys() & baseline.keys()) >= ML_MIN_VALID_WINDOWS}
    if not candidates:
        return {}
    common = sorted(set(baseline).intersection(*candidates.values()))
    if len(common) < ML_MIN_VALID_WINDOWS:
        return {}
    alphas = {model: float(np.median([windows[window]["retorno"] - baseline[window]["retorno"]
                                    for window in common])) for model, windows in candidates.items()}
    champion = min(alphas, key=lambda model: (-alphas[model], model))
    latest = common[-1]
    result = realized[champion][latest]
    return {
        "modelo": champion, "janelas_validas": len(common), "alpha_mediano": alphas[champion],
        "atual": current.get(champion),
        "realizada": dict(result, retorno_score_top=baseline[latest]["retorno"]),
    }


def _model_performance_history_records(
    predictions_path: str,
    dataset_path: str,
    tipo: str,
    ticker_col: str,
    horizon: int = 7,
    top_n: int = 20,
) -> list:
    """Calcula a performance realizada de cada modelo por data de previsão.

    Diferentemente de ``model_performance.parquet``, que guarda um resumo
    agregado, esta série preserva cada janela temporal. Assim o dashboard pode
    mostrar a evolução real dos modelos sem inferir retornos ainda não
    observados nem compor janelas sobrepostas como se fossem uma carteira.
    """
    predictions = _load_parquet_safe(predictions_path)
    dataset = _load_parquet_safe(dataset_path)
    target_col = f"Retorno_Futuro_{horizon}d"
    result_date_col = f"Data_Futura_{horizon}d"

    required_predictions = {"Data_Execucao", "Ticker", "score_top"}
    required_dataset = {"Data_Execucao", ticker_col, target_col}
    if (
        predictions.empty
        or dataset.empty
        or not required_predictions.issubset(predictions.columns)
        or not required_dataset.issubset(dataset.columns)
    ):
        return []

    pred = predictions_for_horizon(predictions, horizon)
    pred["Data_Referencia"] = pd.to_datetime(pred["Data_Execucao"], errors="coerce").dt.strftime("%Y-%m-%d")
    pred["Ticker"] = pred["Ticker"].astype("string").str.strip().str.upper()

    target_cols = ["Data_Execucao", ticker_col, target_col]
    if result_date_col in dataset.columns:
        target_cols.append(result_date_col)
    target = dataset[target_cols].copy()
    target["Data_Referencia"] = pd.to_datetime(target["Data_Execucao"], errors="coerce").dt.strftime("%Y-%m-%d")
    target["Ticker"] = target[ticker_col].astype("string").str.strip().str.upper()
    target[target_col] = pd.to_numeric(target[target_col], errors="coerce")
    target = target.dropna(subset=["Data_Referencia", "Ticker", target_col])
    target = target.drop_duplicates(["Data_Referencia", "Ticker"], keep="last")

    merge_cols = ["Data_Referencia", "Ticker", target_col]
    if result_date_col in target.columns:
        merge_cols.append(result_date_col)
    merged = pred.merge(target[merge_cols], on=["Data_Referencia", "Ticker"], how="inner")
    if merged.empty:
        return []

    records = []
    for reference_date, group in merged.groupby("Data_Referencia", sort=True):
        date_rows = []
        baseline_return = None

        for score_col, model_name in _ML_HISTORY_SCORE_COLUMNS.items():
            if score_col not in group.columns:
                continue
            model_data = group.copy()
            model_data["_score"] = pd.to_numeric(model_data[score_col], errors="coerce")
            model_data["_target"] = pd.to_numeric(model_data[target_col], errors="coerce")
            model_data = model_data.dropna(subset=["_score", "_target"])
            if len(model_data) < 5:
                continue

            top = model_data.sort_values("_score", ascending=False).head(top_n)
            realized_return = float(top["_target"].mean())
            if model_name == "Score Top":
                baseline_return = realized_return

            result_date = None
            if result_date_col in top.columns:
                dates = pd.to_datetime(top[result_date_col], errors="coerce").dropna()
                if not dates.empty:
                    result_date = dates.max().strftime("%Y-%m-%d")

            ic = model_data[["_score", "_target"]].corr(method="spearman").iloc[0, 1]
            date_rows.append({
                "Data_Referencia": reference_date,
                "Data_Resultado": result_date,
                "Tipo": tipo,
                "Modelo": model_name,
                "Horizonte": f"{horizon}d",
                "Ativos_Avaliados": int(len(model_data)),
                "Ativos_Top20": int(len(top)),
                "Retorno_Top20": realized_return,
                "Hit_Rate_Top20": float((top["_target"] > 0).mean()),
                "Spearman_IC": float(ic) if pd.notna(ic) else None,
                "Alpha_vs_Score_Top": 0.0 if model_name == "Score Top" else None,
            })

        if baseline_return is not None:
            for row in date_rows:
                if row["Modelo"] != "Score Top":
                    row["Alpha_vs_Score_Top"] = row["Retorno_Top20"] - baseline_return
        records.extend(date_rows)

    records.sort(key=lambda row: (row["Data_Referencia"], row["Modelo"]))
    return [{key: _safe(value) for key, value in row.items()} for row in records]




def _baseline_ml_records_from_current(
    df: pd.DataFrame,
    tipo: str,
    data_hoje: str,
    ticker_col: str,
    name_col: str | None,
    price_col: str | None,
    dy_col: str | None,
    multiple_col: str | None,
    top_n: int = 50,
) -> list:
    """Fallback honesto para a aba ML quando o parquet de previsões ainda não existe.

    O dashboard não deve ficar vazio: enquanto os modelos supervisionados não
    treinam, mostra o Score Top atual como baseline em modo sombra. Assim a aba
    ML sempre exibe o universo que será comparado, e passa para modelos ativos
    automaticamente quando model_predictions_*.parquet tiver scores treinados.
    """
    if df is None or df.empty or ticker_col not in df.columns:
        return []

    base = df.copy()
    base[ticker_col] = base[ticker_col].astype(str).str.strip().str.upper()
    base = base[base[ticker_col].ne("")]
    if base.empty:
        return []

    score_col = "Score" if "Score" in base.columns else "score" if "score" in base.columns else None
    if score_col:
        base["_rank_score"] = pd.to_numeric(base[score_col], errors="coerce")
        base = base.sort_values(["_rank_score", ticker_col], ascending=[False, True])
    else:
        base = base.sort_values(ticker_col)

    base = base.head(top_n)
    records = []
    for pos, (_, row) in enumerate(base.iterrows(), start=1):
        score_top = _safe(row.get(score_col)) if score_col else None
        payload = {
            "Data_Execucao": data_hoje,
            "Tipo": tipo,
            "Ticker": _safe(row.get(ticker_col)),
            "Nome": _safe(row.get(name_col)) if name_col and name_col in base.columns else None,
            "preco_atual": _safe(row.get(price_col)) if price_col and price_col in base.columns else None,
            "dy_atual": _safe(row.get(dy_col)) if dy_col and dy_col in base.columns else None,
            "multiplo_atual": _safe(row.get(multiple_col)) if multiple_col and multiple_col in base.columns else None,
            "score_top": score_top,
            "score_ridge": None,
            "score_random_forest": None,
            "score_extra_trees": None,
            "score_xgboost": None,
            "score_lightgbm": None,
            "score_catboost": None,
            "score_ensemble": None,
            "retorno_esperado_30d": None,
            "retorno_esperado_7d": None,
            "Horizonte": "7d",
            "modelo_lider": "Score Top",
            "status_modelos": "Baseline",
            "motivo_status": "Parquet de previsões ainda não disponível; exibindo Score Top como baseline da aba ML.",
            "rank_modelo": pos,
        }
        records.append(payload)
    return records

def _calc_modelos_ml(top_fiis: pd.DataFrame = None, top_acoes: pd.DataFrame = None, data_hoje: str = None,
                     data_dir: str = "data", dashboard_dir: str = "docs/data") -> dict:
    """Carrega previsões e métricas dos modelos ML em modo sombra.

    O ranking oficial do screener continua sendo o Score Top. Esta seção é
    apenas para acompanhar, no tempo, quais modelos começam a superar o baseline.
    """
    ml_dir = os.path.join(data_dir, "ml")
    acoes = _latest_records_from_predictions(os.path.join(ml_dir, "model_predictions_acoes.parquet"), top_n=50, data_hoje=data_hoje)
    fiis = _latest_records_from_predictions(os.path.join(ml_dir, "model_predictions_fiis.parquet"), top_n=50, data_hoje=data_hoje)

    if not acoes:
        acoes = _baseline_ml_records_from_current(
            top_acoes,
            tipo="ACAO",
            data_hoje=data_hoje,
            ticker_col="Ação",
            name_col="Empresa",
            price_col="Preço",
            dy_col="Dividend Yield",
            multiple_col="Preço/VPA",
            top_n=50,
        )
    if not fiis:
        fiis = _baseline_ml_records_from_current(
            top_fiis,
            tipo="FII",
            data_hoje=data_hoje,
            ticker_col="FUNDOS",
            name_col="SETOR",
            price_col="PREÇO ATUAL (R$)",
            dy_col="DIVIDEND YIELD",
            multiple_col="P/VP",
            top_n=50,
        )

    performance = _performance_records(os.path.join(ml_dir, "model_performance.parquet"))
    confidence = build_ml_confidence_summary(
        performance_records=performance,
        docs_data_dir=dashboard_dir,
        horizon_days=7,
    )
    performance = add_confidence_to_performance_records(performance, confidence)
    performance = _mark_immature_ml_performance(performance)
    acoes = _apply_ml_prediction_guardrails(acoes, performance)
    fiis = _apply_ml_prediction_guardrails(fiis, performance)
    performance_history = _model_performance_history_records(
        os.path.join(ml_dir, "model_predictions_acoes.parquet"),
        os.path.join(ml_dir, "dataset_acoes.parquet"),
        tipo="ACAO",
        ticker_col="Ação",
        horizon=7,
    ) + _model_performance_history_records(
        os.path.join(ml_dir, "model_predictions_fiis.parquet"),
        os.path.join(ml_dir, "dataset_fiis.parquet"),
        tipo="FII",
        ticker_col="FUNDOS",
        horizon=7,
    )

    statuses = [r.get("status_modelos") for r in acoes + fiis if r.get("status_modelos")]
    if any(str(s).lower() == "ativo" for s in statuses):
        status = "Ativo"
    elif any(str(s).lower() == "baseline" for s in statuses):
        status = "Baseline"
    elif acoes or fiis or performance:
        status = "Aquecendo"
    else:
        status = "Sem dados"

    return {
        "status": status,
        "horizonte_principal": "7d",
        "horizonte_estrategico": "30d",
        "confiabilidade": confidence,
        "ranking": {
            "acoes": acoes,
            "fiis": fiis,
        },
        "performance": performance,
        "performance_historica": performance_history,
        "carteiras_campeas": {
            "acoes": _ml_champion_portfolios(ml_dir, "acoes", "Ação", data_hoje),
            "fiis": _ml_champion_portfolios(ml_dir, "fiis", "FUNDOS", data_hoje),
        },
        "guardrails": {
            "min_janelas_validas_projecao": ML_MIN_VALID_WINDOWS,
            "limite_retorno_esperado_abs_pct": ML_MAX_ABS_EXPECTED_RETURN * 100.0,
            "politica": (
                "Projeções de retorno são ocultadas até o modelo completar o mínimo de janelas "
                "válidas e quando excedem o limite de magnitude; scores continuam em modo sombra."
            ),
        },
        "modelos": [
            "Score Top",
            "Ridge",
            "Random Forest",
            "Extra Trees",
            "XGBoost",
            "LightGBM",
            "CatBoost",
            "Ensemble",
        ],
    }

def export_dashboard_json(
    output_dir: str,
    data_hoje: str,
    top_fiis: pd.DataFrame,
    top_acoes: pd.DataFrame,
    market_data: dict,
    fii_universe: pd.DataFrame = None,
    acoes_universe: pd.DataFrame = None,
    benchmarks: dict = None,
    fii_scores: pd.Series = None,
    acoes_scores: pd.Series = None,
    backtest: dict = None,
    data_dir: str = "data",
):
    os.makedirs(output_dir, exist_ok=True)
    market_data = market_data or {}

    fii_universe = fii_universe if fii_universe is not None else pd.DataFrame()
    acoes_universe = acoes_universe if acoes_universe is not None else pd.DataFrame()
    benchmarks = benchmarks or {}

    prev_data = _load_previous_json(output_dir, data_hoje)

    fii_cols = [
        "FUNDOS", "NOME", "Nome", "NOME DO FUNDO", "RAZÃO SOCIAL", "SETOR",
        "PREÇO ATUAL (R$)", "DIVIDEND YIELD", "DY (12M) ACUMULADO", "P/VP",
        "LIQUIDEZ DIÁRIA (R$)", "PATRIMÔNIO LÍQUIDO", "VOLATILIDADE",
        "VPA", "ÚLTIMO DIVIDENDO", "NUM. COTISTAS",
    ]

    acoes_cols = [
        "Ação", "Empresa", "Preço", "Preço/VPA", "Preço/Lucro",
        "Dividend Yield", "ROA", "Margem Líquida", "Market Cap Empresa",
        "Market CapEmpresa", "EV/EBITDA", "RPL", "EV/EBIT",
    ]

    fiis_records = _df_to_records(top_fiis, fii_cols)
    acoes_records = _df_to_records(top_acoes, acoes_cols)
    fiis_records, acoes_records = _enrich_asset_names(
        fiis_records,
        acoes_records,
        market_data or {},
        prev_data,
    )

    if fii_scores is not None and top_fiis is not None and not top_fiis.empty:
        for i, rec in enumerate(fiis_records):
            try:
                rec["score"] = _safe(fii_scores.iloc[i])
            except (IndexError, KeyError):
                rec["score"] = None

    if acoes_scores is not None and top_acoes is not None and not top_acoes.empty:
        for i, rec in enumerate(acoes_records):
            try:
                rec["score"] = _safe(acoes_scores.iloc[i])
            except (IndexError, KeyError):
                rec["score"] = None

    fiis_records = _add_tendencias_fiis(fiis_records, prev_data)
    acoes_records = _add_tendencias_acoes(acoes_records, prev_data)

    kpis = _calc_kpis(top_fiis, top_acoes, fii_universe, acoes_universe)

    from src.benchmark import benchmarks_to_json

    benchmarks_json = benchmarks_to_json(benchmarks)
    carteira_vs = _calc_carteira_vs_benchmarks(top_fiis, top_acoes, benchmarks, data_hoje, data_dir=data_dir)

    payload = {
        "data": data_hoje,
        "fiis": fiis_records,
        "acoes": acoes_records,
        "movimentacao_ranking": _ranking_movements(output_dir, data_dir, data_hoje, acoes_records, fiis_records),
        "indicadores": {
            "cambio": market_data.get("cambio", {}),
            "cripto": market_data.get("cripto", []),
            "ipca_12m": _serie_to_records(market_data.get("ipca_12m")),
            "selic": _serie_to_records(market_data.get("selic")),
            "igpm": _serie_to_records(market_data.get("igpm")),
        },
        "benchmarks": benchmarks_json,
        "carteira_vs": carteira_vs,
        "backtest": backtest or {"disponivel": False},
        "kpis": kpis,
        "recorrentes": _calc_recorrentes(
            data_dir=data_dir,
            top_n=None,
            top_fiis=top_fiis,
            top_acoes=top_acoes,
            fii_universe=fii_universe,
            acoes_universe=acoes_universe,
        ),
        "modelos_ml": _calc_modelos_ml(top_fiis=top_fiis, top_acoes=top_acoes, data_hoje=data_hoje,
                                      data_dir=data_dir, dashboard_dir=output_dir),
        "resumo": {
            "total_fiis": len(top_fiis) if top_fiis is not None else 0,
            "total_acoes": len(top_acoes) if top_acoes is not None else 0,
            "dy_medio_fiis": _safe(top_fiis["DIVIDEND YIELD"].mean())
            if top_fiis is not None and not top_fiis.empty and "DIVIDEND YIELD" in top_fiis.columns else None,
            "pvp_medio_fiis": _safe(top_fiis["P/VP"].mean())
            if top_fiis is not None and not top_fiis.empty and "P/VP" in top_fiis.columns else None,
        },
    }

    file_path = os.path.join(output_dir, f"{data_hoje}.json")
    temp_path = f"{file_path}.tmp"
    try:
        with open(temp_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2, allow_nan=False)
        os.replace(temp_path, file_path)
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)
    logger.info(f"JSON do dashboard salvo: {file_path}")

    # Reconstrói o índice a partir dos arquivos existentes em docs/data.
    # Isso evita o problema de um snapshot existir no repo, mas não aparecer
    # no dashboard porque ficou fora do index.json após conflito/rebase.
    index_path = os.path.join(output_dir, "index.json")
    datas = []
    for filename in os.listdir(output_dir):
        if not filename.endswith(".json") or filename == "index.json":
            continue
        stem = filename[:-5]
        try:
            datas.append(pd.to_datetime(stem).strftime("%Y-%m-%d"))
        except Exception:
            continue

    datas = sorted(set(datas), reverse=True)

    with open(index_path, "w", encoding="utf-8") as f:
        json.dump(datas, f, ensure_ascii=False, indent=2)

    history_rows = rebuild_dashboard_kpi_history(output_dir)
    logger.info(f"Indice reconstruido a partir dos arquivos: {len(datas)} datas disponíveis.")
    logger.info(f"Historico compacto de KPIs reconstruido: {len(history_rows)} datas disponíveis.")

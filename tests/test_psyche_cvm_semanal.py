from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import shutil
import subprocess
from zipfile import BadZipFile, ZipFile

import numpy as np
import pandas as pd
import pytest

from research.radar import psyche_cvm_semanal as cvm


DAY = date(2026, 12, 28)


@pytest.mark.parametrize("day,stock,month,quarter", [
    ("2026-12-28", "2026-09-30", "2026-11-30", "2026-09-30"),
    ("2027-01-15", "2026-09-30", "2026-11-30", "2026-09-30"),
    ("2027-01-16", "2026-09-30", "2026-12-31", "2026-09-30"),
    ("2027-02-15", "2026-09-30", "2026-12-31", "2026-12-31"),
    ("2027-03-31", "2026-09-30", "2027-02-28", "2026-12-31"),
    ("2027-04-01", "2026-12-31", "2027-02-28", "2026-12-31"),
    ("2027-05-16", "2027-03-31", "2027-04-30", "2027-03-31"),
])
def test_last_civil_due_on_eve(day, stock, month, quarter):
    a, m, q = cvm.periods(date.fromisoformat(day))
    assert len(q) == 4
    assert (str(a.date()), str(m.date()), str(q[-1].date())) == (stock, month, quarter)


def test_coverage_counts_non_positive_denominators_and_missing_fields():
    data = pd.DataFrame(dict(Ativo=[10, 5, 10], Fornecedores=2, Caixa=1, Aplicacoes=2,
                             EBIT=[-1, 2, np.nan], PL=[10, 0, -2], DividaLiquida=-5))
    factors = cvm.stock_factors(data)
    assert factors.iloc[0].tolist() == [-.2, -.5]
    assert cvm.coverage(factors) == dict(qualidade=1, solidez=1, ambos=1, valor=0, dy=0, quatro_fatores=0)


def test_four_quarters_must_match_fund_and_isin_and_keep_missing_unknown():
    monthly = pd.DataFrame({"CNPJ": list("ABC"), "ISIN": list("XYZ"), "confirmado": True,
                            cvm.f.EQUITY: [100, 100, 100], "Valor_Ativo": [125, 99, 130]})
    quarters = [monthly.assign(fim=q, caixa=10.) for q in cvm.periods(DAY)[2]]
    quarters[0].loc[1, "ISIN"] = "Q"
    quarters[2].loc[2, "caixa"] = np.nan
    result = cvm.fund_factors(monthly, quarters)
    assert result.iloc[0].qualidade == .4 and result.iloc[0].solidez == .2
    assert result.qualidade.isna().tolist() == [False, True, True]
    assert pd.isna(result.iloc[1].solidez)
    with pytest.raises(ValueError):
        cvm.fund_factors(monthly, quarters[1:] + [quarters[-1]])


def test_receipt_is_not_content_and_future_revisions_are_not_backfilled():
    period = pd.Timestamp("2026-11-30")
    data = pd.DataFrame(dict(CNPJ=["1", "1", "2"], ISIN=["A", "A", "B"], fim=period,
                             Data_Entrega=pd.to_datetime(["2026-12-10", "2026-12-28", "2026-12-28"]),
                             Versao=[1, 2, 2], ambiguo=False))
    receipts = pd.DataFrame(dict(cnpj=["1", "2"], hora=pd.to_datetime(["2026-12-10", "2026-12-10"]),
                                 Tipo_Fundo_Classe="FII", Tipo_Documento="INFORM MENSAL",
                                 ID_Subclasse="", Ativo="S"))
    latest, info = cvm.select(data, DAY, period, receipts)
    assert latest.CNPJ.tolist() == ["1"] and latest.Versao.tolist() == [1]
    assert info["com_protocolo"] == 1 and info["em_d_ou_depois"] == 2
    assert info["mediana_dias_entrega"] == 10
    double = pd.concat([receipts, receipts.assign(Ativo="N")], ignore_index=True)
    assert not cvm.confirm(latest, double, False).any()
    with pytest.raises(ValueError):
        cvm.select(data, DAY, period, double)


class Response:
    headers = {"Last-Modified": "Sun, 27 Dec 2026 10:14:02 GMT"}

    def __init__(self, status, body):
        self.status_code, self.body = status, body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def iter_content(self, size):
        yield self.body


@pytest.mark.parametrize("status,body", [(200, b"<html>Index</html>"), (301, b""), (404, b"")])
def test_listing_is_not_a_zip_and_redirects_are_not_followed(monkeypatch, status, body):
    monkeypatch.setattr(cvm.requests, "get", lambda url, **kw: Response(status, body))
    logs = []
    with pytest.raises((ValueError, BadZipFile)):
        cvm.fetch("mensal", 2026, DAY, logs)
    assert not logs[0]["zip_validado"]


def test_only_current_fca_may_be_absent_and_ipe_is_not_scheduled(monkeypatch):
    day = date(2027, 1, 4)
    response = Response(404, b"")
    monkeypatch.setattr(cvm.requests, "get", lambda url, **kw: response)
    logs = []
    assert cvm.fetch("fca", 2027, day, logs) is None
    assert logs[-1]["lacuna"] == "fca_corrente_http_404" and not logs[-1]["zip_validado"]
    for kind, key in [("fca", 2026), ("dfp", 2025), ("itr", 2026), ("ipe", 2027)]:
        with pytest.raises(ValueError):
            cvm.fetch(kind, key, day, logs)
        assert "lacuna" not in logs[-1]
    assert cvm.source("ipe", 2027).endswith("/IPE/DADOS/ipe_cia_aberta_2027.zip")
    assert not any(kind == "ipe" for kind, _ in cvm.plan("acoes", day))
    for code in (301, 403, 429, 500):
        response.status_code = code
        with pytest.raises(ValueError):
            cvm.fetch("fca", 2027, day, logs)
    response.status_code = 200
    with pytest.raises(BadZipFile):
        cvm.fetch("fca", 2027, day, logs)


def test_partial_stock_panel_keeps_share_classes_and_unreported_codes(monkeypatch):
    day = date(2027, 1, 4)
    monkeypatch.setattr(cvm, "sleep", lambda seconds: None)
    monkeypatch.setattr(cvm.requests, "get", lambda url, **kw: Response(404, b""))
    scope = pd.DataFrame({"Ação": ["TEST3", "TEST4", "ZERO3"], "CNPJ_CIA": ["01", "01", "02"],
                          "FCA_ID_DOC": ["1", "1", "2"], "FCA_VERSAO": 1, "FCA_DT_REFER": "2026-01-01",
                          "FCA_DT_RECEB": "2026-03-01", "Valor_Mobiliario": "Ações Ordinárias"})
    sectors = scope.drop_duplicates("CNPJ_CIA").rename(columns=lambda k: k.removeprefix("FCA_"))
    sectors = sectors[cvm.a.FCA_JOIN].copy()
    sectors["Setor_Atividade"] = "Indústria"
    data = pd.DataFrame([dict(CNPJ_CIA="01", DT_REFER="2026-09-30", DT_RECEB="2026-11-01",
                              VERSAO=1, ID_DOC="301", DFP_ID_DOC="102", DFP_DT_REFER="2025-12-31",
                              DFP_DT_RECEB="2026-03-12", DFP_VERSAO=2, Escopo="con", EBIT=5,
                              Ativo=100, Fornecedores=5, Caixa=5, Aplicacoes=0, DividaLiquida=15,
                              PL=50, Acoes=1000)])
    original = cvm.stock_data

    def stock_data(kind, year, day, load):
        if (kind, year) == ("fca", 2027):
            return original(kind, year, day, load)
        if kind == "fca":
            return (sectors, scope, sectors), {}
        return data, {}

    monkeypatch.setattr(cvm, "stock_data", stock_data)
    monkeypatch.setattr(cvm.a, "fca_asof", lambda idx, assets, day: assets)
    monkeypatch.setattr(cvm.a, "ttm", lambda *args: data)
    monkeypatch.setattr(cvm, "fund_audit", lambda *args, **kwargs: dict(ambos=1))
    panels = {"fiis": "não reutilizar"}
    result = cvm.audit(day, panels=panels)
    info = result["classes"]["acoes"]
    assert info["ok"] and info["parcial"] and not result["completo"]
    assert result["lacunas"] == ["fca_corrente_http_404"] and info["anos_fca_utilizados"] == [2026]
    assert info["ambos"] == 1 and info["sem_protocolo_exigivel"] == 1
    assert "fiis" not in panels and "TEST3" not in json.dumps(result)
    x = panels["acoes"]
    assert x.ticker.tolist() == ["TEST3", "TEST4", "ZERO3"] and x["isin"].isna().all()
    assert x.qualidade.notna().tolist() == [True, True, False]
    assert x.protocolo.iloc[1] == "301" and x.dfp_versao.iloc[0] == 2


def test_private_fund_panel_keeps_quarter_identity_and_no_inferred_ticker():
    monthly = pd.DataFrame({"CNPJ": ["00.000.000/0001-99"], "ISIN": ["BRTEST000001"],
                            "fim": pd.Timestamp("2026-11-30"), "Data_Entrega": pd.Timestamp("2026-12-10"),
                            "Nome_Fundo_Classe": "Fundo", "Versao": 1, "protocolo": "1", "confirmado": True,
                            cvm.f.EQUITY: 100, "Valor_Ativo": 125, "VPA": 10})
    quarters = [monthly.assign(fim=q, caixa=10., protocolo=str(i + 2), Versao=i + 1)
                for i, q in enumerate(cvm.periods(DAY)[2])]
    frame = cvm.fund_panel(DAY, cvm.fund_factors(monthly, quarters), quarters)
    assert frame.ticker.isna().all() and frame["isin"].iat[0] == "BRTEST000001"
    assert frame.id.iat[0] == "00000000000199" and frame.qualidade.iat[0] == .4
    assert frame.protocolo_t1.iat[0] == "2" and frame.versao_t4.iat[0] == 4
    assert frame.referencia_t4.iat[0] == "2026-09-30"


def test_checked_download_is_in_memory_and_crc_failure_stops(monkeypatch):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("data.csv", "test-value")
    original = buf.getvalue()
    response = Response(200, original)

    def get(url, **kw):
        assert url == "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/ITR/DADOS/itr_cia_aberta_2026.zip"
        assert not kw["allow_redirects"]
        return response

    monkeypatch.setattr(cvm.requests, "get", get)
    logs = []
    assert cvm.fetch("itr", 2026, DAY, logs).read() == original
    assert logs[0]["sha256"] == sha256(original).hexdigest()
    assert logs[0]["idade_zip_dias_utc"] == 1
    response.body = original.replace(b"test-value", b"test-other")
    with pytest.raises(ValueError):
        cvm.fetch("itr", 2026, DAY, logs)
    assert not logs[-1]["zip_validado"]
    with pytest.raises(ValueError):
        cvm.source("https://example.org", 2026)


def test_failure_is_isolated_and_never_enables_publication(monkeypatch):
    def fail(day, load):
        raise ValueError("Não divulgar conteúdo da resposta")

    monkeypatch.setattr(cvm, "stock_audit", fail)
    monkeypatch.setattr(cvm, "fund_audit", lambda day, load: {"ambos": 2})
    result = cvm.audit(DAY)
    assert not result["completo"] and not result["publicavel"] and not result["point_in_time"]
    assert result["classes"]["acoes"] == {"ok": False, "erro": "ValueError"}
    assert result["classes"]["fiis"]["ambos"] == 2


def test_private_root_rejects_public_or_existing_collection(tmp_path, monkeypatch):
    monkeypatch.setenv("SCREENER_RAW_ARCHIVE_DIR", str(tmp_path / "original"))
    for path in (cvm.ROOT / "docs/saida", cvm.ROOT / "data/raw-archive", tmp_path / "original/sub"):
        with pytest.raises(ValueError):
            cvm.private_root(path)
    assert cvm.private_root(tmp_path / "cvm") == (tmp_path / "cvm").resolve()


@pytest.mark.skipif(not shutil.which("openssl"), reason="Integração requer OpenSSL")
def test_capture_archives_before_filters_and_preserves_source_bytes(tmp_path, monkeypatch):
    cert, key = tmp_path / "test.pem", tmp_path / "test.key"
    subprocess.run(["openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-subj", "/CN=Temporary", "-days", "1", "-keyout", str(key), "-out", str(cert)],
                   check=True, capture_output=True)
    monkeypatch.setattr(cvm, "RECIPIENT", cert)
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "4")
    monkeypatch.setattr(cvm, "sleep", lambda seconds: None)
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("synthetic.csv", "unfiltered-row")
    monkeypatch.setattr(cvm.requests, "get", lambda url, **kw: Response(200, buf.getvalue()))
    root = tmp_path / "private"
    # O ZIP é estruturalmente válido, mas os CSVs não têm layout CVM. Ambos os
    # pacotes devem existir antes de os leitores de cada classe detectarem isso.
    report = cvm.audit(DAY, root)
    assert not report["completo"] and len(report["downloads"]) == 12
    assert len(list(root.rglob("*.cms"))) == 2 and not list(root.rglob("*.zip"))
    for asset, count in [("acoes", 4), ("fiis", 8)]:
        path = root / str(DAY) / "123-4" / f"{asset}.zip.cms"
        assert sha256(path.read_bytes()).hexdigest() == report["arquivos_cms"][asset]["sha256"]
        assert b"unfiltered-row" not in path.read_bytes()
        decrypted = subprocess.run(["openssl", "cms", "-decrypt", "-binary", "-inform", "DER",
                                    "-inkey", str(key), "-in", str(path)], check=True, capture_output=True)
        with ZipFile(BytesIO(decrypted.stdout)) as z:
            manifest = json.loads(z.read("manifesto.json"))
            assert manifest["tipo"] == asset and manifest["linhas_entrada"] == count
            receipts = json.loads(z.read("entrada-sem-score.json"))
            for row in receipts["data"]:
                meta = dict(zip(receipts["columns"], row))
                assert meta["url"].endswith(meta["nome_original"])
                assert z.read(meta["membro"]) == buf.getvalue()
                assert meta["sha256"] == sha256(buf.getvalue()).hexdigest()
    assert cvm.audit(DAY, root)["arquivos_cms"] == {}


@pytest.mark.skipif(not shutil.which("openssl"), reason="Integração requer OpenSSL")
@pytest.mark.parametrize("failed", [False, True])
def test_funds_independent_envelopes_preserve_whole_zips_and_previous_batches(tmp_path, monkeypatch, failed):
    cert, key = tmp_path / "test.pem", tmp_path / "test.key"
    subprocess.run(["openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-subj", "/CN=Temporary", "-days", "1", "-keyout", str(key), "-out", str(cert)],
                   check=True, capture_output=True)
    monkeypatch.setattr(cvm, "RECIPIENT", cert)
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "4")
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("synthetic.csv", "full-zip")
    raw = buf.getvalue()
    monkeypatch.setattr(cvm, "GROUP_BYTES", 3 * len(raw))
    monkeypatch.setattr(cvm, "sleep", lambda seconds: None)

    def get(url, **kwargs):
        if url.endswith("fca_cia_aberta_2027.zip"):
            return Response(404, b"")
        if failed and url.endswith("fi_entrega_documento_202611.zip"):
            return Response(500, b"")
        return Response(200, raw)

    monkeypatch.setattr(cvm.requests, "get", get)
    monkeypatch.setattr(cvm, "stock_audit", lambda day, reader, **kw: dict(ambos=1, parcial=reader("fca", 2027) is None))
    monkeypatch.setattr(cvm, "fund_audit", lambda *args, **kw: dict(ambos=2))
    day = date(2027, 1, 4)
    report = cvm.audit(day, tmp_path / "private", panels={})
    assert not report["completo"] and report["classes"]["acoes"]["parcial"]
    assert report["arquivos_cms"]["acoes"]["entradas"] == 3
    assert report["classes"]["fiis"]["ok"] == (not failed)
    batches = report["arquivos_cms"]["fiis"]
    assert batches["entradas"] == (7 if failed else 8)
    assert list(batches["arquivos"]) == ["fiis.zip.cms", "fiis-02.zip.cms", "fiis-03.zip.cms"]
    members = []
    for name, metadata in batches["arquivos"].items():
        path = tmp_path / "private" / str(day) / "123-4" / name
        assert path.stat().st_size == metadata["bytes"] <= 65 * 2**20
        assert sha256(path.read_bytes()).hexdigest() == metadata["sha256"]
        decrypted = subprocess.run(["openssl", "cms", "-decrypt", "-binary", "-inform", "DER",
                                    "-inkey", str(key), "-in", str(path)], check=True, capture_output=True)
        with ZipFile(BytesIO(decrypted.stdout)) as z:
            files = [n for n in z.namelist() if n.endswith(".zip")]
            assert len(files) == metadata["entradas"] and all(z.read(n) == raw for n in files)
            members.extend(files)
    assert len(set(members)) == batches["entradas"]

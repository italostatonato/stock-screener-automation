"""Sem rede, com as estruturas e valores dos controles documentais do piloto."""
from hashlib import sha256
import pytest

from research.radar.psyche_avisos import parse, window, coverage, URL

CUTOFF = "2026-12-21T10:07:00-03:00"
ICNE = ("53137434000102", "BRICNECTF002", "ICNE11")
BTSI = ("36930464000144", "BRBTSICTF001", "BTSI11")


def fixture(paper=ICNE, extra="", version=1):
    cnpj, isin, ticker = paper
    doc, day, hour, value, pay = (1415158, 17, "17:28", "7.72205773", 28) if paper == ICNE else (
        1417971, 21, "18:03", "4.45", 30)
    code = f"{cnpj}-ACE{day}122026V{version:02d}-{doc:09d}"
    raw = f"""<DadosEconomicoFinanceiros><DadosGerais><CNPJFundo>{cnpj}</CNPJFundo>
    <DataInformacao>2026-12-{day}</DataInformacao></DadosGerais>
    <InformeRendimentos><Provento><CodISIN>{isin}</CodISIN><CodNegociacao>{ticker}</CodNegociacao>
    <Rendimento><DataBase>2026-12-{day}</DataBase><DataPagamento>2026-12-{pay}</DataPagamento>
    <ValorProvento>{value}</ValorProvento></Rendimento>{extra}</Provento>
    </InformeRendimentos></DadosEconomicoFinanceiros>""".encode()
    delivery = f"2026-12-{day}T{hour}"
    capture = "2026-12-28T23:00:00+00:00"
    info = dict(arquivo=f'attachment; filename="{code}.xml"', acesso=capture,
                url=URL+str(doc), sha256=sha256(raw).hexdigest())
    proof = dict(id_fnet=doc, protocolo=code, cnpj_classe=cnpj, entrega=delivery,
                 referencia=delivery[:10], status="entregue", versao=version, captura=capture,
                 sha256="f"*64, primeira_entrega=delivery if version == 1 else None)
    return raw, info, proof


def measure(events, paper=ICNE):
    return window(events, paper, "2025-12-21", "2026-12-21", CUTOFF)


def test_amortization_receipt_duplicates_and_payment_after_cutoff():
    extra = """<Amortizacao tipo="Parcial"><DataBase>2026-12-17</DataBase>
    <DataPagamento>2026-12-28</DataPagamento><ValorProvento>4.63902719</ValorProvento></Amortizacao>
    </Provento><Provento><CodISIN>BRICNER26M11</CodISIN><CodNegociacao>ICNE13 </CodNegociacao>
    <Rendimento><DataBase>2026-12-17</DataBase><DataPagamento>2026-12-28</DataPagamento>
    <ValorProvento>0.1</ValorProvento></Rendimento>"""
    rows = parse(*fixture(extra=extra))
    assert len(rows) == 3 and rows[-1]["ticker"] == "ICNE13"
    result = measure(rows*2)
    assert result["rendimentos"] == "7.72205773" and result["amortizacoes"] == 1
    assert result["capturadas_ate_corte"] == 0 and result["dy_verificado"] is None
    with pytest.raises(ValueError, match="duplicação"):
        measure(rows+[dict(rows[0], id_fnet=999)])
    with pytest.raises(ValueError, match="versões"):
        measure(parse(*fixture(version=2)))


def test_btsi_document_after_signal_and_tampering():
    raw, info, proof = fixture(BTSI)
    events = parse(raw, info, proof)
    assert events[0]["valor"] == "4.45"
    assert measure(events, BTSI)["rendimentos"] is None
    assert window(events, BTSI, "2025-12-28", "2026-12-28", "2026-12-28T10:07:00-03:00")[
        "rendimentos"] == "4.45"
    for args in [(raw+b" ", info, proof), (raw, info, dict(proof, versao=2)),
                 (raw, info, dict(proof, cnpj_classe="0"*14))]:
        with pytest.raises(ValueError):
            parse(*args)


def test_empty_success_error_partial_and_last_verified_query():
    def check(*items):
        return coverage(items, ICNE, "2025-12-21", "2026-12-18", CUTOFF)

    q = dict(cnpj=ICNE[0], isin=ICNE[1], ticker=ICNE[2], consulta="2026-12-21T09:05:00-03:00",
             status="ok", escopo="todos_os_avisos", paginas_completas=True, vinculo_conferido=True,
             versoes_conferidas=True, sha256="a"*64, inicio="2025-12-21", fim="2026-12-18", quantidade=0)
    assert check(q)["estado"] == "vazia_valida"
    for key, value in [("status", "falha"), ("fim", "2026-12-17"), ("paginas_completas", False),
                       ("vinculo_conferido", False), ("versoes_conferidas", False)]:
        bad = dict(q, **{key: value})
        assert check(bad)["estado"] == "indisponivel"
        assert check(q, bad)["consulta"] == q["consulta"]
    assert check(dict(q, escopo="documento"))["estado"] == "sem_consulta"
    assert check(dict(q, consulta="2026-12-21T14:00:00+00:00"))["estado"] == "sem_consulta"
    assert check(dict(q, quantidade=1))["estado"] == "com_avisos"

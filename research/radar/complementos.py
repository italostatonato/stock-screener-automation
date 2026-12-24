"""Transcrições pontuais. Valores por unidade histórica, sempre na data-com."""
from copy import deepcopy

from research.radar import proventos as p

NOV = "2016-11-30"
NOV_SOURCE = ("https://www.infomoney.com.br/mercados/atencao-acoes-de-itau-itausa-e-locamerica-"
              "sofrem-alteracao-nos-precos-apos-dividendos-confira/")
DEC = "2016-12-29"
JAN = "2017-01-31"
URL = "https://fnet.bmfbovespa.com.br/fnet/publico/exibirDocumento?cvm=true&id="
# Aviso, ISIN do direito, data-com, crédito e valor unitário em R$.
FUNDS = [
    ("https://www.hedgeinvest.com.br/arquivos/HGBS/Informe_Rendimentos/Rendimentos_HGBS.pdf#page=2",
     "BRHGBSCTF000", DEC, "2017-01-13", 13.80),
    ("https://www.hedgeinvest.com.br/arquivos/HGBS/Informe_Rendimentos/Rendimentos_HGBS.pdf#page=2",
     "BRHGBSCTF000", JAN, "2017-02-14", 13.80),
    (6839, "BREDGACTF001", "2016-11-23", "2016-11-30", .416832958),
    (6978, "BRHGLGCTF004", NOV, "2016-12-14", 8.70),
    (6973, "BRHGCRCTF000", NOV, "2016-12-14", 9.00),
    (6980, "BRHGRECTF006", NOV, "2016-12-14", 10.10),
    (6993, "BRBBPOCTF003", NOV, "2016-12-14", .95504230),
    (7005, "BRMXRFCTF008", NOV, "2016-12-14", .80),
    (6977, "BRJSRECTF007", NOV, "2016-12-21", .86),
    (6946, "BRKNCRCTF000", NOV, "2016-12-13", 1.04),
    (6948, "BRKNIPCTF001", NOV, "2016-12-13", .79),
    (6994, "BRBBRCCTF004", NOV, "2016-12-14", .79),
    (6988, "BRFIGSCTF009", NOV, "2016-12-14", .833333333333333),
    (6992, "BRRBRDCTF008", NOV, "2016-12-14", .4712),
    (NOV_SOURCE, "BRABCPCTF000", NOV, "2016-12-07", 0.075),
    (NOV_SOURCE, "BRAGCXCTF003", NOV, "2016-12-15", 8.73),
    (NOV_SOURCE, "BRCPTSCTF004", NOV, "2016-12-14", 0.9),
    (NOV_SOURCE, "BRHGBSCTF000", NOV, "2016-12-14", 13.8),
    (NOV_SOURCE, "BRPQDPCTF004", NOV, "2016-12-20", 11.070869979),
    (NOV_SOURCE, "BRVRTACTF008", NOV, "2016-12-15", 1.184198),
    (NOV_SOURCE, "BRKNRICTF007", NOV, "2016-12-14", 0.92),
    (NOV_SOURCE, "BRNSLUCTF008", NOV, "2016-12-07", 1.487735124),
    (NOV_SOURCE, "BRRNGOCTF003", NOV, "2016-12-14", 0.65),
    (NOV_SOURCE, "BRSDILCTF004", NOV, "2016-12-14", 0.66),
    (NOV_SOURCE, "BRXPCMCTF009", NOV, "2016-12-14", 0.78),
    ("https://brfiis.com.br/fundos/PQDP11?page=19", "BRPQDPCTF004", DEC, "2017-01-20", 14.24673126),
    ("https://brfiis.com.br/fundos/KNRI11/proventos?pagina=10", "BRKNRICTF007", JAN, "2017-02-14", .92),
    # MXRF11 tinha dez vezes o valor por cota hoje exibido em base desdobrada.
    ("https://brfiis.com.br/fundos/MXRF11/proventos?pagina=10", "BRMXRFCTF008", DEC, "2017-01-13", .85),
    ("https://brfiis.com.br/fundos/MXRF11/proventos?pagina=10", "BRMXRFCTF008", JAN, "2017-02-14", .80),
    (7774, "BRJSRECTF007", DEC, "2017-01-20", .89),
    (7838, "BRHGRECTF006", DEC, "2017-01-13", 10.70),
    (7716, "BRFIGSCTF009", DEC, "2017-01-13", .833333333333333),
    (7862, "BRRBRDCTF008", DEC, "2017-01-13", .4726),
    (7836, "BRHGLGCTF004", DEC, "2017-01-13", 8.70),
    (7846, "BRCPTSCTF004", DEC, "2017-01-13", .80),
    (7856, "BRBBRCCTF004", DEC, "2017-01-13", 1.02),
    ("https://api.mziq.com/mzfilemanager/v2/d/e214bee5-9cca-4646-9a2b-7a41b30b32c7/"
     "7af7320a-cb60-487a-9d1d-e00b4c549a18?origin=1", "BRVRTACTF008", DEC, "2017-01-13", 1.175280),
    (8717, "BRHGRECTF006", JAN, "2017-02-14", 10.10),
    (8737, "BRJSRECTF007", JAN, "2017-02-21", .93),
    (8735, "BRKNIPCTF001", JAN, "2017-02-13", .85),
    (8734, "BRKNCRCTF000", JAN, "2017-02-13", 1.14),
    (8669, "BRCPTSCTF004", JAN, "2017-02-14", 1.00),
    (8719, "BRHGCRCTF000", JAN, "2017-02-14", 9.00),
    (8729, "BRFIGSCTF009", JAN, "2017-02-14", .833333333333333),
    (8679, "BRVRTACTF008", JAN, "2017-02-15", 1.147382),
    ("https://brfiis.com.br/fundos/HGLG11/documentos/2017-mai-31/rendimentos-e-amortizacoes-13644",
     "BRHGLGCTF004", JAN, "2017-02-14", 8.70),
    (8681, "BRBBPOCTF003", JAN, "2017-02-14", .95504230),
]

# Exigir código CVM e ISIN da ação histórica. Não transferir valores de sucessores.
IDENTITY = {
    "ENAT3": ("22365", "BRENATACNOR0"), "LINX3": ("23035", "BRLINXACNOR0"),
    "JBSS3": ("20575", "BRJBSSACNOR8"), "TIMP3": ("17639", "BRTIMPACNOR1"),
    "GNDI3": ("24384", "BRGNDIACNOR2"), "SMLS3": ("24252", "BRSMLSACNOR1"),
    "LAME3": ("8087", "BRLAMEACNOR9"), "LAME4": ("8087", "BRLAMEACNPR6"),
    "LCAM3": ("22691", "BRLCAMACNOR3"), "ODPV3": ("20125", "BRODPVACNOR4"),
    "PETZ3": ("25089", "BRPETZACNOR2"), "BKBR3": ("24317", "BRBKBRACNOR4"),
    "CRFB3": ("24171", "BRCRFBACNOR2"),
}
CASH = [
    ("JBSS3", "2020-04-28", "2020-05-07", .54059514, "2020-04-28",
     "https://www.imprensaoficial.com.br/Certificacao/GatewayCertificaPDF.aspx?notarizacaoID=099a25ad-368e-4874-af58-3acae8684c6c"),
    ("JBSS3", "2022-05-16", "2022-05-24", 1., "2022-05-11",
     "https://publicidadelegal.valor.com.br/valor/2022/06/14/JBS1562965414062022.pdf#page=1"),
    ("JBSS3", "2025-05-23", "2025-06-17", 1., "2025-05-23",
     "https://api.mziq.com/mzfilemanager/v2/d/043a77e1-0127-4502-bc5b-21427b991b22/322d327b-ec82-3672-e381-15c0e4d6c821?origin=1"),
    ("ENAT3", "2020-04-16", "2020-04-28", 1.142694902, "2020-04-16",
     "https://s3.amazonaws.com/mz-filemanager/58581687-ef6b-4185-99f8-7189e4d08a71/"
     "e549de98-4b9e-4477-9ea2-4cbf536afbe7_2020-04-16-Aviso%20aos%20acionistas%20pos%20RCA%20Dividendos_PORT_VF.pdf"),
    ("ENAT3", "2021-04-30", "2021-05-11", .19385609816, "2021-04-30",
     "https://br.advfn.com/jornal/2021/05/enauta-aprova-pagamento-de-dividendos-no-valor-de-r-521-milhoes"),
    ("ENAT3", "2022-04-26", "2022-05-30", 1.70841511833, "2022-04-26",
     "https://vipfiles.valor.com.br/BDEmpresas/622228.pdf#page=13"),
    ("ENAT3", "2023-04-28", "2023-05-15", .14997428753, None, "https://playinvest.com.br/dividendos/enat3"),
    ("LINX3", "2020-04-30", "2020-05-20", .112460232, "2020-04-30",
     "https://br.advfn.com/jornal/2020/05/linx-linx3-aprova-dividendos-de-r-20-milhoes"),
]

# Protocolos ENET da CVM, ligados a URLs, versões e hashes no CSV de avisos.
# Última versão lida para simulação ex post. Não projetar retificações para trás.
ENET = [
    ("JBSS3", "2021-04-28", "2021-05-05", 1.01667969, "DIV", "2021-04-28", 858552),
    ("JBSS3", "2021-08-16", "2021-08-24", 1.00134118, "DIV", "2021-08-11", 894360),
    ("JBSS3", "2021-11-16", "2021-11-24", 1., "DIV", "2021-11-10", 915463),
    ("JBSS3", "2022-11-16", "2022-11-24", 1., "DIV", "2022-11-10", 1031198),
    ("JBSS3", "2023-06-22", "2023-06-29", 1., "DIV", "2023-06-19", 1114688),
    ("JBSS3", "2024-08-19", "2024-10-07", 2., "DIV", "2024-08-13", 1271334),
    ("JBSS3", "2024-11-22", "2025-01-15", 1., "DIV", "2024-11-13", 1303526),
    ("JBSS3", "2025-04-29", "2025-05-14", 2., "DIV", "2025-04-29", 1367479),
    ("GNDI3", "2020-03-25", "2020-08-26", .16672735, "DIV", "2020-03-25", 748253),
    ("SMLS3", "2019-12-30", "2020-01-17", .27025515, "JCP", "2019-12-10", 725766),
    ("SMLS3", "2020-08-03", "2020-12-18", .835074, "DIV", "2020-07-31", 780391),
    ("SMLS3", "2020-11-30", "2021-01-29", .43449110, "JCP", "2020-11-25", 811226),
    ("TIMP3", "2019-08-09", "2019-10-08", .152419292, "JCP", "2019-07-30", 714586),
    ("TIMP3", "2019-10-07", "2020-01-24", .156471242, "JCP", "2019-09-25", 730969),
    ("TIMP3", "2020-01-17", "2020-01-29", .102353024, "JCP", "2019-12-19", 732017),
]
for _ticker in ("LAME3", "LAME4"):
    ENET.extend([
        (_ticker, "2019-12-09", "2020-02-03", .168, "JCP", "2019-12-02", 724491),
        (_ticker, "2020-01-10", "2020-04-13", .0147, "JCP", "2019-12-23", 727888),
        (_ticker, "2021-01-04", "2021-03-01", .2149, "JCP", "2020-12-18", 819220),
    ])


def confirmed():
    import pandas as pd

    checks = pd.read_csv(p.OUTPUT / "lacunas_avisos.csv").set_index("protocolo", verify_integrity=True)
    events = []
    for ticker, day, paid, amount, kind, approved, protocol in ENET:
        row = checks.loc[protocol]
        if int(row.codigo_cvm) != int(IDENTITY[ticker][0]):
            raise ValueError("Protocolo de emissor diferente")
        events.append(dict(ticker=ticker, dataCom=day, dataPag=paid, valor=amount, tipo=kind,
                           aprovado=approved, entrega=row.entrega, url=row.url))
    return events


def crfb(doc):
    """Mesma data-com, mas duas parcelas, comprovadas por créditos distintos."""
    result = deepcopy(doc)
    for com, amount, paid in [("2019-08-21", .1184432437, ["2019-09-27", "2019-11-29"]),
                              ("2020-08-21", .121398406, ["2020-09-25", "2020-11-23"])]:
        rows = [e for e in result["proventos"] if e["dataCom"] == com and e["tipo"] == "JCP"]
        if len(rows) != 2 or any(e["valor"] != amount or e.get("dataPag") for e in rows):
            raise ValueError("Rever a conciliação de CRFB3")
        for event, date in zip(rows, paid):
            event.update(dataPag=date, pagEstimado=False, url="https://playinvest.com.br/dividendos/CRFB3")
    return result


def fund_doc(doc, isin):
    doc = p.supplement(doc, isin)
    for source, key, day, paid, value in FUNDS:
        if key != isin:
            continue
        if any(e["dataCom"] == day and e["tipo"] == "REND" for e in doc["proventos"]):
            raise ValueError(f"Rendimento já existente em {isin} em {day}")
        doc["proventos"].append(dict(dataCom=day, dataPag=paid, tipo="REND", valor=value,
                                     url=URL + str(source) if isinstance(source, int) else source))
    return doc

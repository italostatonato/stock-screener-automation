from zipfile import ZipFile

import pandas as pd

from research.radar.fnet import CASES, compare, deliveries, match_cash


def test_duas_parcelas_na_mesma_data_nao_se_confundem():
    common = dict(dataCom="2020-01-31", dataPag="2020-02-10")
    cash = [dict(**common, tipo="REND", valor=.74), dict(**common, tipo="AMORT", valor=.56)]
    assert match_cash(cash, "2020-01-31", "2020-02-10", "REND", .74) == "igual"
    assert match_cash(cash, "2020-01-31", "2020-02-10", "REND", 1.3) == "diverge"
    assert match_cash(cash, "2020-01-31", "2020-02-11", "REND", .74) == "ausente"
    assert match_cash(cash * 2, "2020-01-31", None, "REND", .74) == "ambiguo"


def test_isin_mes_e_amortizacao():
    example = next(c for c in CASES if c[1] == "SPTW11")
    rows = pd.DataFrame(dict(CNPJ="A", ISIN=example[2], Versao=1, VPA=100, DY_CVM=.013,
                             Data_Referencia=pd.to_datetime(["2019-12-01", "2020-01-01"]),
                             Data_Entrega=pd.Timestamp("2020-02-17"), ambiguo=False))
    assert compare(rows, example)["teste"] == "coincide_com_soma"
    rows.loc[1, "CNPJ"] = "B"
    assert compare(rows, example)["teste"] == "sem_par_univoco"


def test_conserva_v1_inativa_e_nao_confunde_fiim(tmp_path):
    path = tmp_path / "teste.zip"
    with ZipFile(path, "w") as output:
        output.writestr("fi_entrega_documento_202607.csv", (
            "Tipo_Fundo_Classe;Sistema_Origem;Tipo_Documento;Ativo;Tipo_Apresentacao;ID_Documento;"
            "CNPJ_Fundo_Classe;Data_Hora_Entrega\n"
            "CLASSES - FII;FNET;INFORM MENSAL;N;Apresentação;1;A;2026-08-14 20:00:00\n"
            "CLASSES - FII;FNET;INFORM MENSAL;S;Reapresentação;2;A;2026-08-31 10:00:00\n"
            "CLASSES FIIM;FNET;CDA;S;Apresentação;3;B;2026-08-14 18:00:00\n").encode("latin1"))
    result, = deliveries(path)
    assert result["fii_fnet"] == 2
    assert result["reapresentados"] == result["inativos"] == 1
    assert result["cnpj_mensal_repetido"] == result["mensal_18h_ou_depois"] == 1

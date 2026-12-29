"""Amostras locais mínimas. Nenhum teste depende de rede ou de ZIPs de produção."""
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
from zipfile import ZipFile

import pytest

from research.radar import psyche_identidades as ident

DIA = date(2026, 12, 28)
A, B = "BRCURYACNOR3", "BRJHSFACNOR2"
C, D = "08.924.783/0001-01", "97.521.225/0001-25"


def zip_local(membros):
    memoria = BytesIO()
    with ZipFile(memoria, "w") as z:
        for nome, texto in membros.items():
            z.writestr(nome, texto.encode("latin1"))
    return memoria.getvalue()


def test_colisoes_nao_sao_desempatadas_pela_ordem():
    assert ident.isin(A) and ident.isin(B)
    assert not any(map(ident.isin, ["", "000000000000", A[:-1] + "0", A.lower()]))
    pares = [("a", A), ("a", A), ("b", B), ("c", B), ("d", "0")]
    assert ident.unicos(pares, ident.isin)[0] == {"a"}
    pares.append(("a", B))
    for ordem in (pares, reversed(pares)):
        ok, info = ident.unicos(ordem, ident.isin)
        assert not ok and info["chaves_ambiguas"] == 1 and info["ids_compartilhados"] == 1
    assert not ident.unicos([("a", A), ("a", "")], ident.isin)[0]


def test_cda_validade_e_competencia():
    csv = ("DT_COMPTC;CD_ATIVO;CD_ISIN;DT_INI_VIGENCIA;DT_FIM_VIGENCIA\n"
           f"2026-11-30;CURY3;{A};2021-01-01;\n"
           f"2026-11-30;ANTG3;{A};2021-01-01;2026-12-28\n"
           f"2026-11-30;FUTR3;{B};2026-12-29;\n")
    with ZipFile(BytesIO(zip_local({"cda_fi_BLC_4_202611.csv": csv}))) as z:
        r = ident.cda(z, "2026-11", DIA, {"acoes": {"CURY3", "ANTG3", "FUTR3"}})
        assert r["literal"]["acoes"] == 3 and r["com_filtros"]["acoes"] == 1
        with pytest.raises(ValueError, match="Competência"):
            ident.cda(z, "2026-11", date(2026, 11, 29), {})


def test_fii_retificacao_so_apos_entrega():
    csv = ("CNPJ_Fundo_Classe;Data_Referencia;Data_Entrega;Versao;Mercado_Negociacao_Bolsa;Codigo_ISIN\n"
           f"{C};2026-11-01;2026-12-15;1;S;{A}\n"
           f"{C};2026-11-01;2026-12-28;2;S;{B}\n"
           f"{D};2026-11-01;2026-12-15;1;S;{B}\n")
    with ZipFile(BytesIO(zip_local({"inf_mensal_fii_geral_2026.csv": csv}))) as z:
        assert ident.fii(z, "2026-11", date(2026, 12, 15))["classes"] == 0
        assert ident.fii(z, "2026-11", DIA)["bolsa"]["chaves_univocas"] == 2
        assert ident.fii(z, "2026-11", date(2026, 12, 29))["bolsa"]["chaves_univocas"] == 0


def test_fca_documentos_e_especies():
    indice = ("CNPJ_CIA;DT_REFER;DT_RECEB;VERSAO;ID_DOC\n"
              f"{C};2026-01-01;2026-01-05;1;1\n{C};2026-01-01;2026-12-28;2;2\n")
    tipos = ("CNPJ_Companhia;Data_Referencia;Versao;ID_Documento;Codigo_Negociacao;"
             "Mercado;Sigla_Entidade_Administradora;Data_Inicio_Negociacao;Data_Fim_Negociacao\n"
             f"{C};2026-01-01;1;1;AAA3;Bolsa;B3;2020-01-01;\n"
             f"{C};2026-01-01;1;1;AAA4;Bolsa;B3;2020-01-01;\n"
             f"{C};2026-01-01;2;2;BBB3;Bolsa;B3;2020-01-01;\n")
    dados = zip_local({"fca_cia_aberta_2026.csv": indice, "fca_cia_aberta_valor_mobiliario_2026.csv": tipos})
    with ZipFile(BytesIO(dados)) as z:
        amostra = {"acoes": {"AAA3", "AAA4", "BBB3"}}
        assert ident.fca(z, DIA, amostra)["com_filtros"]["acoes"] == 2
        assert ident.fca(z, date(2026, 12, 29), amostra)["com_filtros"]["acoes"] == 1


@pytest.mark.parametrize("carimbo,bloqueado", [
    ("2026-12-28T02:59:59+00:00", False),
    ("2026-12-28T03:00:00+00:00", True),
    ("2026-12-29T00:00:00+00:00", True),
])
def test_corte_sao_paulo_integridade_e_origem(tmp_path, carimbo, bloqueado):
    def verificar():
        return ident.verificar(tmp_path, "FI/DOC/CDA", "amostra", DIA, lambda z: {"linhas": 1})

    assert verificar()["bloqueio"] == "sem_metadados"
    conteudo = zip_local({"membro.csv": "x\n1"})
    meta = dict(url=ident.CVM + "FI/DOC/CDA/DADOS/amostra.zip", coleta=carimbo,
                sha256=sha256(conteudo).hexdigest())
    indice = tmp_path / "amostra.meta"
    indice.write_text(json.dumps(meta))
    assert verificar()["bloqueio"] == "sem_zip"
    caminho = tmp_path / "amostra.zip"
    caminho.write_bytes(conteudo)
    r = verificar()
    assert (r["admissivel"] is None) == bloqueado
    assert bool(r["retrospectivo"]) == bloqueado
    indice.write_text(json.dumps(dict(meta, coleta="2026-12-20T12:00:00")))
    with pytest.raises(ValueError, match="fuso"):
        verificar()
    indice.write_text(json.dumps(dict(meta, url="https://example.invalid")))
    with pytest.raises(ValueError, match="origem"):
        verificar()
    indice.write_text(json.dumps(meta))
    caminho.write_bytes(b"corrompido")
    with pytest.raises(ValueError, match="hash"):
        verificar()


def test_corte_bloqueia_snapshot_de_outro_dia_e_competencia_futura(tmp_path):
    for mes, sinal in [("2026-11", "2026-12-21"), ("2026-12", "2026-12-28")]:
        with pytest.raises(ValueError, match="incompatível"):
            ident.relatorio(DIA, mes, {"data": sinal}, tmp_path, tmp_path)

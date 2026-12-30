"""Protocolo FNET e cobertura em leitura local. Nenhum teste acessa a rede."""
import pytest

from research.radar import psyche_indice_avisos as avisos


def _html(revisao=False):
    v = 2 if revisao else 1
    d = "16/12/2026 14:58" if revisao else "14/12/2026 17:05"
    code = "16122026" if revisao else "14122026"
    tables = {
        "Fundo": {"CNPJ": "00000000000001"},
        "Classe": {"CNPJ": "00000000000002"},
        "Informações do Documento": {
            "Protocolo do Recebimento": f"00000000000002-ACE{code}V0{v}-000001234",
            "Identificação do Documento": avisos.TIPO, "Versão": v},
        "Informações Adicionais": {"Data de Referência": "14/12/2026", "Data de Entrega": d},
    }
    if revisao:
        tables["Informações Adicionais"]["Data da Reapresentação"] = d
    content = '<div id="protocolo">O documento foi entregue para CVM e B3'
    for title, fields in tables.items():
        content += f"<table><caption>{title}</caption>"
        content += "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in fields.items())
        content += "</table>"
    return (content + "</div>").encode()


def test_versao_unica_nao_comprova_vigencia_e_revisao_nao_antecipa_primeira_entrega():
    first = avisos.ler_protocolo("1234", _html())
    assert first["primeira_entrega"] == first["entrega"] == "2026-12-14T17:05"
    assert first["cnpj_fundo"] != first["cnpj_classe"]
    assert first["vigente"] is None and first["divulgacao"] is None
    revised = avisos.ler_protocolo(1234, _html(True))
    assert revised["entrega"] == revised["reapresentacao"] == "2026-12-16T14:58"
    assert revised["referencia"] == "2026-12-14"
    assert revised["primeira_entrega"] is None


def test_protocolo_recusa_id_tipo_cnpj_data_versao_ou_revisao_incompativeis():
    for a, b in [(b"1234", b"1235"), (b"-ACE", b"-COM"), (b"0002-", b"0003-"),
                 (b"16122026", b"14122026"), (b"V02", b"V01"),
                 (b"14:58", b"14:59")]:
        with pytest.raises(ValueError):
            avisos.ler_protocolo(1234, _html(True).replace(a, b, 1))
    with pytest.raises(ValueError):
        avisos.ler_protocolo(1234, b"<html>Indisponivel</html>")
    with pytest.raises(ValueError):
        avisos.protocolo("../1234")


def test_importacao_idempotente_recusa_troca_e_hash_divergente(tmp_path):
    source = tmp_path / "origem.html"
    source.write_bytes(_html())
    doc = avisos.importar(1234, source, tmp_path)
    assert avisos.importar(1234, source, tmp_path) == doc
    source.write_bytes(_html(True))
    with pytest.raises(ValueError, match="outro conteúdo"):
        avisos.importar(1234, source, tmp_path)
    stored = tmp_path / "protocolos/1234.html"
    stored.write_bytes(stored.read_bytes() + b" ")
    with pytest.raises(ValueError, match="hash"):
        avisos.protocolo(1234, tmp_path)


@pytest.mark.skipif(not (avisos.CACHE / "eventual_fi_2026.csv").is_file()
                    or not (avisos.pit.CACHE / "fi_entrega_documento_2021.zip").is_file()
                    or not all((avisos.CACHE / f"protocolos/{i}.meta").is_file() for i in avisos.AMOSTRA),
                    reason="Exige documentos locais da captura de 28/12/2026")
def test_amostra_dirigida_nao_define_denominador_de_cobertura():
    result = avisos.indice()
    assert result["entregas"]["zips"] == 28
    assert result["entregas"]["tabelas"] == 72
    assert result["entregas"]["fii_fnet"] == 108178
    assert result["eventuais"]["avisos_mercado_fii"] == 2078
    assert result["protocolos"] == 18
    assert result["sem_primeira_entrega"] == [1414271]
    assert result["encontrados_entregas"] == result["encontrados_eventuais"] == 0
    assert not any(r["apos_corte_entregas"] or r["apos_corte_eventuais"] for r in result["amostra"])
    assert result["permite_inferir_zero"] is False
    vg = [avisos.protocolo(d) for d in avisos.VGIR11]
    assert all(item["cnpj_classe"] == "29852732000191" for item in vg)
    assert [item["entrega"][:7] for item in vg] == [f"2026-{m:02}" for m in range(1, 13)]

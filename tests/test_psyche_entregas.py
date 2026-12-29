"""Provas sem rede usando projeções de XMLs públicos. Nenhum teste exige o cache."""
from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path

import pytest

from research.radar import psyche_entregas as pit

FILE = Path(__file__).resolve().parents[1] / "research/radar/resultados/psyche_entregas.json"
EVIDENCE = json.loads(FILE.read_bytes())
SAMPLES = {s["eventos"][0]["id"]: s for s in EVIDENCE["amostras"]}


def test_continuidade_e_chaves():
    assert {info["url"] for info in EVIDENCE["fontes"].values()} == set(pit.sources())
    assert len([p for p in EVIDENCE["fontes"] if p.startswith("fi_entrega")]) == 28
    inventory = EVIDENCE["por_competencia"]
    months = {f"{y}{m:02d}" for y in range(2021, 2027) for m in range(1, 13)}
    for name, total in [("mensal", 73720), ("trimestral", 23868)]:
        assert set(inventory[name]) == months
        assert EVIDENCE["totais"][name]["ids"] == sum(inventory[name].values()) == total
        assert inventory[name]["202612"] == 0
    assert all(inventory["mensal"][f"2025{m:02d}"] > 0 for m in range(1, 13))
    assert all(inventory["trimestral"][f"2025{m:02d}"] > 0 for m in [3, 6, 9, 12])
    assert EVIDENCE["chaves_com_fundo_e_classe"] == 70
    assert EVIDENCE["primeira_ja_reapresentada_sem_tipo"] == 7


@pytest.mark.parametrize("doc,key,v1,v2", [
    ("202715", "Rendimentos_Declarados", "73379129.2", "116521631.8"),
    ("657590", "encerramento_xml", "2024-03-31", "2024-03-28"),
    ("860804", "VPA", "86.967786", "86.794212"),
    ("1294433", "DY_CVM", "0.004485", "0.006316"),
])
def test_documento_e_conteudo_antes_entre_depois(doc, key, v1, v2):
    evidence = SAMPLES[doc]
    events = evidence["eventos"]
    assert [e["ativo_na_extracao"] for e in events] == ["N", "S"]
    cuts = evidence["cortes"]
    assert {d: pit.as_of(events[::-1], d) for d in cuts} == cuts
    before, middle, after = cuts.values()
    assert before == {"estado": "sem_entrega_ate_corte"}
    assert [middle["versao"], after["versao"]] == [1, 2]
    assert middle["sha256"] != after["sha256"]
    for result, event, value in zip([middle, after], events, [v1, v2], strict=True):
        assert result["estado"] == "conteudo_recuperado"
        assert result["id"] == event["id"]
        assert result["sha256"] == event["conteudo"]["sha256"]
        assert (result if key == "encerramento_xml" else result["campos"])[key] == value
        assert "ativo_na_extracao" not in result
    consolidated = evidence["consolidado"]
    assert (consolidated["linhas"], consolidated["versao"]) == (1, 2)
    [match] = consolidated["candidatos"]
    assert match["id"] == after["id"]
    assert match["iguais"] == match["campos"] > 0


def test_sem_original_ou_sem_retificacao_nao_emprega_outra_versao():
    first, second = SAMPLES["1294433"]["eventos"]
    t = datetime.fromisoformat(second["entrega"])
    cutoff = (t + timedelta(milliseconds=1)).isoformat()
    assert pit.as_of([first, second], t.isoformat())["versao"] == 1
    assert pit.as_of([first, second], cutoff)["versao"] == 2
    assert pit.as_of([first], "2026-08-14") == {"estado": "sem_entrega_ate_corte"}
    absent = pit.as_of([{**first, "conteudo": None}, second], "2026-08-20")
    assert absent == dict(estado="versao_historica_ausente", id=first["id"], entrega=first["entrega"])
    assert pit.as_of([first, {**second, "conteudo": None}], cutoff)["estado"] == "versao_historica_ausente"
    assert pit.as_of([first, {**second, "entrega": first["entrega"]}], cutoff)["estado"] == "entrega_ambigua"
    assert pit.as_of([second], cutoff)["estado"] == "cronologia_nao_comprovada"
    with pytest.raises(ValueError, match="fuso"):
        pit.as_of([first], "2026-08-14T15:00:00-03:00")


def test_versoes_repetidas_nao_sao_identificadores_de_entrega():
    tord = SAMPLES["603365"]
    dvff = SAMPLES["758187"]
    _, a, b = tord["eventos"]
    assert a["id"] != b["id"] and a["conteudo"]["sha256"] == b["conteudo"]["sha256"]
    assert a["conteudo"]["versao"] == b["conteudo"]["versao"] == 2
    assert len(tord["consolidado"]["candidatos"]) == 2
    a, b = dvff["eventos"]
    assert a["conteudo"]["versao"] == b["conteudo"]["versao"] == 1
    assert a["conteudo"]["sha256"] != b["conteudo"]["sha256"]
    for sample in (tord, dvff):
        assert pit.as_of(sample["eventos"], "2025-01-01")["estado"] == "cronologia_nao_comprovada"


def test_anexo_exige_hash_cnpj_isin_competencia_e_nome_compativeis(tmp_path):
    record = SAMPLES["202715"]
    event = record["eventos"][0]
    row = dict(record["chave"], ID_Documento=event["id"], Data_Hora_Entrega=event["entrega"],
               Ativo="N", Tipo_Apresentacao="Apresentação")
    assert pit.projection(tmp_path, row, "BRHGLGCTF004")["conteudo"] is None
    # Miniatura sintética isolada dos dados reais, para exercitar parser e guardas.
    xml = b"""<DadosEconomicoFinanceiros><DadosGerais>
       <CNPJFundo>11728688000147</CNPJFundo><CodigoISIN>BRHGLGCTF004</CodigoISIN>
       <Competencia>2/2021</Competencia></DadosGerais>
       <InformeTrimestral><DemonstracoesContabilFinanc><OutrasReceitasDespesas>
       <TaxaAdministracao contabil="-1.20"/><TaxaDesempenho/>
       </OutrasReceitasDespesas></DemonstracoesContabilFinanc>
       <DistrResultadoAcumulado><RendimentosDeclarados>12.3</RendimentosDeclarados>
       </DistrResultadoAcumulado></InformeTrimestral></DadosEconomicoFinanceiros>"""
    name = event["conteudo"]["arquivo"]
    parsed = pit.read_xml(xml, name, row, "BRHGLGCTF004")
    assert parsed["campos"]["Taxa_Desempenho_Contabil"] is None
    assert parsed["campos"]["Rendimentos_Declarados"] == "12.3"
    assert parsed["sha256"] == sha256(xml).hexdigest()
    for before, after in [(b"2/2021", b"3/2021"), (b"117286", b"117287"), (b"HGLG", b"BRCR")]:
        with pytest.raises(ValueError):
            pit.read_xml(xml.replace(before, after), name, row, "BRHGLGCTF004")
    with pytest.raises(ValueError):
        pit.read_xml(xml, name.replace("202715", "202716"), row, "BRHGLGCTF004")
    attachment = tmp_path / name
    attachment.write_bytes(xml)
    pit.import_xml(attachment, tmp_path)
    pit.import_xml(attachment, tmp_path)
    (tmp_path / "202715.xml").write_bytes(xml + b" ")
    with pytest.raises(ValueError, match="hash"):
        pit.projection(tmp_path, row, "BRHGLGCTF004")

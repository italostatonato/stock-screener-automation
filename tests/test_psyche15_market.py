"""As evidências devem mudar junto com os números. Exercita somente amostras sintéticas."""
from copy import deepcopy
import json
import pytest

from src.psyche15 import digest
from src.psyche15_market import calendar, distributions, trading, valid_isin
from tests.test_psyche15 import DAY, inputs


@pytest.fixture
def sample(tmp_path):
    inputs(tmp_path, DAY)
    def read(key):
        return json.loads((tmp_path/f"{key}.json").read_bytes())
    return read("manifesto"), read("acoes")[0], read("fiis")[0]


def refresh(r):
    r["sha256_mercado"] = digest(r["mercado"])
    r["sha256_eventos"] = digest(r["eventos"])
    r["consulta_eventos"].update(sha256=r["sha256_eventos"], quantidade=len(r["eventos"]))


def test_sinal_e_calendario(sample):
    m, _, _ = sample
    calendar(m)
    assert valid_isin("BRICNECTF002") and valid_isin("BRBTSICTF001")
    assert not valid_isin("BRICNECTF001")
    for key, change in [("ultimo_pregao","2025-12-22"), ("sha256_calendario", "0"*64),
                        ("instante",DAY+"T10:00:00"), ("instante","2026-12-27T10:00:00-03:00")]:
        with pytest.raises(ValueError):
            calendar({**m,key:change})
    m["calendario"]["fechamentos"] = m["calendario"]["fechamentos"][-3:]
    m["sha256_calendario"] = digest(m["calendario"])
    with pytest.raises(ValueError):
        calendar(m)


def test_mercado_completo_preco_negocios_identidade_e_janela(sample):
    m, a, f = sample
    ctx = calendar(m)
    for row, cls in ((a, "acoes"), (f, "fiis")):
        trading(row, cls, ctx)
        for edit in ({"negocios":True},{"preco":100},{"liquidez":500000},{"isin":"BRICNECTF001"}):
            with pytest.raises(ValueError):
                trading({**row, **edit}, cls, ctx)
        for field, value in (("consulta","2026-12-23T09:00:00-03:00"), ("moeda","USD"),
                             ("ticker","OUTRO3"), ("sessoes",row["mercado"]["sessoes"][1:])):
            other = deepcopy(row)
            other["mercado"][field] = value
            refresh(other)
            with pytest.raises(ValueError):
                trading(other, cls, ctx)
        row["mercado"]["sessoes"][0].update(negocios=0, financeiro=0, preco=None)
        refresh(row)
        with pytest.raises(ValueError):
            trading(row, cls, ctx)
        row["mercado"]["sessoes"][0]["sem_negocio"] = True
        refresh(row)
        trading(row, cls, ctx)


def test_grupamento_ajusta_quantidade_e_dy_sem_teto(sample):
    m, a, _ = sample
    ctx = calendar(m)
    for factor in (10, 37, 150):
        r = deepcopy(a)
        r["eventos"].append(dict(r["eventos"][0], tipo="grupamento", direito="g1",
                                 antes=factor, depois=1, data_com="2026-12-03"))
        refresh(r)
        with pytest.raises(ValueError):
            distributions(r, "acoes", ctx)
        r.update(fator_acoes=1/factor, tamanho=a["tamanho"]/factor, proventos_12m=.1*factor, dy=.01*factor)
        distributions(r, "acoes", ctx)
        # Direito no fechamento do pregão de referência ainda não alterou a unidade.
        r["eventos"][-1]["data_com"] = m["ultimo_pregao"]
        refresh(r)
        with pytest.raises(ValueError):
            distributions(r, "acoes", ctx)
        r.update(fator_acoes=1, tamanho=a["tamanho"], proventos_12m=.1, dy=.01)
        distributions(r, "acoes", ctx)


def test_parcelas_revisoes_e_exclusoes(sample):
    m, _, f = sample
    ctx = calendar(m)
    e = f["eventos"][0]
    f["eventos"] += [dict(e, tipo="amortizacao", direito="a1", valor_bruto=4.6),
                     dict(e, tipo="extraordinario", direito="extra", valor_bruto=1),
                     dict(e, versao=2, publicacao="2026-12-01T10:10:00-03:00", valor_bruto=.2),
                     dict(e, direito="parcela2", valor_bruto=.3)]
    f.update(proventos_12m=.5, dy=.05)
    refresh(f)
    distributions(f, "fiis", ctx)
    for edit in ({"versao":3},{"tipo":"incerto"},{"captura":"2026-12-28T11:00:00-03:00"},
                 {"data_com":DAY},{"id":"1"*14},{"isin":"BRICNECTF002"},{"status":"desconhecido"}):
        other = deepcopy(f)
        other["eventos"][-1].update(edit)
        refresh(other)
        with pytest.raises(ValueError):
            distributions(other, "fiis", ctx)
    f["eventos"].append(e)
    refresh(f)
    with pytest.raises(ValueError):
        distributions(f, "fiis", ctx)


def test_zero_precisa_de_consulta_pos_fechamento_e_valor_exato(sample):
    m, _, f = sample
    ctx = calendar(m)
    f.update(eventos=[], origem_dy="zero_confirmado", dy=0, proventos_12m=0)
    refresh(f)
    with pytest.raises(ValueError):
        distributions(f, "fiis", ctx)
    f["consulta_eventos"]["zero_verificado"] = True
    distributions(f, "fiis", ctx)
    with pytest.raises(ValueError):
        distributions({**f,"dy":1e-13}, "fiis", ctx)
    f["consulta_eventos"]["consulta"] = "2026-12-23T00:00:00-03:00"
    with pytest.raises(ValueError):
        distributions(f, "fiis", ctx)

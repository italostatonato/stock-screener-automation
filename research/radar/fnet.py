"""Piloto de documentos. Coleta apenas ZIPs/CSVs abertos da CVM, não consulta o FNET."""
import argparse
from hashlib import sha256
import json
import re
from zipfile import ZipFile

import pandas as pd

from research.radar.fiis import CACHE as INFORMES, ROOT, RESULT, report
from src.point_in_time import _atomic_json, download_archive

CACHE = ROOT / ".radar-cache/prov-fnet"
CVM = "https://dados.cvm.gov.br/dados/FI/DOC/"
FILES = [
    "ENTREGA/META/meta_fi_entrega_documento.txt",
    "ENTREGA/DADOS/HIST/fi_entrega_documento_2021.zip",
    "ENTREGA/DADOS/fi_entrega_documento_202607.zip",
    "EVENTUAL/DADOS/eventual_fi_2017.csv",
    "EVENTUAL/DADOS/eventual_fi_2026.csv",
]

# Referências manuais dos avisos citados em FNET.md. Não formam uma série.
# Documento, ticker, ISIN, competência, data-com, pagamento, rendimento, amortização.
CASES = [
    (8636, "MFII11", "BRMFIICTF008", "2017-01", "2017-01-31", "2017-02-14", 1.17, None),
    (8636, "MFII17", "BRMFIIR06M18", "2017-01", "2017-01-31", "2017-02-14", .96, None),
    (20809, "PLRI11", "BRPLRICTF000", "2017-12", "2017-12-28", "2018-01-08", .61, 1.39),
    (40936, "BCFF13", "BRBCFFR23M19", "2019-01", "2019-02-07", "2019-02-14", 1.6492281, None),
    (79055, "SPTW11", "BRSPTWCTF002", "2020-01", "2020-01-31", "2020-02-10", .74, .56),
    (98426, "MXRF11", "BRMXRFCTF008", "2020-05", "2020-05-29", "2020-06-15", .07, None),
    (1272107, "HGLG11", "BRHGLGCTF004", "2026-07", "2026-07-31", "2026-08-14", 1.17, None),
]


def compare(months, case):
    """Cotejo retrospectivo. O horário de publicação do aviso não é presumido."""
    doc, ticker, isin, period, date, payment, income, amort = case
    result = dict(id_fnet=doc, ticker=ticker, periodo=period, data_com=date, pagamento=payment)
    now = pd.Timestamp(period + "-01")
    prev = now - pd.DateOffset(months=1)
    subset = months.loc[months.ISIN.eq(isin) & months.Data_Referencia.isin([prev, now])]
    if len(subset) != 2 or subset.Data_Referencia.nunique() != 2 or subset.CNPJ.nunique() != 1:
        return dict(**result, teste="sem_par_univoco")
    previous, current = subset.sort_values("Data_Referencia").to_dict("records")
    implied = current["DY_CVM"] * previous["VPA"]
    if pd.isna(implied) or previous["VPA"] <= 0 or subset.ambiguo.any():
        return dict(**result, teste="sem_valores_validos")
    result["entrega_informe"] = str(current["Data_Entrega"].date())
    result["versao_informe"] = int(current["Versao"])
    result["erro_reais"] = round(implied - income, 8)
    status = "diverge"
    if abs(implied - income) < .005:
        status = "rendimento_ao_centavo"
    elif amort is not None and abs(implied - income - amort) < .005:
        status = "coincide_com_soma"
    return dict(**result, teste=status)


def deliveries(path):
    rows = []
    with ZipFile(path) as z:
        for member in sorted(z.namelist()):
            if not re.fullmatch(r"fi_entrega_documento_\d{6}\.csv", member):
                continue
            with z.open(member) as stream:
                frame = pd.read_csv(stream, encoding="latin1", sep=";", dtype=str)
            selected = frame.Tipo_Fundo_Classe.isin(["CLASSES - FII", "F.I.I.", "FII"])
            reports = frame.loc[selected & frame.Sistema_Origem.eq("FNET")]
            monthly = reports.loc[reports.Tipo_Documento.eq("INFORM MENSAL")]
            dates = pd.to_datetime(monthly.Data_Hora_Entrega, errors="raise")
            rows.append(dict(arquivo=member, linhas=len(frame), fii_fnet=len(reports),
                             tipos=reports.Tipo_Documento.value_counts().to_dict(),
                             cnpj_mensal=monthly.CNPJ_Fundo_Classe.nunique(),
                             cnpj_mensal_repetido=int(monthly.CNPJ_Fundo_Classe.value_counts().gt(1).sum()),
                             mensal_18h_ou_depois=int(dates.dt.hour.ge(18).sum()),
                             inativos=int(reports.Ativo.eq("N").sum()),
                             reapresentados=int(reports.Tipo_Apresentacao.str.startswith("Reap", na=False).sum()),
                             ids_avisos=int(reports.ID_Documento.isin({str(x[0]) for x in CASES}).sum())))
    if not rows:
        raise ValueError("Nenhum arquivo de entrega mensal")
    return rows


def eventual(path):
    df = pd.read_csv(path, encoding="latin1", sep=";", dtype=str)
    funds = df.loc[df.iloc[:, 0].isin(["FII", "CLASSES - FII", "F.I.I."])]
    return dict(linhas=len(df), fii=len(funds), tipos=funds.TP_DOC.value_counts().to_dict(),
                ids_avisos=int(funds.ID_DOC.isin({str(x[0]) for x in CASES}).sum()),
                id_retificacao_btwr=int(funds.ID_DOC.eq("1245864").sum()))


def match_cash(records, date, pay, kind, value):
    """Classe, evento e pagamento importam, inclusive se o mesmo aviso traz duas parcelas."""
    eligible = [r for r in records if r.get("dataCom") == date and r.get("tipo") == kind
                and (pay is None or r.get("dataPag") == pay)]
    if not eligible:
        return "ausente"
    if len(eligible) != 1:
        return "ambiguo"
    return "igual" if abs(eligible[0]["valor"] - value) <= 1e-8 else "diverge"


def audit_g20(path):
    checks = []
    with ZipFile(path) as archive:
        def asset(ticker):
            files = [n for n in archive.namelist() if n.endswith(f"/dados/proventos/br/{ticker}.json")]
            if len(files) != 1:
                return None
            data = json.loads(archive.read(files[0]))
            if data.get("ticker") != ticker:
                raise ValueError("Ticker não confere")
            return data

        for doc, ticker, isin, _, date, pay, income, amort in CASES:
            obj = asset(ticker)
            row = dict(id_fnet=doc, ticker=ticker, isin_confere=bool(obj and obj.get("isin") == isin))
            if obj and row["isin_confere"]:
                for kind, amount in [("REND", income), ("AMORT", amort)]:
                    if amount is not None:
                        row[kind] = match_cash(obj["proventos"], date, pay, kind, amount)
            checks.append(row)
        revisions = []
        for doc, ticker, cnpj, date, revised, value in [
            (52924, "VRTA11", "11664201000100", "2019-06-28", "2019-07-04", 1.02),
            (1245864, "BTWR11", "20132453000189", "2026-06-30", "2026-07-13", .9659),
        ]:
            obj = asset(ticker)
            if not obj or obj.get("cnpj") != cnpj:
                raise ValueError(f"Identidade não confirmada no ZIP: {ticker}")
            entries = obj["proventos"]
            result = match_cash(entries, date, None, "REND", value)
            hits = [r for r in entries if r.get("dataCom") == date and r["tipo"] == "REND"]
            revisions.append(dict(ticker=ticker, id_fnet=doc, retificacao=revised, data_com=date,
                                  valor_corrigido=result, aprovado=hits[0].get("aprovado") if len(hits) == 1 else None))
        closed = asset("BCFF11")
        if not closed or closed.get("cnpj") != "11026627000138":
            raise ValueError("Não foi possível conferir o CNPJ de BCFF11")
        exit_check = dict(id_caixa=798886, id_fator=802825, eventos=len(closed["eventos"]),
                          caixa=match_cash(closed["proventos"], "2024-12-11",
                                           "2024-12-19", "AMORT", .561018396))
    return dict(publicavel=False, sha256=sha256(path.read_bytes()).hexdigest(),
                avisos=checks, retificacoes=revisions, liquidacao_bcff11=exit_check)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--g20", action="store_true", help="Audita o ZIP local, sem executar código externo.")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    RESULT.mkdir(parents=True, exist_ok=True)
    inputs = []
    for member in FILES:
        path = CACHE / member.split("/")[-1]
        if args.download:
            download_archive(CVM + member, path)
        row = dict(url=CVM + member, bytes=path.stat().st_size, sha256=sha256(path.read_bytes()).hexdigest())
        if path.suffix == ".zip":
            row["entregas"] = deliveries(path)
        elif path.suffix == ".csv":
            row["eventuais"] = eventual(path)
        inputs.append(row)
    years = sorted({int(x[3][:4]) - i for x in CASES for i in [0, 1]})
    monthly = pd.concat([report(INFORMES / f"inf_mensal_fii_{year}.zip", "mensal")
                         for year in years], ignore_index=True)
    summary = dict(natureza="AMOSTRA_DOCUMENTAL_RETROSPECTIVA", publicavel=False,
                   fontes=inputs, cotejo=[compare(monthly, case) for case in CASES])
    _atomic_json(summary, RESULT / "prov_fnet.json")
    print(pd.DataFrame(summary["cotejo"]).to_string(index=False))
    if args.g20:
        audit = audit_g20(ROOT / ".radar-cache/proventos/g20.zip")
        _atomic_json(audit, RESULT / "prov_fnet_g20.json")


if __name__ == "__main__":
    main()

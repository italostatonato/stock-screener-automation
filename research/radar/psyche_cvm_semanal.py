"""Dry run semanal dos insumos contábeis CVM. Sem escrita de bases ou de rankings."""
from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from time import sleep
from zipfile import ZipFile
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import requests

from src.raw_archive import RawArchive
from . import acoes as a, fiis as f, psyche_acoes as stocks, psyche_fiis as funds

ROOT = Path(__file__).resolve().parents[2]
RECIPIENT = ROOT / "config-data/raw-archive-recipient.pem"
GROUP_BYTES = 64 * 2**20  # Reserva 1 MiB para metadados, ZIP e envelope.
MAX_CMS = 65 * 2**20


def periods(day):
    """Competências civis exigíveis até a véspera. Não infere expediente nem pregão."""
    end = pd.Timestamp(day - timedelta(days=1))
    month = pd.offsets.MonthEnd().rollback(end - timedelta(days=15))
    q = pd.date_range(end=end, periods=6, freq=pd.offsets.QuarterEnd())
    quarters = [d for d in q if d + timedelta(days=45) <= end][-4:]
    stock = max(d for d in q if d + (pd.offsets.MonthEnd(3) if d.month == 12
                                     else timedelta(days=45)) <= end)
    return stock, month, quarters


def source(kind, key):
    if kind in ("itr", "dfp", "fca", "ipe"):
        return f"{a.BASE}/{kind.upper()}/DADOS/{kind}_cia_aberta_{int(key)}.zip"
    if kind in ("mensal", "trimestral"):
        return f"{f.URL}FII/DOC/INF_{kind.upper()}/DADOS/inf_{kind}_fii_{int(key)}.zip"
    if kind == "entrega":
        return f"{f.URL}FI/DOC/ENTREGA/DADOS/fi_entrega_documento_{int(key)}.zip"
    raise ValueError("Fonte fora da lista CVM")


def fetch(kind, key, day, logs):
    """URLs fechadas, sem redirecionamentos, autenticação, extração ou cache."""
    url = source(kind, key)
    log = {"url": url, "zip_validado": False}
    logs.append(log)
    with requests.get(url, stream=True, timeout=(10, 90), allow_redirects=False) as response:
        log["http"] = response.status_code
        if response.status_code == 404 and (kind, key) == ("fca", day.year):
            log.update(lacuna="fca_corrente_http_404", ano=key, coleta_utc=datetime.now(timezone.utc).isoformat())
            return None
        if response.status_code != 200:
            raise ValueError("Resposta HTTP inesperada")
        buf = BytesIO()
        for block in response.iter_content(2**18):
            if buf.tell() + len(block) > 64 * 2**20:
                raise ValueError("Tamanho de download inesperado")
            buf.write(block)
        modified = response.headers.get("Last-Modified")
        log.update(bytes=buf.tell(), sha256=sha256(buf.getbuffer()).hexdigest(), modificado=modified,
                   coleta_utc=datetime.now(timezone.utc).isoformat())
        if modified:
            log["idade_zip_dias_utc"] = (day - parsedate_to_datetime(modified).date()).days
    with ZipFile(buf) as z:
        if (not z.namelist() or len(z.namelist()) != len(set(z.namelist()))
                or sum(m.file_size for m in z.infolist()) > 1200 * 2**20 or z.testzip()):
            raise ValueError("ZIP fora dos limites, repetido ou com falha de CRC")
    log["zip_validado"] = True
    buf.seek(0)
    return buf


def timings(refs, deliveries, day):
    """Recebimento é a data informada, distinta da coleta e do HTTP Last-Modified."""
    end = pd.Timestamp(day)
    valid = deliveries.ge(refs) & deliveries.lt(end)
    latest = deliveries[valid].max()
    return dict(linhas=len(refs), entregas_validas=int(valid.sum()),
                entregas_ultimos_sete_dias=int((valid & deliveries.ge(end - timedelta(days=7))).sum()),
                em_d_ou_depois=int(deliveries.ge(end).sum()),
                sem_data_ou_antecipadas=int((~valid & ~deliveries.ge(end)).sum()),
                ultima_entrega=None if pd.isna(latest) else str(latest.date()),
                dias_ate_corte=None if pd.isna(latest) else (end - latest).days,
                mediana_dias_entrega=None if not valid.any() else float(
                    (deliveries[valid] - refs[valid]).dt.days.median()))


def stock_data(kind, year, day, load):
    raw = load(kind, year)
    if raw is None and (kind, year) == ("fca", day.year):
        return None, dict(http=404, lacuna="fca_corrente_http_404")
    with ZipFile(raw) as z:
        idx = a.read_table(z, kind, year)
        idx["VERSAO"] = pd.to_numeric(idx.VERSAO)
        if (idx.empty or idx.ID_DOC.duplicated().any() or not idx.CATEG_DOC.eq(kind.upper()).all()
                or not idx.DT_REFER.str.startswith(f"{year}-").all()
                or idx[a.FCA_JOIN].isna().any().any()):
            raise ValueError("Índice CVM de companhias inconsistente")
        dates = timings(pd.to_datetime(idx.DT_REFER), pd.to_datetime(idx.DT_RECEB), day)
        if kind == "fca":
            assets = a.fca_assets(z, year)
            detail = a.read_table(z, kind, year, "geral", usecols=[
                "CNPJ_Companhia", "Data_Referencia", "Versao", "ID_Documento", "Setor_Atividade",
            ]).rename(columns=dict(CNPJ_Companhia=a.CNPJ, Data_Referencia="DT_REFER",
                                   Versao="VERSAO", ID_Documento="ID_DOC"))
            detail["VERSAO"] = pd.to_numeric(detail.VERSAO)
            data = idx, assets, detail
        else:
            data, capital = a.financials(z, kind, year, idx)
            if not capital or not data.Escopo.notna().any():
                raise ValueError("Conteúdo ou composição do capital ausente")
            dates["sem_conteudo"] = int(data.Escopo.isna().sum())
            data = data.loc[data.DT_RECEB.ge(data.DT_REFER) & data.DT_RECEB.lt(str(day))]
        return data, dates


def stock_factors(data):
    invested = data.Ativo - data.Fornecedores - data.Caixa - data.Aplicacoes
    return pd.DataFrame(dict(qualidade=data.EBIT / invested.where(invested.gt(0)),
                             solidez=data.DividaLiquida / data.PL.where(data.PL.gt(0))))


def stock_panel(day, scope, data, partial):
    """Conserva ON e PN, inclusive códigos sem protocolo no período exigível."""
    x = scope.merge(data, on=a.CNPJ, how="left", validate="m:1")
    panel = stock_factors(x)
    panel = panel.assign(data=str(day), id=x[a.CNPJ].str.replace(r"\D", "", regex=True),
                         ticker=x["Ação"], isin=None, tipo=x.Valor_Mobiliario, setor=x.Setor_Atividade,
                         valor=np.nan, dy=np.nan, parcial=partial, protocolo=x.ID_DOC,
                         referencia=x.DT_REFER, entrega=x.DT_RECEB, versao=x.VERSAO.astype("Int64"),
                         escopo=x.Escopo, ebit=x.EBIT, dl=x.DividaLiquida, pl=x.PL,
                         capital_investido=x.Ativo - x.Fornecedores - x.Caixa - x.Aplicacoes,
                         acoes_declaradas=x.Acoes)
    for prefix in ("FCA", "DFP"):
        for col, label in (("ID_DOC", "protocolo"), ("DT_REFER", "referencia"),
                           ("DT_RECEB", "entrega"), ("VERSAO", "versao")):
            panel[f"{prefix.lower()}_{label}"] = x[f"{prefix}_{col}"]
    return panel


def stock_audit(day, load, *, panels=None):
    required, _, _ = periods(day)
    deliveries, forms = {}, []
    for year in (day.year - 1, day.year):
        parts, deliveries[f"fca_{year}"] = stock_data("fca", year, day, load)
        if parts is not None:
            forms.append(parts)
    partial = len(forms) == 1
    idx, assets, sectors = (pd.concat(chunk, ignore_index=True) for chunk in zip(*forms))
    fca = a.fca_asof(idx, assets, str(day))
    previous = required.year if required.month == 12 else required.year - 1
    dfp, deliveries[f"dfp_{previous}"] = stock_data("dfp", previous, day, load)
    if required.month == 12:
        itr = dfp.iloc[:0]
    else:
        itr, deliveries[f"itr_{required.year}"] = stock_data("itr", required.year, day, load)
    # Somente a competência exigível, sem emendar uma ITR mais antiga por falta da nova.
    data = a.ttm(dfp, itr.loc[itr.DT_REFER.eq(str(required.date()))], str(day))
    data = data.loc[data.DT_REFER.eq(str(required.date()))]
    lookup = {col: "FCA_" + col for col in a.FCA_JOIN if col != a.CNPJ}
    fca = fca.merge(sectors.drop_duplicates(a.FCA_JOIN, keep=False).rename(columns=lookup),
                    on=[a.CNPJ, *lookup.values()], how="left", validate="m:1")
    scope = fca.loc[fca.Valor_Mobiliario.isin(["Ações Ordinárias", "Ações Preferenciais"])
                    & fca.Setor_Atividade.notna() & ~fca.Setor_Atividade.str.contains(stocks.FINANCE, na=False)]
    issuers = scope.drop_duplicates(a.CNPJ)
    x = issuers.merge(data, on=a.CNPJ, validate="1:1")
    factors = stock_factors(x)
    ready = np.isfinite(factors).all(axis=1)
    if not ready.any():
        raise ValueError("Nenhum emissor com conteúdo contábil utilizável")
    if panels is not None:
        panels["acoes"] = stock_panel(day, scope, data, partial)
    return dict(competencia=str(required.date()), arquivos=deliveries, codigos_fca=len(fca),
                parcial=partial, lacunas=["fca_corrente_http_404"] if partial else [],
                anos_fca_utilizados=[day.year - 1] if partial else [day.year - 1, day.year],
                emissores_fca=fca[a.CNPJ].nunique(), emissores_on_pn_nao_financeiros=len(issuers),
                sem_protocolo_exigivel=len(issuers) - len(x), com_protocolo=len(x),
                sem_conteudo=int(x.Escopo.isna().sum()), versao_maior_que_um=int(x.VERSAO.gt(1).sum()),
                ultima_entrega=str(x.DT_RECEB.max()), ebit_12m=int(np.isfinite(x.EBIT).sum()),
                quantidade_sem_escala=int(x.Acoes.gt(0).sum()), **coverage(factors))


def coverage(factors):
    valid = np.isfinite(factors)
    return dict(qualidade=int(valid.qualidade.sum()), solidez=int(valid.solidez.sum()),
                ambos=int(valid.all(axis=1).sum()), valor=0, dy=0, quatro_fatores=0)


def statement(kind, year, load):
    buf = load(kind, year)
    quarterly = kind == "trimestral"
    fields = ["Data_Encerramento_Trimestre"] if quarterly else ["Nome_Fundo_Classe"]
    general = f.read_part(buf, "_geral_", funds.MONTH + fields)
    cols = funds.LINES if quarterly else ["Valor_Ativo", f.EQUITY, "VPA"]
    if quarterly:
        detail = f.read_part(buf, "_resultado_contabil_financeiro_",
                             f.KEY + [c + "_Financeiro" for c in cols])
        detail = detail.rename(columns=lambda c: c.removesuffix("_Financeiro"))
    else:
        detail = f.read_part(buf, "_complemento_", f.KEY + cols)
    data = f.normalize(f.join_report(general, detail), cols)
    if data.empty or not data.Data_Referencia.dt.year.eq(year).all() or data[f.KEY].isna().any().any():
        raise ValueError("Competência ou identificação inválida no informe")
    data["Versao"] = pd.to_numeric(data.Versao)
    data["fim"] = data.Data_Referencia + pd.offsets.MonthEnd(0)
    if quarterly:
        data["caixa"], data["direto"] = funds.cash(data)
        data["civil"] = (data.Data_Referencia.dt.is_quarter_end &
                         data.Data_Referencia.eq(pd.to_datetime(data.Data_Encerramento_Trimestre)))
        data.loc[~data.civil, "caixa"] = np.nan
    return data


def receipts(month, day, load):
    """Protocolos e horas pertencem à base de entregas da CVM. Não acessa anexos."""
    key = month.strftime("%Y%m")
    with ZipFile(load("entrega", key)) as z:
        name = f"fi_entrega_documento_{key}.csv"
        if z.getinfo(name).file_size > 100_000_000:
            raise ValueError("Partição de entrega inesperada")
        with z.open(name) as raw:
            data = pd.read_csv(raw, sep=";", encoding="latin1", dtype=str, keep_default_na=False,
                               usecols=["Tipo_Fundo_Classe", "CNPJ_Fundo_Classe", "ID_Subclasse",
                                        "Tipo_Documento", "ID_Documento", "Data_Fim_Competencia",
                                        "Data_Hora_Entrega", "Ativo", "Sistema_Origem"])
    x = data.loc[data.Tipo_Fundo_Classe.isin(["CLASSES - FII", "F.I.I.", "FII"])
                 & data.Sistema_Origem.eq("FNET") & data.Tipo_Documento.isin(["INFORM MENSAL", "INFO TRIM FII"])]
    x = x.copy()
    if (x.empty or x.ID_Documento.duplicated().any() or not x.ID_Documento.str.fullmatch(r"\d+").all()
            or not x.CNPJ_Fundo_Classe.str.fullmatch(r"\d{1,14}").all()
            or not x.Ativo.isin(["S", "N"]).all()):
        raise ValueError("Entrega inválida")
    x["cnpj"] = x.CNPJ_Fundo_Classe.str.zfill(14)
    x["hora"] = pd.to_datetime(x.Data_Hora_Entrega, format="%Y-%m-%d %H:%M:%S.%f")
    return x.loc[x.hora.lt(pd.Timestamp(day)) & x.Data_Fim_Competencia.eq(str(month.date()))]


def receipt_match(rows, receipt, quarterly):
    """Correspondência conservadora por data. O ordinal da versão vem do informe."""
    kind = "INFO TRIM FII" if quarterly else "INFORM MENSAL"
    r = receipt.loc[receipt.Tipo_Documento.eq(kind)].sort_values("hora").copy()
    if r.empty:
        raise ValueError("Sem protocolos do tipo e competência exigidos")
    r["ativa"] = r.Ativo.eq("S")
    group = r.groupby("cnpj")
    r["dia"] = r.hora.dt.normalize()
    valid = (group.Tipo_Fundo_Classe.transform("nunique").eq(1) & group.ID_Subclasse.transform("max").eq("")
             & r.ativa & group.ativa.transform("sum").eq(1)
             & ~r.duplicated(["cnpj", "dia"], keep=False) & ~r.duplicated("cnpj", keep="last"))
    by_id = r.loc[valid].set_index("cnpj")
    key = rows.CNPJ.str.replace(r"\D", "", regex=True)
    matched = key.map(by_id.dia).eq(rows.Data_Entrega)
    # Os IDs só acompanham cruzamentos inequívocos. Não inferir ID da versão.
    ids = key.map(by_id.ID_Documento).where(matched) if "ID_Documento" in by_id else None
    return matched, ids


def confirm(rows, receipt, quarterly):
    return receipt_match(rows, receipt, quarterly)[0]


def select(data, day, period, receipt, quarterly=False):
    frame = data.loc[data.fim.eq(period)]
    meta = timings(frame.fim, frame.Data_Entrega, day)
    frame = frame.loc[frame.Data_Entrega.ge(frame.fim) & frame.Data_Entrega.lt(pd.Timestamp(day))]
    latest = frame.sort_values(["Data_Entrega", "Versao"]).drop_duplicates("CNPJ", keep="last").copy()
    if latest.empty:
        raise ValueError("Competência exigível ausente")
    latest["confirmado"], latest["protocolo"] = receipt_match(latest, receipt, quarterly)
    if not latest.confirmado.any():
        raise ValueError("Nenhum protocolo conciliado")
    meta.update(cnpjs=len(latest), ambiguos=int(latest.ambiguo.sum()), sem_isin=int(latest.ISIN.isna().sum()),
                versao_maior_que_um=int(latest.Versao.gt(1).sum()), com_protocolo=int(latest.confirmado.sum()))
    if quarterly:
        meta.update(fim_nao_civil=int((~latest.civil).sum()), caixa=int(latest.caixa.notna().sum()))
    return latest.loc[~latest.ambiguo & latest.ISIN.notna()].copy(), meta


def fund_factors(monthly, quarters):
    z = pd.concat(quarters, ignore_index=True)
    dates = sorted(z.fim.unique())
    if (len(dates) != 4 or not pd.date_range(dates[0], periods=4, freq=pd.offsets.QuarterEnd()).equals(
            pd.DatetimeIndex(dates)) or z.duplicated(["CNPJ", "fim"]).any() or monthly.CNPJ.duplicated().any()):
        raise ValueError("Fundo repetido ou sequência trimestral inválida")
    hist = z.groupby(["CNPJ", "ISIN"])
    x = monthly.set_index(["CNPJ", "ISIN"])
    x["caixa"] = hist.caixa.sum(min_count=4)
    x["protocolos"] = hist.confirmado.sum().eq(4) & x.confirmado
    pl = x[f.EQUITY].where(x[f.EQUITY].gt(0))
    asset = x.Valor_Ativo.where(x.Valor_Ativo.ge(pl))
    x["qualidade"] = x.caixa / pl
    x["solidez"] = (asset - pl) / asset
    return x


def fund_panel(day, x, quarters):
    """Metadados trimestrais t1 a t4 do mais antigo ao mais recente."""
    panel = pd.DataFrame(index=x.index)
    panel = panel.assign(data=str(day), id=x.index.get_level_values("CNPJ").str.replace(r"\D", "", regex=True),
                         isin=x.index.get_level_values("ISIN"), ticker=None, nome=x.Nome_Fundo_Classe,
                         referencia=x.fim.dt.strftime("%Y-%m-%d"), entrega=x.Data_Entrega.dt.strftime("%Y-%m-%d"),
                         versao=x.Versao, protocolo=x.protocolo, protocolos_confirmados=x.protocolos,
                         pl=x[f.EQUITY], tamanho=x[f.EQUITY], ativo=x.Valor_Ativo, vpa=x.VPA,
                         caixa_4t=x.caixa, qualidade=x.qualidade, solidez=x.solidez, valor=np.nan, dy=np.nan)
    for i, part in enumerate(quarters, 1):
        q = part.set_index(["CNPJ", "ISIN"]).reindex(x.index)
        panel[f"referencia_t{i}"] = q.fim.dt.strftime("%Y-%m-%d")
        panel[f"entrega_t{i}"] = q.Data_Entrega.dt.strftime("%Y-%m-%d")
        panel[f"versao_t{i}"] = q.Versao.astype("Int64")
        panel[f"protocolo_t{i}"] = q.protocolo
        panel[f"caixa_t{i}"] = q.caixa
    return panel.reset_index(drop=True)


def fund_audit(day, load, *, panels=None):
    _, month, quarters = periods(day)
    monthly = statement("mensal", month.year, load)
    reports = {y: statement("trimestral", y, load) for y in sorted({q.year for q in quarters})}
    ids = {d: receipts(d, day, load) for d in sorted(set([month, *quarters]))}
    rows, info = select(monthly, day, month, ids[month])
    excluded = rows.Nome_Fundo_Classe.str.contains("FIAGRO|CADEIAS PRODUTIVAS", case=False, na=False)
    repeated = rows.ISIN.duplicated(keep=False)
    common = rows[~excluded & rows.Nome_Fundo_Classe.notna() & ~repeated]
    details, hist = {}, []
    for q in quarters:
        part, details[str(q.date())] = select(reports[q.year], day, q, ids[q], True)
        hist.append(part)
    x = fund_factors(common, hist)
    factors = x[["qualidade", "solidez"]]
    both = np.isfinite(factors).all(axis=1)
    if not both.any():
        raise ValueError("Nenhum fundo com conteúdo contábil utilizável")
    if panels is not None:
        panels["fiis"] = fund_panel(day, x, hist)
    return dict(competencia=str(month.date()), mensal=info, trimestres=details,
                fiagro_explicito=int(excluded.sum()), isin_duplicado=int(repeated.sum()),
                sem_nome=int(rows.Nome_Fundo_Classe.isna().sum()), universo_identificado=len(x),
                vpa_positivo=int(x.VPA.gt(0).sum()), com_protocolo_5_informes=int((both & x.protocolos).sum()),
                **coverage(factors))


def plan(asset, day):
    required, month, quarters = periods(day)
    if asset == "acoes":
        yield "fca", day.year - 1
        yield "fca", day.year
        yield "dfp", required.year if required.month == 12 else required.year - 1
        if required.month != 12:
            yield "itr", required.year
    elif asset == "fiis":
        yield "mensal", month.year
        for year in sorted({q.year for q in quarters}):
            yield "trimestral", year
        for d in sorted({month, *quarters}):
            yield "entrega", d.strftime("%Y%m")
    else:
        raise ValueError("Classe CVM inválida")


def private_root(path):
    root = Path(path).resolve()
    if root == root.parent or root.is_relative_to(ROOT) or ROOT.is_relative_to(root):
        raise ValueError("Indique pasta privada externa ao checkout")
    original = os.environ.get("SCREENER_RAW_ARCHIVE_DIR")
    if original:
        other = Path(original).resolve()
        if root.is_relative_to(other) or other.is_relative_to(root):
            raise ValueError("Separe o destino da coleta original")
    return root


def save_group(archive, manifest, bundles):
    """Um CMS independente por lote de ZIPs integrais, publicado localmente sem sobrescrita."""
    index = bundles.setdefault("fiis", dict(entradas=0, bytes=0, arquivos={}))
    ordinal = len(index["arquivos"]) + 1
    name = "fiis.zip.cms" if ordinal == 1 else f"fiis-{ordinal:02d}.zip.cms"
    target = archive.target
    target.mkdir(parents=True, exist_ok=True)
    # RawArchive usa nome fixo. Preparar no mesmo volume com a mesma identificação da execução.
    with TemporaryDirectory(dir=target) as temp:
        archive.target = Path(temp) / target.name
        try:
            output = archive.save("fiis", "cvm-dados-abertos", pd.DataFrame(manifest),
                                  required_input=manifest[0]["membro"])
        finally:
            archive.target = target
        size = output.stat().st_size
        if not 0 < size <= MAX_CMS:
            raise ValueError("Lote CMS fora do limite")
        checksum = sha256(output.read_bytes()).hexdigest()
        os.link(output, target / name)
    index["arquivos"][name] = dict(entradas=len(manifest), bytes=size, sha256=checksum)
    index["entradas"] += len(manifest)
    index["bytes"] += size
    manifest.clear()


def capture(asset, day, root, load, logs, bundles, *, panels=None):
    """Criptografa antes da leitura dos CSVs, sem gravar ZIP em claro."""
    archive = RawArchive(str(private_root(root)), str(RECIPIENT), str(day))
    inputs, manifest = {}, []
    grouped = asset == "fiis" and panels is not None
    for kind, key in plan(asset, day):
        try:
            buf = load(kind, key)
            meta = logs[-1]
            if (buf is None and (kind, key) == ("fca", day.year) and meta.get("http") == 404
                    and meta["url"] == source(kind, key)):
                inputs[kind, key] = None
                continue
            data = buf.getvalue()
            if (meta["url"] != source(kind, key) or not meta["zip_validado"]
                    or meta["sha256"] != sha256(data).hexdigest() or meta["bytes"] != len(data)):
                raise ValueError("Divergência de origem ou hash antes da captura")
        except Exception:
            if grouped and manifest:
                save_group(archive, manifest, bundles)
            raise
        if grouped and manifest and sum(m["bytes"] for m in manifest) + len(data) > GROUP_BYTES:
            save_group(archive, manifest, bundles)
        # RawArchive admite hífen, sem sublinhado. Manter grafia original no manifesto.
        name = meta["url"].rsplit("/", 1)[1]
        item = name.replace("_", "-")
        archive.capture(item, data)
        inputs[kind, key] = data
        manifest.append(dict(nome_original=name, membro=item, **meta))
    if grouped:
        save_group(archive, manifest, bundles)
    else:
        output = archive.save(asset, "cvm-dados-abertos", pd.DataFrame(manifest),
                              required_input=manifest[0]["membro"])
        bundles[asset] = dict(entradas=len(manifest), bytes=output.stat().st_size,
                              sha256=sha256(output.read_bytes()).hexdigest())
    return lambda kind, key: None if inputs[kind, key] is None else BytesIO(inputs[kind, key])


def audit(day, archive_root=None, *, panels=None):
    """Painéis opcionais ficam no dicionário privado em memória, fora do relatório."""
    if panels is not None:
        if not isinstance(panels, dict):
            raise TypeError("Painéis exigem um dicionário privado")
        for name in ("acoes", "fiis"):
            panels.pop(name, None)
    logs, classes, bundles = [], {}, {}

    def load(kind, key):
        if logs:
            sleep(.6)
        return fetch(kind, key, day, logs)

    for name, run in [("acoes", stock_audit), ("fiis", fund_audit)]:
        try:
            reader = capture(name, day, archive_root, load, logs, bundles, panels=panels) if archive_root else load
            options = {} if panels is None else {"panels": panels}
            classes[name] = dict(ok=True, **run(day, reader, **options))
        except Exception as exc:
            # A falha de uma classe não apaga o diagnóstico da outra. Não imprimir bruto.
            classes[name] = {"ok": False, "erro": type(exc).__name__}
    gaps = [log["lacuna"] for log in logs if "lacuna" in log]
    return dict(data=str(day), dry_run=True, completo=not gaps and all(c["ok"] for c in classes.values()),
                lacunas=gaps,
                publicavel=False, point_in_time=False, calendario="vespera_civil", classes=classes,
                faltam=["preco", "liquidez", "eventos_e_ajustes", "escala_acoes", "calendario", "versoes_originais"],
                downloads=logs, arquivos_cms=bundles)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", required=True, action="store_true")
    parser.add_argument("--data", type=date.fromisoformat)
    parser.add_argument("--arquivo", type=private_root, metavar="PATH",
                        help="Destino externo para os ZIPs criptografados por classe")
    args = parser.parse_args()
    today = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    if args.data and args.data > today:
        parser.error("Corte futuro")
    result = audit(args.data or today, args.arquivo)
    print(json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as out:
            out.write(f"\n### CVM • {result['data']} • diagnóstico sem publicação\n\n")
            for label, info in result["classes"].items():
                line = (f"{info['ambos']} com qualidade e solidez na competência {info['competencia']}. "
                        "Valor e DY pendentes." if info["ok"] else "Falha de coleta ou validação.")
                out.write(f"- {label} — {line}\n")
    return 0 if result["completo"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

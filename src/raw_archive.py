"""Archive provider inputs before investing rules run. Only encrypted bytes leave the job."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile


class RawArchive:
    def __init__(self, root: str, recipient: str, date: str):
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
            raise ValueError("Data de arquivo bruto inválida.")
        self.recipient = Path(recipient)
        if not self.recipient.is_file():
            raise RuntimeError("Certificado do arquivo bruto não foi encontrado.")
        run_id = os.getenv("GITHUB_RUN_ID", "")
        attempt = os.getenv("GITHUB_RUN_ATTEMPT", "")
        name = f"{run_id}-{attempt}" if run_id.isdecimal() and attempt.isdecimal() else uuid4().hex
        self.target = Path(root) / date / name
        self.date = date
        self.pending: dict[str, tuple[bytes, str]] = {}

    def capture(self, name: str, body: bytes):
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]+", name) or name in self.pending or not body:
            raise ValueError("Entrada bruta inválida ou duplicada.")
        self.pending[name] = (body, datetime.now(timezone.utc).isoformat())

    def save(self, asset: str, source: str, frame, *, required_input: str | None = None):
        if asset not in {"acoes", "fiis"} or frame.empty:
            raise ValueError("Fonte vazia ou tipo de ativo inválido.")
        if required_input and required_input not in self.pending:
            raise RuntimeError(f"Arquivo original de {source} não foi capturado.")
        # Split preserves column order and repeated original headers. No pickle.
        self.capture("entrada-sem-score.json", frame.to_json(
            orient="split", force_ascii=False, double_precision=15,
            date_format="iso",
        ).encode("utf-8"))
        return self._seal(asset, source, len(frame))

    def save_sgs12(self, body: bytes, provenance: dict):
        """Dedicated directory. The pair of equity/fund inputs is never modified."""
        if self.pending or not body or sha256(body).hexdigest() != provenance.get("sha256"):
            raise ValueError("Resposta SGS 12 sem integridade")
        self.capture("sgs12.json", body)
        self.capture("consulta.json", json.dumps(provenance, ensure_ascii=False).encode())
        return self._seal("sgs12", "BCB SGS 12", len(json.loads(body)))

    def _seal(self, asset, source, count):
        metadata = {
            "schema": 1, "data_referencia": self.date, "tipo": asset,
            "fonte": source, "execucao": self.target.name,
            "commit": os.getenv("SCREENER_SOURCE_SHA") or os.getenv("GITHUB_SHA") or None,
            "config_sha256": sha256(Path("config.yaml").read_bytes()).hexdigest(),
            "linhas_entrada": count,
            "arquivos": [
                {"nome": name, "sha256": sha256(data).hexdigest(), "bytes": len(data),
                 "capturado_em_utc": when}
                for name, (data, when) in self.pending.items()
            ],
        }
        bundle = BytesIO()
        with ZipFile(bundle, "w", compression=ZIP_DEFLATED) as z:
            for name, (data, _) in self.pending.items():
                z.writestr(name, data)
            z.writestr("manifesto.json", json.dumps(metadata, ensure_ascii=False, indent=2))
        encrypted = subprocess.run(
            ["openssl", "cms", "-encrypt", "-binary", "-aes-256-gcm",
             "-outform", "DER", str(self.recipient)],
            input=bundle.getvalue(), check=True, capture_output=True,
        ).stdout
        if not encrypted:
            raise RuntimeError("A criptografia não produziu um arquivo.")
        self.target.mkdir(parents=True, exist_ok=True)
        destination = self.target / f"{asset}.zip.cms"
        with destination.open("xb") as f:
            f.write(encrypted)
        self.pending.clear()
        return destination


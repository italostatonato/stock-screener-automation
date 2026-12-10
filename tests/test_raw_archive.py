import hashlib
import io
import json
import shutil
import subprocess
import zipfile

import pandas as pd
import pytest
from src.raw_archive import RawArchive


@pytest.fixture
def keys(tmp_path):
    if not shutil.which("openssl"):
        pytest.skip("OpenSSL is required for the archive integration test")
    key, cert = tmp_path / "key.pem", tmp_path / "cert.pem"
    subprocess.run([
        "openssl", "req", "-new", "-x509", "-newkey", "rsa:2048", "-nodes",
        "-subj", "/CN=Test only", "-days", "1", "-keyout", str(key), "-out", str(cert),
    ], check=True, capture_output=True)
    return key, cert


def test_archive_original_response_and_unfiltered_rows(keys, tmp_path, monkeypatch):
    key, cert = keys
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    monkeypatch.setenv("GITHUB_SHA", "test-sha")
    archive = RawArchive(str(tmp_path), str(cert), "2026-12-14")
    evidence = b"<table><tr>synthetic-provider-evidence</tr></table>"
    frame = pd.DataFrame({"Acao": ["ABCD3", "WXYZ4"], "DY": [0.02, None]})
    archive.capture("fundamentus-original.html", evidence)
    path = archive.save("acoes", "fundamentus", frame, required_input="fundamentus-original.html")
    assert path.relative_to(tmp_path).as_posix() == "2026-12-14/123-2/acoes.zip.cms"
    assert b"synthetic-provider" not in path.read_bytes()
    restored = subprocess.run([
        "openssl", "cms", "-decrypt", "-binary", "-inform", "DER",
        "-inkey", str(key), "-in", str(path),
    ], check=True, capture_output=True).stdout
    with zipfile.ZipFile(io.BytesIO(restored)) as z:
        manifest = json.loads(z.read("manifesto.json"))
        assert manifest["commit"] == "test-sha" and manifest["linhas_entrada"] == 2
        assert z.read("fundamentus-original.html") == evidence
        assert json.loads(z.read("entrada-sem-score.json"))["data"] == [["ABCD3", .02], ["WXYZ4", None]]
        for f in manifest["arquivos"]:
            assert hashlib.sha256(z.read(f["nome"])).hexdigest() == f["sha256"]
    assert not archive.pending
    archive.capture("fundsexplorer-tabela.json", b'{"headers":["raw"],"rows":[["x"]]}')
    assert archive.save("fiis", "fundsexplorer", frame, required_input="fundsexplorer-tabela.json").exists()
    archive.capture("fundamentus-original.html", evidence)
    with pytest.raises(FileExistsError):
        archive.save("acoes", "fundamentus", frame, required_input="fundamentus-original.html")


def test_archive_requires_provider_payload(keys, tmp_path):
    _, cert = keys
    archive = RawArchive(str(tmp_path), str(cert), "2026-12-14")
    with pytest.raises(RuntimeError, match="não foi capturado"):
        archive.save("acoes", "fundamentus", pd.DataFrame({"Ação": ["ABCD3"]}),
                     required_input="fundamentus-original.html")


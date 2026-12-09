"""Unit tests for the geoai CLI (offline, with mocked HTTP)."""

import json
from unittest.mock import MagicMock, patch

from geoai.cli import main


def test_cli_audit_local_file_json(tmp_path, capsys):
    sample = tmp_path / "article.md"
    sample.write_text(
        "FastAPI and PostgreSQL pgvector power deterministic RAG retrieval at 12ms p95 latency. "
        "Benchmarks from KDD 2024 confirm higher citation rates for structured factual blocks.",
        encoding="utf-8",
    )

    exit_code = main(["audit", str(sample), "--query", "pgvector RAG", "--json"])
    assert exit_code == 0

    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert data["metricas"]["geo_score"] > 0
    assert data["source_metadata"]["file"] == str(sample)


def test_cli_audit_url_with_mocked_http(capsys):
    html_bytes = (
        b"<html><head><title>Nexora GEO</title>"
        b'<meta name="description" content="Deterministic GEO Engine">'
        b"<script>var secret = 1;</script></head>"
        b"<body><h1>Nexora GEO Engine</h1>"
        b"<p>Nexora GEO Engine audits 100% of RAG chunks in 10ms using KDD 2024 metrics.</p>"
        b"</body></html>"
    )
    mock_resp = MagicMock()
    mock_resp.read.return_value = html_bytes
    mock_resp.headers.get_content_charset.return_value = "utf-8"
    mock_resp.__enter__.return_value = mock_resp
    mock_resp.__exit__.return_value = False

    with patch("geoai.cli.urllib.request.urlopen", return_value=mock_resp) as mock_open:
        exit_code = main(["audit", "https://example.com/geo", "--json"])

    assert exit_code == 0
    mock_open.assert_called_once()
    data = json.loads(capsys.readouterr().out)
    assert data["source_metadata"]["url"] == "https://example.com/geo"
    assert data["source_metadata"]["title"] == "Nexora GEO"
    assert data["source_metadata"]["meta_description"] == "Deterministic GEO Engine"
    assert "secret" not in data["texto_resumo"]


def test_cli_generate_prompt_inline_text(capsys):
    exit_code = main([
        "generate-prompt",
        "--text",
        "Our product is great and helps teams collaborate faster every day.",
        "--query",
        "team collaboration software",
    ])
    assert exit_code == 0
    out = capsys.readouterr().out
    assert len(out.strip()) > 50


def test_cli_missing_file_returns_nonzero(capsys):
    exit_code = main(["audit", "nonexistent_file_12345.txt"])
    assert exit_code == 1
    assert "Error loading input" in capsys.readouterr().err

"""Unit tests for the GEO audit engine and prompt generator."""

from geoai.auditor import BENCHMARK, analisar_texto


def test_analisar_texto_empty_returns_error():
    res = analisar_texto("   ")
    assert "erro" in res


def test_analisar_texto_returns_full_report_and_prompt():
    text = (
        "GEO Audit Engine computes deterministic PAWC scores with 100% reproducibility. "
        "Aggarwal et al. (KDD 2024) demonstrated up to 40% visibility gains in generative search. "
        "FastAPI serves JSON diagnostics in under 15ms without external LLM calls."
    )
    res = analisar_texto(text, query_alvo="deterministic GEO audit")

    assert "erro" not in res
    assert res["numero_versao"] == 1
    assert res["delta_vs_anterior"] is None
    assert res["metricas"]["geo_score"] > 0
    assert "geo_score_composto" in res["laudo_educacional"]
    assert "prompt_pronto" in res and len(res["prompt_pronto"]) > 50
    assert "pawc_normalizado" in BENCHMARK


def test_analisar_texto_calculates_iterative_delta():
    v1_text = "Our platform helps businesses grow online with modern tools."
    v2_text = (
        "Nexora GEO Engine increases LLM citation rates by 38% across Perplexity and ChatGPT Search. "
        "Deterministic PAWC and 60-word RAG chunking ensure 95% factual extractability."
    )
    r1 = analisar_texto(v1_text, session_id="sess-1")
    r2 = analisar_texto(v2_text, session_id="sess-1", versao_anterior=r1)

    assert r2["numero_versao"] == 2
    assert r2["delta_vs_anterior"] is not None
    assert "geo_score_delta" in r2["delta_vs_anterior"]

"""Unit tests for deterministic GEO metrics."""

from geoai.metrics import (
    calcular_extractability,
    calcular_geo_score_composto,
    calcular_information_gain_local,
    calcular_pawc,
    calcular_rag_block_density_60w,
    contar_claims,
    tokenize_sentences,
    verificar_comprimento_sentencas,
)


SAMPLE_TEXT = (
    "Nexora Engine processes 10,000 RAG chunks per second with 99.9% uptime on Ubuntu 24.04. "
    "FastAPI and PostgreSQL pgvector reduce query latency to 12ms in production benchmarks. "
    "Docker containers deployed via Coolify guarantee reproducible builds across environments."
)


def test_tokenize_sentences_splits_cleanly():
    sentences = tokenize_sentences(SAMPLE_TEXT)
    assert len(sentences) == 3
    assert sentences[0].startswith("Nexora Engine")


def test_calcular_pawc_weights_and_bounds():
    res = calcular_pawc(SAMPLE_TEXT)
    assert res["n_sentencas"] == 3
    assert 0.0 <= res["pawc_normalizado"] <= 1.0
    det = res["detalhamento"]
    assert det[0]["peso"] == 1.0
    assert det[-1]["peso"] == 0.0


def test_contar_claims_detects_numbers_and_entities():
    res = contar_claims(SAMPLE_TEXT)
    assert res["numeros_encontrados"] >= 3
    assert res["entidades_encontradas"] >= 3
    assert res["densidade_claims_por_100_palavras"] > 0


def test_calcular_extractability_range():
    res = calcular_extractability(SAMPLE_TEXT)
    assert 0.0 <= res["extractability_media"] <= 1.0
    assert len(res["por_sentenca"]) == 3


def test_calcular_rag_block_density_60w():
    res = calcular_rag_block_density_60w(SAMPLE_TEXT)
    assert res["n_palavras_bloco_60w"] <= 60
    assert res["densidade_bloco_60w"] > 0


def test_calcular_information_gain_local():
    res = calcular_information_gain_local(
        "Nexora processes chunks quickly.",
        SAMPLE_TEXT,
    )
    assert res["claims_novas"] > 0
    assert 0.0 < res["ig_local"] <= 1.0


def test_calcular_geo_score_composto_bounds():
    res = calcular_geo_score_composto(
        pawc_normalizado=0.7,
        ig_score_llm=0.0,
        density_per_100=8.0,
        rag_pass=True,
        extractability=0.9,
        ig_local=0.0,
    )
    assert 0.0 <= res["geo_score"] <= 100.0
    assert res["qualidade"] in {"Excelente", "Bom", "Razoável", "Insuficiente"}


def test_verificar_comprimento_sentencas():
    res = verificar_comprimento_sentencas("Short. " + "word " * 30 + "end.")
    assert "total_fora_do_otimo" in res

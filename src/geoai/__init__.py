"""GEO (Generative Engine Optimization) deterministic audit & prompt engine."""

from geoai.auditor import BENCHMARK, analisar_texto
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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BENCHMARK",
    "analisar_texto",
    "calcular_extractability",
    "calcular_geo_score_composto",
    "calcular_information_gain_local",
    "calcular_pawc",
    "calcular_rag_block_density_60w",
    "contar_claims",
    "tokenize_sentences",
    "verificar_comprimento_sentencas",
]

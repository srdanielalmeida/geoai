#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEO Auditor v1.0 — Nexora Tecnologia
Módulo de análise técnica puro Python. Sem chamadas a LLM.

Responsabilidades:
  1. Calcular todas as métricas GEO de um texto de entrada
  2. Gerar um Laudo Técnico Educacional estruturado por métrica
  3. Gerar um Prompt Pronto para colar em qualquer IA externa
  4. Calcular o delta de evolução entre duas versões do mesmo texto

Princípio: este módulo NUNCA emite julgamentos subjetivos.
Ele apenas calcula, cita fórmulas e descreve o que os números significam.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone
from typing import Optional

from geo_rewriter_agent import (
    calcular_pawc,
    calcular_extractability,
    calcular_rag_block_density_60w,
    calcular_information_gain_local,
    calcular_geo_score_composto,
    contar_claims,
    verificar_comprimento_sentencas,
)

# ---------------------------------------------------------------------------
# Constantes de benchmark (derivadas do paper Aggarwal et al. KDD 2024)
# ---------------------------------------------------------------------------

BENCHMARK = {
    "pawc_normalizado": {
        "meta": 0.65,
        "descricao": "Proporção de palavras informativas nas primeiras sentenças (peso posicional).",
    },
    "extractability": {
        "meta": 0.80,
        "descricao": "Proporção de sentenças autocontidas (sem pronomes correferentes como sujeito).",
    },
    "density_claims_por_100": {
        "meta": 4.0,
        "descricao": "Número de claims verificáveis (números, entidades, fatos) por 100 palavras.",
    },
    "rag_block_density_60w": {
        "meta": 4.0,
        "descricao": "Densidade de claims especificamente nas primeiras 60 palavras (janela RAG primária).",
    },
    "geo_score": {
        "meta": 75.0,
        "descricao": "Score composto de citabilidade por LLMs (0–100). ≥75 = Excelente.",
    },
}


# ---------------------------------------------------------------------------
# Função principal de análise
# ---------------------------------------------------------------------------

def analisar_texto(
    texto: str,
    query_alvo: Optional[str] = None,
    session_id: Optional[str] = None,
    versao_anterior: Optional[dict] = None,
) -> dict:
    """
    Ponto de entrada único do auditor. Recebe um texto e retorna o laudo completo.

    Args:
        texto: Texto a ser analisado.
        query_alvo: Intenção de busca alvo (opcional).
        session_id: ID de sessão para rastreamento de iterações.
        versao_anterior: dict com métricas da versão anterior (para calcular delta).

    Returns:
        dict com o laudo técnico completo.
    """
    texto = texto.strip()
    if not texto:
        return {"erro": "Texto de entrada não pode ser vazio."}

    # Gera session_id se não fornecido
    sid = session_id or str(uuid.uuid4())[:8]

    # --- Cálculos locais ---
    pawc = calcular_pawc(texto)
    extractability = calcular_extractability(texto)
    rag_block = calcular_rag_block_density_60w(texto)
    claims = contar_claims(texto)
    comprimento = verificar_comprimento_sentencas(texto)

    # Para information_gain_local precisamos de dois textos. Quando é análise
    # pura (sem reescrita), usamos o próprio texto como referência.
    ig_local = calcular_information_gain_local(texto, texto)

    # GEO Score Composto (ig_score_llm = 0.0 porque não há LLM)
    density = float(claims.get("densidade_claims_por_100_palavras", 0.0))
    rag_density_60w = float(rag_block.get("densidade_bloco_60w", 0.0))
    rag_pass = rag_density_60w >= BENCHMARK["rag_block_density_60w"]["meta"]
    extractability_media = float(extractability.get("extractability_media", 0.0))
    pawc_norm = float(pawc.get("pawc_normalizado", 0.0))

    geo_score = calcular_geo_score_composto(
        pawc_normalizado=pawc_norm,
        ig_score_llm=0.0,  # sem LLM na análise pura
        density_per_100=density,
        rag_pass=rag_pass,
        extractability=extractability_media,
        ig_local=0.0,  # sem texto de referência diferente
    )

    # Métricas brutas
    metricas = {
        "total_palavras": claims.get("total_palavras", 0),
        "total_sentencas": pawc.get("n_sentencas", 0),
        "pawc_total": pawc.get("pawc_total", 0.0),
        "pawc_normalizado": pawc_norm,
        "extractability_media": extractability_media,
        "extractability_por_sentenca": extractability.get("por_sentenca", []),
        "densidade_claims_por_100": density,
        "total_claims": claims.get("total_claims", 0),
        "numeros_encontrados": claims.get("numeros_encontrados", 0),
        "entidades_encontradas": claims.get("entidades_encontradas", 0),
        "rag_block_density_60w": rag_density_60w,
        "rag_block_palavras": rag_block.get("n_palavras_bloco_60w", 0),
        "rag_block_texto": rag_block.get("bloco_60w_texto", ""),
        "rag_gatilho_pass": rag_pass,
        "sentencas_muito_curtas": len(comprimento.get("muito_curtas", [])),
        "sentencas_muito_longas": len(comprimento.get("muito_longas", [])),
        "sentencas_fora_do_otimo": comprimento.get("total_fora_do_otimo", 0),
        "geo_score": geo_score.get("geo_score", 0.0),
        "geo_qualidade": geo_score.get("qualidade", "—"),
        "geo_score_breakdown": geo_score.get("breakdown", {}),
    }

    # Laudo educacional por métrica
    laudo = _gerar_laudo_educacional(metricas)

    # Diagnóstico frase a frase
    diagnostico_sentencas = pawc.get("detalhamento", [])

    # Delta vs. versão anterior (se houver)
    delta = None
    if versao_anterior and isinstance(versao_anterior.get("metricas"), dict):
        delta = _calcular_delta(versao_anterior["metricas"], metricas)

    numero_versao = (versao_anterior.get("numero_versao", 0) + 1) if versao_anterior else 1

    # Prompt pronto para colar em outra IA (agora ciente da iteração e do delta)
    prompt = _gerar_prompt_pronto(
        texto=texto,
        query_alvo=query_alvo,
        metricas=metricas,
        laudo=laudo,
        delta=delta,
        numero_versao=numero_versao,
    )

    return {
        "session_id": sid,
        "numero_versao": numero_versao,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "query_alvo": query_alvo or "",
        "texto_resumo": texto[:120] + ("..." if len(texto) > 120 else ""),
        "metricas": metricas,
        "laudo_educacional": laudo,
        "diagnostico_sentencas": diagnostico_sentencas,
        "prompt_pronto": prompt,
        "delta_vs_anterior": delta,
    }


# ---------------------------------------------------------------------------
# Laudo Educacional
# ---------------------------------------------------------------------------

def _gerar_laudo_educacional(metricas: dict) -> dict:
    """
    Gera um laudo técnico por métrica. Apenas números e o que eles significam.
    Nenhum julgamento subjetivo. Linguagem de tutorial técnico.
    """

    pawc_norm = metricas["pawc_normalizado"]
    pawc_meta = BENCHMARK["pawc_normalizado"]["meta"]
    pawc_gap = round(pawc_norm - pawc_meta, 3)

    ext = metricas["extractability_media"]
    ext_meta = BENCHMARK["extractability"]["meta"]
    ext_gap = round(ext - ext_meta, 3)

    density = metricas["densidade_claims_por_100"]
    density_meta = BENCHMARK["density_claims_por_100"]["meta"]
    density_gap = round(density - density_meta, 2)

    rag_d = metricas["rag_block_density_60w"]
    rag_d_meta = BENCHMARK["rag_block_density_60w"]["meta"]
    rag_d_gap = round(rag_d - rag_d_meta, 2)

    geo = metricas["geo_score"]
    geo_meta = BENCHMARK["geo_score"]["meta"]
    geo_gap = round(geo - geo_meta, 1)

    s_curtas = metricas["sentencas_muito_curtas"]
    s_longas = metricas["sentencas_muito_longas"]

    return {
        "geo_score_composto": {
            "nome": "GEO Score Composto",
            "formula": (
                "GEO_Score = (PAWC_norm × 0.30 + IG_llm × 0.20 + IG_local × 0.20 "
                "+ Density × 0.15 + RAG_pass × 0.10 + Extractability × 0.05) × 100"
            ),
            "valor": geo,
            "meta": geo_meta,
            "gap": geo_gap,
            "unidade": "pontos (0–100)",
            "o_que_mede": (
                "Score agregado de citabilidade por sistemas de IA generativa. "
                "Combina peso posicional (PAWC), autocontenção semântica (Extractability), "
                "densidade factual e o gatilho RAG das primeiras 60 palavras."
            ),
            "referencia": "Derivado da função objetivo de Aggarwal et al. (KDD 2024): "
                          "Score(s) = InfoGain(s) × PositionWeight(s) × Extractability(s) × QueryRelevance(s)",
            "faixas": {
                "≥ 75": "Excelente — alta probabilidade de citação primária",
                "50–74": "Bom — revisar claims e extractability",
                "25–49": "Razoável — texto pobre em dados verificáveis",
                "< 25": "Insuficiente — reestruturação necessária",
            },
            "breakdown": metricas.get("geo_score_breakdown", {}),
            "instrucao_para_ia": _instrucao_geo_score(geo, geo_gap),
        },
        "pawc": {
            "nome": "PAWC — Position-Adjusted Word Count",
            "formula": "PAWC = Σ len(s_i) × (1 − i / (N − 1))  |  i = índice 0-based, N = total de sentenças",
            "valor": metricas["pawc_total"],
            "valor_normalizado": pawc_norm,
            "meta_normalizado": pawc_meta,
            "gap": pawc_gap,
            "unidade": "palavras ponderadas por posição",
            "o_que_mede": (
                "PAWC quantifica quanto das palavras informativas do texto está concentrado "
                "no início. A primeira sentença (i=0) recebe peso 1.0 (100%). "
                "A última sentença (i=N-1) recebe peso 0.0 (0%). "
                "O PAWC normalizado divide o PAWC total pelo total de palavras, "
                "resultando em um score 0.0–1.0 independente do tamanho do texto."
            ),
            "referencia": "Aggarwal et al. (KDD 2024): PAWC mede a concentração de informação "
                          "na janela de máxima atenção dos transformers. "
                          "Combate o efeito 'Lost in the Middle' documentado em Liu et al. (2023).",
            "instrucao_para_ia": _instrucao_pawc(pawc_norm, pawc_gap),
        },
        "extractability": {
            "nome": "Extractability",
            "formula": "Extractability(s) = 1 − (n_pronomes_correferentes / n_palavras_sentença) × 2",
            "valor": ext,
            "meta": ext_meta,
            "gap": ext_gap,
            "unidade": "score 0.0–1.0 (média por sentença)",
            "o_que_mede": (
                "Mede a proporção de sentenças que carregam significado completo "
                "quando lidas isoladamente, sem depender do contexto anterior. "
                "Pronomes correferentes (ele, ela, isso, este, esse) reduzem o score "
                "porque indicam dependência contextual. "
                "Pipelines RAG fatiam o texto em chunks; sentenças com pronomes "
                "perdem fidelidade semântica quando extraídas fora do bloco original."
            ),
            "referencia": "GEO paper: 'Extractability measures how well individual sentences "
                          "can be understood without surrounding context, critical for RAG chunking.'",
            "pronomes_detectados": metricas.get("extractability_por_sentenca", []),
            "instrucao_para_ia": _instrucao_extractability(ext, ext_gap),
        },
        "density_claims": {
            "nome": "Densidade de Claims Verificáveis",
            "formula": "Density = (n_numeros + n_entidades_unicas) / total_palavras × 100",
            "valor": density,
            "meta": density_meta,
            "gap": density_gap,
            "unidade": "claims por 100 palavras",
            "o_que_mede": (
                "Conta quantos fatos verificáveis existem por 100 palavras. "
                "Claims verificáveis incluem: números e percentuais (ex: '35%', '12ms'), "
                "nomes de sistemas ou produtos (ex: 'Nexora GEO Engine'), "
                "entidades geográficas ou setoriais nomeadas, "
                "e relações causais mensuráveis. "
                "IAs generativas priorizam fontes com alta densidade factual "
                "para minimizar risco de alucinação."
            ),
            "referencia": "GEO Método M2 (Statistics) e M3 (Citations): "
                          "'Adding statistics and citations yields up to 40% improvement "
                          "in LLM citation rates.' — Aggarwal et al. (KDD 2024)",
            "contagem": {
                "total_claims": metricas["total_claims"],
                "numeros": metricas["numeros_encontrados"],
                "entidades": metricas["entidades_encontradas"],
                "total_palavras": metricas["total_palavras"],
            },
            "instrucao_para_ia": _instrucao_density(density, density_gap),
        },
        "rag_block_60w": {
            "nome": "Gatilho RAG — Bloco das 60 Primeiras Palavras",
            "formula": "RAG_Density = claims_bloco_60w / palavras_bloco_60w × 100",
            "valor": rag_d,
            "meta": rag_d_meta,
            "gap": rag_d_gap,
            "unidade": "claims por 100 palavras no bloco inicial",
            "pass_fail": "PASS" if metricas["rag_gatilho_pass"] else "FAIL",
            "palavras_bloco": metricas["rag_block_palavras"],
            "texto_bloco_60w": metricas["rag_block_texto"],
            "o_que_mede": (
                "Mede a densidade factual especificamente nas primeiras 60 palavras. "
                "Esse bloco é o chunk mais crítico para citação por LLMs: "
                "é o trecho que os motores de chunking provavelmente vão isolar "
                "como chunk primário para embedding e comparação de similaridade. "
                "Ele recebe PositionWeight máximo (peso ≈ 1.0) na fórmula PAWC."
            ),
            "referencia": "GEO paper: 'The first 60 words constitute the primary RAG trigger window. "
                          "Factual density in this block directly determines retrieval probability.'",
            "instrucao_para_ia": _instrucao_rag_block(rag_d, rag_d_gap, metricas["rag_block_texto"]),
        },
        "comprimento_sentencas": {
            "nome": "Comprimento de Sentenças",
            "formula": "Alvo: 15–22 palavras por sentença | < 10 = muito curta | > 25 = muito longa",
            "sentencas_muito_curtas": s_curtas,
            "sentencas_muito_longas": s_longas,
            "total_fora_do_otimo": s_curtas + s_longas,
            "total_sentencas": metricas["total_sentencas"],
            "o_que_mede": (
                "Sentenças de 15–22 palavras são o intervalo empírico ótimo para "
                "citação por LLMs: longas o suficiente para carregar um claim completo "
                "(sujeito + verbo + objeto + dado), curtas o suficiente para caberem "
                "em um chunk RAG sem serem truncadas. "
                "Sentenças < 10 palavras raramente carregam um claim verificável completo. "
                "Sentenças > 25 palavras tendem a ser divididas pelos chunkers, "
                "quebrando o claim no meio."
            ),
            "referencia": "GEO Regra R3: 'Sentence length 15–22 words optimizes RAG chunk integrity "
                          "and LLM extractability score.'",
            "instrucao_para_ia": _instrucao_comprimento(s_curtas, s_longas),
        },
    }


# ---------------------------------------------------------------------------
# Instruções por métrica (texto imperativo, sem julgamento)
# ---------------------------------------------------------------------------

def _instrucao_geo_score(score: float, gap: float) -> str:
    if gap >= 0:
        return (
            f"O GEO Score de {score}/100 está na faixa-alvo (≥ 75). "
            "Mantenha a estrutura de abertura, densidade factual e autocontenção semântica."
        )
    pts = abs(gap)
    return (
        f"O GEO Score de {score}/100 está {pts:.1f} pontos abaixo da meta de 75. "
        "Para elevar o score: (1) concentre os fatos mais relevantes nas primeiras 2 sentenças; "
        "(2) substitua pronomes por nomes concretos como sujeito de cada frase; "
        "(3) adicione pelo menos 1 número ou entidade verificável a cada 25 palavras."
    )


def _instrucao_pawc(valor: float, gap: float) -> str:
    if gap >= 0:
        return (
            f"PAWC normalizado de {valor:.3f} está acima da meta (≥ 0.65). "
            "A concentração de informação no início do texto está adequada."
        )
    return (
        f"PAWC normalizado de {valor:.3f} está {abs(gap):.3f} abaixo da meta de 0.65. "
        "Isso indica que os dados mais relevantes estão distribuídos no meio ou no final do texto. "
        "Ação: mova as afirmações factuais mais importantes para a 1ª e 2ª sentenças. "
        "A 1ª sentença deve responder: quem é a entidade, o que ela faz e para quem — "
        "sem depender do que vem depois."
    )


def _instrucao_extractability(valor: float, gap: float) -> str:
    if gap >= 0:
        return (
            f"Extractability de {valor:.3f} está acima da meta (≥ 0.80). "
            "As sentenças são autocontidas e podem ser extraídas por pipelines RAG com fidelidade."
        )
    return (
        f"Extractability de {valor:.3f} está {abs(gap):.3f} abaixo da meta de 0.80. "
        "Isso significa que sentenças do texto contêm pronomes correferentes "
        "(ele, ela, isso, este, esse, seu, sua) como sujeito principal, "
        "criando dependência de contexto anterior. "
        "Ação: substitua todos os pronomes sujeito por nomes concretos. "
        "Exemplo: trocar 'Ela integra...' por '[Nome da Entidade] integra...'."
    )


def _instrucao_density(valor: float, gap: float) -> str:
    if gap >= 0:
        return (
            f"Densidade de {valor:.2f} claims/100 palavras está acima da meta (≥ 4.0). "
            "O texto possui fatos verificáveis suficientes para ancoragem factual."
        )
    faltam = abs(gap)
    return (
        f"Densidade de {valor:.2f} claims/100 palavras está {faltam:.2f} abaixo da meta de 4.0. "
        "Claims verificáveis são: números, percentuais, prazos, nomes de módulos/produtos, "
        "localizações geográficas, normas técnicas (ex: LGPD, ISO 27001), "
        "e relações causais mensuráveis (ex: 'reduz X em Y%'). "
        "Ação: adicione pelo menos 1 claim verificável a cada 25 palavras do texto."
    )


def _instrucao_rag_block(valor: float, gap: float, bloco: str) -> str:
    if gap >= 0:
        return (
            f"O bloco de abertura (60 palavras) tem densidade de {valor:.2f} claims/100w — "
            "acima da meta de 4.0. O gatilho RAG está ativo."
        )
    return (
        f"O bloco de abertura (60 palavras) tem densidade de {valor:.2f} claims/100w — "
        f"{abs(gap):.2f} abaixo da meta de 4.0. O gatilho RAG está INATIVO. "
        "Isso significa que a janela de maior PositionWeight não contém fatos "
        "verificáveis suficientes para ancoragem em pipelines RAG. "
        "Ação: a 1ª sentença deve conter: [Entidade nomeada] + [verbo de ação] + "
        "[objeto verificável] + [dado concreto ou contexto de uso]. "
        f"Bloco atual analisado: '{bloco[:100]}...'"
    )


def _instrucao_comprimento(curtas: int, longas: int) -> str:
    partes = []
    if curtas > 0:
        partes.append(
            f"{curtas} sentença(s) com menos de 10 palavras foram detectadas. "
            "Sentenças muito curtas raramente carregam um claim verificável completo. "
            "Ação: una a sentença curta com a seguinte, se o resultado couber em 22 palavras."
        )
    if longas > 0:
        partes.append(
            f"{longas} sentença(s) com mais de 25 palavras foram detectadas. "
            "Sentenças longas tendem a ser truncadas pelos chunkers RAG, "
            "quebrando o claim no meio. "
            "Ação: divida cada sentença longa em duas sentenças SVO independentes, "
            "cada uma com sujeito nomeado, verbo de ação e objeto verificável."
        )
    if not partes:
        return (
            "Todas as sentenças estão no intervalo ótimo de 15–22 palavras. "
            "A estrutura de comprimento está adequada para chunking RAG."
        )
    return " ".join(partes)


# ---------------------------------------------------------------------------
# Prompt Pronto e Prompt Iterativo
# ---------------------------------------------------------------------------

def _gerar_prompt_pronto(
    texto: str,
    query_alvo: Optional[str],
    metricas: dict,
    laudo: dict,
    delta: Optional[dict] = None,
    numero_versao: int = 1,
) -> str:
    """
    Gera o prompt auto-suficiente para colar em qualquer IA externa.
    - Se for a versão inicial (V1): ensina a base de GEO e reestrutura o texto.
    - Se for uma versão subsequente (V2+): gera um PROMPT DE REFINAMENTO CIRÚRGICO
      que instrui a IA sobre o que PRESERVAR (o que já melhorou) e o que CORRIGIR
      (apenas os gargalos remanescentes).
    """
    if numero_versao > 1 and delta:
        return _gerar_prompt_iterativo(
            texto=texto,
            query_alvo=query_alvo,
            metricas=metricas,
            laudo=laudo,
            delta=delta,
            numero_versao=numero_versao,
        )

    geo = metricas["geo_score"]
    query_str = query_alvo.strip() if query_alvo and query_alvo.strip() else "(inferir a partir do conteúdo)"

    linhas_diagnostico = []

    # GEO Score
    g = laudo["geo_score_composto"]
    linhas_diagnostico.append(
        f"[MÉTRICA 1 — GEO Score Composto]\n"
        f"  Fórmula: {g['formula']}\n"
        f"  Valor atual: {g['valor']}/100 | Meta: ≥ {g['meta']} | Gap: {g['gap']:+.1f}\n"
        f"  O que significa: {g['o_que_mede']}\n"
        f"  Referência: {g['referencia']}\n"
        f"  Instrução de reescrita: {g['instrucao_para_ia']}"
    )

    # PAWC
    p = laudo["pawc"]
    linhas_diagnostico.append(
        f"[MÉTRICA 2 — PAWC (Position-Adjusted Word Count)]\n"
        f"  Fórmula: {p['formula']}\n"
        f"  Valor normalizado atual: {p['valor_normalizado']:.3f} | Meta: ≥ {p['meta_normalizado']} | Gap: {p['gap']:+.3f}\n"
        f"  O que significa: {p['o_que_mede']}\n"
        f"  Referência: {p['referencia']}\n"
        f"  Instrução de reescrita: {p['instrucao_para_ia']}"
    )

    # Extractability
    e = laudo["extractability"]
    linhas_diagnostico.append(
        f"[MÉTRICA 3 — Extractability]\n"
        f"  Fórmula: {e['formula']}\n"
        f"  Valor atual: {e['valor']:.3f} | Meta: ≥ {e['meta']} | Gap: {e['gap']:+.3f}\n"
        f"  O que significa: {e['o_que_mede']}\n"
        f"  Referência: {e['referencia']}\n"
        f"  Instrução de reescrita: {e['instrucao_para_ia']}"
    )

    # Density
    d = laudo["density_claims"]
    linhas_diagnostico.append(
        f"[MÉTRICA 4 — Densidade de Claims Verificáveis]\n"
        f"  Fórmula: {d['formula']}\n"
        f"  Valor atual: {d['valor']:.2f} claims/100w | Meta: ≥ {d['meta']} | Gap: {d['gap']:+.2f}\n"
        f"  O que significa: {d['o_que_mede']}\n"
        f"  Referência: {d['referencia']}\n"
        f"  Instrução de reescrita: {d['instrucao_para_ia']}"
    )

    # RAG Block
    r = laudo["rag_block_60w"]
    linhas_diagnostico.append(
        f"[MÉTRICA 5 — Gatilho RAG (60 Primeiras Palavras)]\n"
        f"  Fórmula: {r['formula']}\n"
        f"  Valor atual: {r['valor']:.2f} claims/100w | Meta: ≥ {r['meta']} | Status: {r['pass_fail']} | Gap: {r['gap']:+.2f}\n"
        f"  Bloco atual (primeiras 60w): \"{r['texto_bloco_60w'][:120]}...\"\n"
        f"  O que significa: {r['o_que_mede']}\n"
        f"  Referência: {r['referencia']}\n"
        f"  Instrução de reescrita: {r['instrucao_para_ia']}"
    )

    # Comprimento
    c = laudo["comprimento_sentencas"]
    linhas_diagnostico.append(
        f"[MÉTRICA 6 — Comprimento de Sentenças]\n"
        f"  Regra: {c['formula']}\n"
        f"  Sentenças muito curtas (< 10 palavras): {c['sentencas_muito_curtas']}\n"
        f"  Sentenças muito longas (> 25 palavras): {c['sentencas_muito_longas']}\n"
        f"  Total fora do intervalo ótimo: {c['total_fora_do_otimo']} de {c['total_sentencas']} sentenças\n"
        f"  O que significa: {c['o_que_mede']}\n"
        f"  Instrução de reescrita: {c['instrucao_para_ia']}"
    )

    diagnostico_str = "\n\n".join(linhas_diagnostico)

    prompt = f"""=== PROMPT PARA REESCRITA GEO (RODADA INICIAL — V1) ===
=== Gerado pelo GEO Audit Engine — Nexora Tecnologia ===

Você é um especialista em GEO (Generative Engine Optimization), disciplina baseada no paper
"GEO: Generative Engine Optimization" (Aggarwal et al., KDD 2024, arXiv:2311.09735).

O GEO não é SEO tradicional. Enquanto o SEO otimiza para o algoritmo do Google com
palavras-chave e backlinks, o GEO otimiza textos para que sejam citados diretamente
por sistemas de IA generativa como ChatGPT, Perplexity, Gemini, Copilot e pipelines RAG corporativos.

Esses motores não entregam links: eles sintetizam respostas diretas. Para ser citado como
fonte primária, o texto precisa: (1) ter os dados mais importantes no início, (2) ter sentenças
autocontidas que não dependem de contexto anterior, e (3) ter densidade factual verificável.

=== QUERY-ALVO ===
{query_str}

=== GEO SCORE ATUAL DO TEXTO ===
{geo:.1f} / 100

=== DIAGNÓSTICO TÉCNICO COMPLETO ===

{diagnostico_str}

=== TEXTO ORIGINAL ===

{texto}

=== INSTRUÇÕES DE REESCRITA ===

1. Aplique TODAS as correções descritas no diagnóstico acima.
2. NUNCA invente dados, números, estudos ou nomes que não estejam no texto original.
3. NUNCA altere o significado factual do texto.
4. Preserve todos os fatos do texto original.
5. A 1ª sentença DEVE responder: [quem é a entidade] + [o que ela faz] + [para quem].
6. Cada sentença DEVE ter sujeito nomeado concreto (nunca "ela", "isso", "nossa solução").
7. Alvo de tamanho: 150–300 palavras, estrutura em 3 blocos:
   - Bloco 1 (≤ 60 palavras): definição categórica com claim factual
   - Bloco 2: lista de 3–5 capacidades com verbos de ação e dados verificáveis
   - Bloco 3: conclusão conectando a entidade ao resultado estratégico

Entregue APENAS o texto reescrito, sem comentários adicionais.
"""
    return prompt.strip()


def _gerar_prompt_iterativo(
    texto: str,
    query_alvo: Optional[str],
    metricas: dict,
    laudo: dict,
    delta: dict,
    numero_versao: int,
) -> str:
    """
    Gera um prompt de refinamento cirúrgico para a rodada N.
    Comunica explicitamente à IA:
      1. O score anterior e a evolução conquistada.
      2. O que foi APROVADO e deve ser rigorosamente mantido (para não quebrar).
      3. O que AINDA FALTA (os gargalos exatos a corrigir).
    """
    geo = metricas["geo_score"]
    geo_ant = delta.get("score_anterior", 0.0)
    geo_diff = delta.get("geo_score_delta", 0.0)
    query_str = query_alvo.strip() if query_alvo and query_alvo.strip() else "(inferir a partir do conteúdo)"

    vitorias = delta.get("vitorias", [])
    pendencias = delta.get("pendencias", [])

    # Bloco de vitórias (o que preservar)
    if vitorias:
        linhas_vitorias = "\n".join(f"  ✓ {v}" for v in vitorias)
    else:
        linhas_vitorias = "  - Nenhuma métrica atingiu o padrão de excelência ainda. O texto precisa de reestruturação ampla."

    # Bloco de pendências (o que consertar)
    if pendencias:
        linhas_pendencias = "\n".join(f"  ⚠️ {p}" for p in pendencias)
    else:
        linhas_pendencias = "  ✓ Todas as métricas principais atingiram a meta técnica!"

    # Verifica se já atingiu excelência
    is_excelente = geo >= 80.0

    if is_excelente:
        instrucao_foco = (
            "O texto já atingiu padrão de EXCELÊNCIA TÉCNICA (GEO Score ≥ 80). "
            "Seu trabalho agora é APENAS de polimento lexical e naturalidade de leitura: "
            "garanta transições suaves entre as orações sem remover nenhum dado, entidade ou número já presente."
        )
    else:
        instrucao_foco = (
            f"Faça uma intervenção CIRÚRGICA no texto. "
            f"NÃO reescreva o texto inteiro do zero e NÃO altere os trechos já aprovados na seção de vitórias. "
            f"Concentre 100% do seu esforço em sanar exclusivamente os gargalos remanescentes listados abaixo."
        )

    prompt = f"""=== PROMPT DE REFINAMENTO CIRÚRGICO GEO (ITERAÇÃO #{numero_versao}) ===
=== Gerado pelo GEO Audit Engine — Nexora Tecnologia ===

Você está atuando como especialista em GEO (Generative Engine Optimization).
Este texto já passou por uma rodada anterior de revisão.

=== EVOLUÇÃO TÉCNICA DA SESSÃO ===
- Versão Anterior (V{numero_versao - 1}): {geo_ant:.1f} / 100
- Versão Atual (V{numero_versao}): {geo:.1f} / 100
- Variação Líquida: {geo_diff:+.1f} pontos ({'Melhoria detectada' if geo_diff > 0 else 'Atenção: houve regressão'})

=== INTENÇÃO DE BUSCA / QUERY-ALVO ===
{query_str}

=== 1. O QUE FOI APROVADO E DEVE SER PRESERVADO (NÃO MODIFICAR) ===
{linhas_vitorias}

Regra crítica: NÃO destrua nem resuma os trechos que já conquistaram essas aprovações.
Mantenha os números, métricas e a definição categórica intactos.

=== 2. GARGALOS REMANESCENTES (CORRIGIR CIRURGICAMENTE NESTA RODADA) ===
{linhas_pendencias}

=== TEXTO ATUAL (V{numero_versao}) A SER AJUSTADO ===

{texto}

=== INSTRUÇÕES ESPECÍFICAS PARA ESTA RODADA #{numero_versao} ===
1. {instrucao_foco}
2. Certifique-se de que toda sentença tenha sujeito próprio e claro (elimine pronomes como 'ela', 'isso', 'nossa solução').
3. Se houver frases muito longas (> 25 palavras), divida-as em duas orações coordenadas diretas.
4. NUNCA invente informações não presentes no texto original.
5. Entregue APENAS o texto revisado final, sem preâmbulos ou explicações.
"""
    return prompt.strip()


# ---------------------------------------------------------------------------
# Delta entre versões com Vitórias e Pendências Estruturadas
# ---------------------------------------------------------------------------

def _calcular_delta(metricas_anterior: dict, metricas_atual: dict) -> dict:
    """
    Calcula a diferença detalhada entre duas versões de métricas.
    Identifica o que melhorou/bateu a meta (vitórias) e o que ainda precisa de ajuste (pendências).
    """
    campos = [
        ("geo_score", "GEO Score Composto", "pontos", BENCHMARK["geo_score"]["meta"]),
        ("pawc_normalizado", "PAWC Normalizado", "", BENCHMARK["pawc_normalizado"]["meta"]),
        ("extractability_media", "Extractability", "", BENCHMARK["extractability"]["meta"]),
        ("densidade_claims_por_100", "Densidade de Claims", "claims/100w", BENCHMARK["density_claims_por_100"]["meta"]),
        ("rag_block_density_60w", "Gatilho RAG 60w", "claims/100w", BENCHMARK["rag_block_density_60w"]["meta"]),
    ]

    deltas = []
    vitorias = []
    pendencias = []

    score_ant = float(metricas_anterior.get("geo_score", 0.0))
    score_atu = float(metricas_atual.get("geo_score", 0.0))
    geo_delta = round(score_atu - score_ant, 1)

    # Avaliação por campo
    for campo, nome, unidade, meta in campos:
        val_ant = float(metricas_anterior.get(campo, 0.0))
        val_atu = float(metricas_atual.get(campo, 0.0))
        diff = round(val_atu - val_ant, 3)
        atingiu_meta = val_atu >= meta

        direcao = "melhora" if diff > 0 else ("piora" if diff < 0 else "neutro")

        deltas.append({
            "campo": campo,
            "nome": nome,
            "valor_anterior": val_ant,
            "valor_atual": val_atu,
            "delta": diff,
            "unidade": unidade,
            "meta": meta,
            "atingiu_meta": atingiu_meta,
            "direcao": direcao,
        })

        unid_str = f" {unidade}" if unidade else ""

        if atingiu_meta:
            vitorias.append(f"{nome}: atingiu {val_atu:.2f}{unid_str} (meta ≥ {meta}{unid_str}). Padrão consolidado.")
        elif diff > 0:
            vitorias.append(f"{nome}: subiu de {val_ant:.2f} para {val_atu:.2f}{unid_str} (+{diff:.2f}). Em evolução.")
            pendencias.append(f"{nome}: atual {val_atu:.2f}{unid_str} ainda abaixo da meta (≥ {meta}{unid_str}). Gap de {round(meta - val_atu, 2)}.")
        else:
            pendencias.append(f"{nome}: está em {val_atu:.2f}{unid_str}, abaixo da meta técnica (≥ {meta}{unid_str}).")

    # Sentenças longas
    longas = metricas_atual.get("sentencas_muito_longas", 0)
    if longas > 0:
        pendencias.append(f"Extensão de sentenças: existem {longas} frase(s) com mais de 25 palavras que precisam ser divididas.")
    else:
        vitorias.append("Extensão de sentenças: nenhuma frase excede 25 palavras (ótimo para chunking RAG).")

    return {
        "score_anterior": score_ant,
        "score_atual": score_atu,
        "geo_score_delta": geo_delta,
        "direcao_geral": (
            "melhora" if geo_delta > 0
            else "piora" if geo_delta < 0
            else "neutro"
        ),
        "vitorias": vitorias,
        "pendencias": pendencias,
        "por_metrica": deltas,
    }

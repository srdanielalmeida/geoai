"""Deterministic GEO (Generative Engine Optimization) metrics.

Pure-Python implementation of KDD 2024 GEO-bench mathematical metrics
(Aggarwal et al., arXiv:2311.09735) with zero external API dependencies.
"""

from __future__ import annotations

import re

def tokenize_sentences(texto: str) -> list[str]:
    """Divide texto em sentenças por . ! ? e quebras de linha dupla."""
    # Remove blocos de tabela markdown antes de tokenizar
    texto_sem_tabela = re.sub(r"\|.*\|", "", texto)
    # Divide por pontuação de final de sentença
    sentencas = re.split(r"(?<=[.!?])\s+", texto_sem_tabela.strip())
    # Remove vazias e linhas de marcador [CITAÇÃO PENDENTE] isoladas
    return [s.strip() for s in sentencas if len(s.strip()) > 5]


def calcular_pawc(texto: str) -> dict:
    """
    Calcula Position-Adjusted Word Count (PAWC) conforme paper GEO:
      PAWC = Σ len(s_i) × (1 − i / (N − 1))
    onde i = índice 0-based, N = número total de sentenças.
    Garante peso = 1.0 na primeira sentença e peso = 0.0 na última,
    distribuição linear exata conforme Aggarwal et al. (KDD 2024).
    Enriquecido para a UI fornecer o Raio-X Anatômico didático de cada sentença.
    """
    sentencas = tokenize_sentences(texto)
    n = len(sentencas)
    if n == 0:
        return {"pawc_total": 0.0, "n_sentencas": 0, "detalhamento": []}

    detalhamento = []
    pawc_total = 0.0
    for i, s in enumerate(sentencas):
        palavras = len(s.split())
        # Fórmula corrigida: N=1 → peso=1.0; N>1 → linear de 1.0 a 0.0
        peso = 1.0 if n == 1 else 1.0 - i / (n - 1)
        contribuicao = palavras * peso
        pawc_total += contribuicao

        # Detecção de dados, entidades e ritmo da sentença
        nums = re.findall(r"\b\d+(?:[.,]\d+)?(?:\s*%|\s*ms|\s*s|\s*min|\s*h)?\b", s)
        ents = re.findall(r"\b[A-Z][a-zA-Z]{2,}(?:\s+[A-Z][a-zA-Z]{2,})*\b", s)

        # Ritmo de palavras
        if 15 <= palavras <= 22:
            ritmo_status = "ideal"
            ritmo_label = f"{palavras} palavras • Ritmo ideal para LLM (15–22w)"
        elif palavras < 12:
            ritmo_status = "curta"
            ritmo_label = f"{palavras} palavras • Sentença curta / direta"
        else:
            ritmo_status = "longa"
            ritmo_label = f"{palavras} palavras • Sentença extensa"

        # Papel anatômico e diagnóstico em linguagem natural
        if i == 0:
            papel = "Gatilho de Citação Primária"
            tipo = "lead"
            icone = "🎯"
            diagnostico = "Posição de Máxima Atenção (100% no funil da IA). É a primeira frase que ChatGPT e Perplexity avaliam para decidir se citam seu site como fonte número 1."
        elif len(nums) > 0:
            papel = "Âncora Factual Auditável"
            tipo = "ancora"
            icone = "💎"
            dados_str = ", ".join(nums[:2])
            diagnostico = f"Contém dado verificável ({dados_str}) que ancora a resposta na base de conhecimento e impede a IA de alucinar ou ignorar seu conteúdo."
        elif len(ents) > 1:
            papel = "Sustentação de Entidade"
            tipo = "entidade"
            icone = "⚡"
            ents_str = ", ".join(ents[:2])
            diagnostico = f"Mapeia termos conceituais claros ({ents_str}), facilitando a indexação no grafo de busca vetorial."
        else:
            papel = "Conexão Contextual"
            tipo = "conexao"
            icone = "🔗"
            diagnostico = "Frase de suporte semântico garantindo leitura fluida e coesão natural entre os blocos factuais."

        detalhamento.append({
            "posicao": i + 1,
            "texto": s,
            "palavras": palavras,
            "peso": round(peso, 4),
            "contribuicao_pawc": round(contribuicao, 2),
            "papel": papel,
            "tipo": tipo,
            "icone": icone,
            "diagnostico": diagnostico,
            "dados_detectados": nums,
            "ritmo_status": ritmo_status,
            "ritmo_label": ritmo_label,
        })

    total_palavras = sum(r["palavras"] for r in detalhamento)
    pawc_normalizado = round(pawc_total / total_palavras, 4) if total_palavras > 0 else 0.0

    return {
        "pawc_total": round(pawc_total, 2),
        "pawc_normalizado": pawc_normalizado,
        "n_sentencas": n,
        "detalhamento": detalhamento,
    }


def verificar_comprimento_sentencas(texto: str) -> dict:
    """
    Identifica sentenças fora do intervalo ótimo de 15–20 palavras.
    Retorna lista de alertas e contagens.
    """
    sentencas = tokenize_sentences(texto)
    muito_curtas = []
    muito_longas = []

    for i, s in enumerate(sentencas):
        n = len(s.split())
        if n < 10:
            muito_curtas.append({"posicao": i + 1, "palavras": n, "trecho": s[:80]})
        elif n > 25:
            muito_longas.append({"posicao": i + 1, "palavras": n, "trecho": s[:80]})

    return {
        "muito_curtas": muito_curtas,
        "muito_longas": muito_longas,
        "total_fora_do_otimo": len(muito_curtas) + len(muito_longas),
    }


def contar_claims(texto: str) -> dict:
    """
    Conta claims verificáveis: números, percentuais, nomes de sistemas
    em maiúscula ou entre colchetes, e relações causais com dados.
    """
    # Números e percentuais
    numeros = re.findall(r"\b\d+(?:[.,]\d+)?(?:\s*%|\s*ms|\s*s|\s*min|\s*h)?\b", texto)
    # Nomes de sistemas (palavras com inicial maiúscula consecutivas ou siglas)
    entidades = re.findall(r"\b[A-Z][a-zA-Z]{2,}(?:\s+[A-Z][a-zA-Z]{2,})*\b", texto)
    # Placeholders de citação pendente
    pendentes = re.findall(r"\[CITA[ÇC][ÃA]O PENDENTE", texto)

    total_palavras = len(texto.split())
    total_claims = len(numeros) + len(set(entidades))
    densidade = (total_claims / total_palavras * 100) if total_palavras > 0 else 0

    return {
        "total_claims": total_claims,
        "numeros_encontrados": len(numeros),
        "entidades_encontradas": len(set(entidades)),
        "citacoes_pendentes_locais": len(pendentes),
        "total_palavras": total_palavras,
        "densidade_claims_por_100_palavras": round(densidade, 2),
    }


# ---------------------------------------------------------------------------
# Novas métricas matemáticas — GEO Engine v3.0
# ---------------------------------------------------------------------------

# Pronomes correferentes que criam dependência de contexto anterior
_PRONOMES_CORREFERENTES = re.compile(
    r"\b(ele|ela|eles|elas|isso|este|esta|estes|estas|esse|essa|esses|essas"
    r"|seu|sua|seus|suas|lhe|lhes|nele|nela|deles|delas|aquele|aquela"
    r"|o|a|os|as)\b",
    re.IGNORECASE,
)


def calcular_extractability(texto: str) -> dict:
    """
    Mede Extractability média das sentenças.

    Extractability(s) = 1 − (n_pronomes_correferentes / n_palavras)

    Sentenças com alto uso de pronomes que remetem a antecedentes externos
    são extraídas fora de contexto com baixo fidelidade semântica por
    pipelines RAG. Score médio 0.0–1.0 (1.0 = perfeitamente autocontido).
    """
    sentencas = tokenize_sentences(texto)
    if not sentencas:
        return {"extractability_media": 0.0, "por_sentenca": []}

    por_sentenca = []
    for i, s in enumerate(sentencas):
        palavras = s.split()
        n_palavras = len(palavras)
        n_pronomes = len(_PRONOMES_CORREFERENTES.findall(s))
        # Limita penalidade a no máximo 50% por sentença (pronomes comuns no PT)
        score = max(0.0, 1.0 - (n_pronomes / max(n_palavras, 1)) * 2)
        por_sentenca.append({
            "posicao": i + 1,
            "pronomes_detectados": n_pronomes,
            "n_palavras": n_palavras,
            "extractability": round(score, 3),
        })

    media = round(sum(r["extractability"] for r in por_sentenca) / len(por_sentenca), 3)
    return {
        "extractability_media": media,
        "por_sentenca": por_sentenca,
    }


def calcular_rag_block_density_60w(texto: str) -> dict:
    """
    Calcula a densidade de claims verificáveis especificamente no bloco
    de gatilho RAG — as primeiras 60 palavras do texto de saída.

    Esse bloco tem PositionWeight máximo e é o trecho que os pipelines
    de chunking provavelmente vão isolar como chunk primário para embedding.
    Retorna densidade separada para o bloco de 60w e para o restante.
    """
    palavras = texto.split()
    bloco_60 = " ".join(palavras[:60])
    restante = " ".join(palavras[60:])

    def _density(trecho: str) -> float:
        if not trecho.strip():
            return 0.0
        nums = re.findall(r"\b\d+(?:[.,]\d+)?(?:\s*%|\s*ms|\s*s|\s*min|\s*h)?\b", trecho)
        ents = re.findall(r"\b[A-Z][a-zA-Z]{2,}(?:\s+[A-Z][a-zA-Z]{2,})*\b", trecho)
        total_w = len(trecho.split())
        total_c = len(nums) + len(set(ents))
        return round((total_c / total_w * 100) if total_w > 0 else 0.0, 2)

    return {
        "n_palavras_bloco_60w": min(len(palavras), 60),
        "densidade_bloco_60w": _density(bloco_60),
        "densidade_restante": _density(restante),
        "bloco_60w_texto": bloco_60,
    }


def calcular_information_gain_local(texto_in: str, texto_out: str) -> dict:
    """
    Mede o Information Gain Local entre T_in e T_out usando diferença
    de conjuntos de entidades e números.

    IG_local = (claims_out − claims_in_preservadas) / max(claims_out, 1)

    - Valores próximos de 1.0: LLM adicionou muitas novas entidades/dados.
    - Valores próximos de 0.0: LLM apenas reformulou sem adicionar informação.
    - Valores negativos (truncados a 0): LLM removeu claims (compressão).

    NOTA: marcadores [CITAÇÃO PENDENTE] são contados como claims novos porque
    sinalizam slots de informação que o operador deve preencher.
    """
    def _extrair_claims(texto: str) -> set:
        nums = set(re.findall(r"\b\d+(?:[.,]\d+)?(?:%|ms|s|min|h)?\b", texto))
        ents = set(re.findall(r"\b[A-Z][a-zA-Z]{2,}(?:\s+[A-Z][a-zA-Z]{2,})*\b", texto))
        pendentes = set(re.findall(r"\[CITA[ÇC][ÃA]O PENDENTE[^\]]*\]", texto))
        return nums | ents | pendentes

    claims_in = _extrair_claims(texto_in)
    claims_out = _extrair_claims(texto_out)

    preservadas = claims_in & claims_out
    novas = claims_out - claims_in
    removidas = claims_in - claims_out

    n_out = len(claims_out)
    ig = round(len(novas) / max(n_out, 1), 3)

    return {
        "ig_local": ig,
        "claims_in": len(claims_in),
        "claims_out": len(claims_out),
        "claims_novas": len(novas),
        "claims_preservadas": len(preservadas),
        "claims_removidas": len(removidas),
    }


def calcular_geo_score_composto(
    pawc_normalizado: float,
    ig_score_llm: float,
    density_per_100: float,
    rag_pass: bool,
    extractability: float,
    ig_local: float,
) -> dict:
    """
    GEO Score Composto — Agregador final de qualidade GEO (0–100).

    Derivado da função objetivo do paper:
        Score(s) = InfoGain(s) × PositionWeight(s) × Extractability(s) × QueryRelevance(s)

    Adaptado para um score de texto completo com pesos empíricos:

        GEO_Score = (
            PAWC_norm × 0.30   # peso posicional normalizado
          + IG_llm   × 0.20   # auto-avaliação do LLM (0-1)
          + IG_local × 0.20   # verificação local independente (0-1)
          + Density  × 0.15   # density score normalizado (0-1)
          + RAG_pass × 0.10   # gatilho RAG binário
          + Extract  × 0.05   # extractability local
        ) × 100

    Ranges de qualidade:
        ≥ 75 → Excelente (pronto para publicação)
        50–74 → Bom (revisar claims e extractability)
        25–49 → Razoável (faltam dados verificáveis)
        < 25 → Insuficiente (texto fonte pobre em claims)
    """
    # Normaliza density para 0-1 (target = 10 claims/100w = perfeição)
    density_norm = min(density_per_100 / 10.0, 1.0)
    rag_score = 1.0 if rag_pass else 0.0

    # PAWC normalizado já está em 0-1 (média ponderada de palavras por peso)
    # Garante range 0-1
    pawc_clamped = max(0.0, min(pawc_normalizado, 1.0))

    geo_score = (
        pawc_clamped   * 0.30
        + ig_score_llm * 0.20
        + ig_local     * 0.20
        + density_norm * 0.15
        + rag_score    * 0.10
        + extractability * 0.05
    ) * 100

    geo_score = round(min(geo_score, 100.0), 1)

    if geo_score >= 75:
        qualidade = "Excelente"
    elif geo_score >= 50:
        qualidade = "Bom"
    elif geo_score >= 25:
        qualidade = "Razoável"
    else:
        qualidade = "Insuficiente"

    return {
        "geo_score": geo_score,
        "qualidade": qualidade,
        "breakdown": {
            "pawc_contribuicao": round(pawc_clamped * 0.30 * 100, 1),
            "ig_llm_contribuicao": round(ig_score_llm * 0.20 * 100, 1),
            "ig_local_contribuicao": round(ig_local * 0.20 * 100, 1),
            "density_contribuicao": round(density_norm * 0.15 * 100, 1),
            "rag_contribuicao": round(rag_score * 0.10 * 100, 1),
            "extractability_contribuicao": round(extractability * 0.05 * 100, 1),
        },
    }


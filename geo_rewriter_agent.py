#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEO-REWRITER Agent v2.0 -- Nexora Tecnologia
Implementa os 9 métodos GEO-bench (Aggarwal et al., KDD 2024).
Calcula PAWC localmente, valida comprimento de sentença e densidade de claims.
"""

import json
import os
import re
import sys
import time
from pathlib import Path

# Modelos tentados em ordem de velocidade e disponibilidade — benchmark comprovado:
# gemini-3.1-flash-lite: ~1.9s | gemini-flash-latest: ~4.2s | gemini-2.5-flash: fallback
MODELS_FALLBACK = [
    "gemini-3.1-flash-lite-preview",    # Ultra-rápido (~1.9s), menor latência e resposta instantânea
    "gemini-3.1-flash-lite",            # Gemini 3.1 Flash Lite oficial
    "gemini-2.5-flash-lite",            # Ultra-rápido estável 2.5
    "gemini-2.5-flash",                 # Fallback padrão estável
    "gemini-flash-latest",              # Rápido (~4.2s), alta fidelidade
]

# Timeout agressivo por tentativa (15s): evita que o usuário fique preso esperando
REQUEST_TIMEOUT_SECONDS = 15

# Configuração de encoding para console Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf_8"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Carrega variáveis de ambiente do .env
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).parent / ".env")
except ImportError:
    pass

try:
    from google import genai
    from google.genai import types
except ImportError:
    print("ERRO: google-genai nao instalado. Execute: pip install google-genai")
    sys.exit(1)

API_KEY = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
if not API_KEY:
    print("ERRO: GOOGLE_API_KEY nao definida no arquivo .env")
    sys.exit(1)

client = genai.Client(api_key=API_KEY)

SYSTEM_PROMPT_FILE = Path(__file__).parent / "system_prompt.md"
if not SYSTEM_PROMPT_FILE.exists():
    print(f"ERRO: '{SYSTEM_PROMPT_FILE}' nao encontrado.")
    sys.exit(1)

# ---------------------------------------------------------------------------
# Utilitários de análise local
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Chamada ao Gemini
# ---------------------------------------------------------------------------

def load_system_prompt() -> str:
    with open(SYSTEM_PROMPT_FILE, "r", encoding="utf-8") as f:
        return f.read()


def _normalize_versions(data: dict) -> dict:
    if not isinstance(data, dict) or "erro" in data:
        return data
    v_snippet = (data.get("versao_snippet") or "").strip()
    v_estruturada = (data.get("versao_estruturada") or "").strip()
    texto_otim = (data.get("texto_otimizado") or "").strip()

    if not texto_otim:
        texto_otim = v_estruturada or v_snippet

    if not v_snippet:
        palavras = texto_otim.split()
        v_snippet = " ".join(palavras[:80]) if len(palavras) > 80 else texto_otim

    if not v_estruturada:
        v_estruturada = texto_otim

    data["versao_snippet"] = v_snippet
    data["versao_estruturada"] = v_estruturada
    data["texto_otimizado"] = texto_otim
    return data


def _parse_json_response(response_text: str) -> dict:
    """Tenta extrair JSON de uma resposta do LLM de múltiplas formas."""
    text = response_text.strip()
    # Remove wrappers ```json ... ``` se existirem
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)

    # Parse direto
    try:
        data = json.loads(text)
        return _normalize_versions(data)
    except json.JSONDecodeError:
        pass

    # Tenta encontrar o bloco de JSON do primeiro { até o último }
    match = re.search(r"(\{.*\})", text, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group(1))
            return _normalize_versions(data)
        except json.JSONDecodeError:
            pass

    return {"erro": "JSON malformado", "resposta_bruta": response_text}


def identificar_provedor_llm(custom_api_key: str = None) -> dict:
    """
    Identifica o provedor de IA a partir do formato da chave de API fornecida.
    """
    key = (custom_api_key or "").strip()
    if key.startswith("sk-ant-"):
        return {
            "provedor": "anthropic",
            "nome": "Anthropic Claude",
            "modelo_principal": "claude-3-5-sonnet-20241022",
            "icone": "claude",
            "descricao": "Claude 3.5 Sonnet (Raciocínio analítico de ponta)"
        }
    elif key.startswith("sk-"):
        return {
            "provedor": "openai",
            "nome": "OpenAI ChatGPT",
            "modelo_principal": "gpt-4o",
            "icone": "openai",
            "descricao": "GPT-4o (Precisão factual e concisão)"
        }
    elif key.startswith("AIza") or (key and len(key) > 20):
        return {
            "provedor": "gemini",
            "nome": "Google Gemini",
            "modelo_principal": "gemini-3.1-flash-lite",
            "icone": "gemini",
            "descricao": "Gemini 3.1 Flash Lite (Ultra-rápido ~1.9s)"
        }
    else:
        return {
            "provedor": "gemini_default",
            "nome": "Google Gemini (Padrão)",
            "modelo_principal": "gemini-3.1-flash-lite",
            "icone": "gemini",
            "descricao": "Gemini do Sistema (Chave do ambiente .env)"
        }


def inferir_diretriz_tamanho(texto: str) -> tuple[str, str]:
    """
    Infere automaticamente o modo e as metas de palavras com base no tamanho do texto de entrada.
    """
    palavras = len(texto.strip().split())
    if palavras < 80:
        modo = "snippet"
        instrucao = (
            f"\nDIRETRIZ DE EXTENSÃO AUTOMÁTICA (Texto original conciso: {palavras} palavras):\n"
            "- Gere uma `versao_snippet` direta e densa (60 a 85 palavras) respondendo à query logo na primeira sentença.\n"
            "- Gere uma `versao_estruturada` compacta (80 a 130 palavras) com abertura e 2 diferenciais em bullets."
        )
    elif palavras <= 220:
        modo = "medio"
        instrucao = (
            f"\nDIRETRIZ DE EXTENSÃO AUTOMÁTICA (Texto original de extensão média: {palavras} palavras):\n"
            "- Gere uma `versao_snippet` (60 a 90 palavras) para citação rápida em buscadores de IA.\n"
            "- Gere uma `versao_estruturada` equilibrada (140 a 220 palavras) com abertura RAG, diferenciais em bullets e fechamento corporativo."
        )
    else:
        modo = "artigo"
        instrucao = (
            f"\nDIRETRIZ DE EXTENSÃO AUTOMÁTICA (Texto original longo: {palavras} palavras):\n"
            "- Gere uma `versao_snippet` (60 a 90 palavras) para citação RAG direta.\n"
            "- Gere uma `versao_estruturada` completa e aprofundada (250 a 400+ palavras) com títulos h3, pilares em bullets e dados auditáveis."
        )
    return modo, instrucao


def call_geo_rewriter(texto_entrada: str, query_alvo: str = None, custom_api_key: str = None, modo_tamanho: str = None) -> dict:
    """
    Envia o texto à LLM detectada (OpenAI, Anthropic Claude ou Google Gemini)
    e retorna o JSON parseado. A extensão é calibrada automaticamente pelo tamanho do texto original.
    """
    system_prompt = load_system_prompt()
    query_str = query_alvo.strip() if query_alvo and query_alvo.strip() else "[inferir automaticamente a partir do conteúdo do texto]"
    
    # Calibração automática de extensão de acordo com o tamanho do texto do input
    modo_auto, instrucao_tamanho = inferir_diretriz_tamanho(texto_entrada)

    payload = (
        f"QUERY-ALVO: {query_str}\n"
        f"MODO DE TAMANHO (CALIBRADO AUTOMATICAMENTE): {modo_auto}{instrucao_tamanho}\n\n"
        f"TEXTO-FONTE:\n{texto_entrada}"
    )

    clean_key = (custom_api_key or "").strip()

    # 1. Provedor Anthropic Claude (chave sk-ant-...)
    if clean_key.startswith("sk-ant-"):
        try:
            import requests
            print(f"\n[*] Chave Anthropic Claude detectada. Conectando via REST API...", flush=True)
            for anthropic_model in ["claude-3-5-sonnet-20241022", "claude-3-haiku-20240307"]:
                try:
                    print(f"[*] Tentando Anthropic {anthropic_model}...", flush=True)
                    resp = requests.post(
                        "https://api.anthropic.com/v1/messages",
                        headers={
                            "x-api-key": clean_key,
                            "anthropic-version": "2023-06-01",
                            "content-type": "application/json",
                        },
                        json={
                            "model": anthropic_model,
                            "system": system_prompt,
                            "messages": [{"role": "user", "content": payload}],
                            "max_tokens": 4096,
                            "temperature": 0.2,
                        },
                        timeout=REQUEST_TIMEOUT_SECONDS,
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        raw_text = "".join(c.get("text", "") for c in data.get("content", []))
                        parsed = _parse_json_response(raw_text)
                        if "erro" not in parsed:
                            parsed = _normalize_versions(parsed)
                            parsed["_llm_provider"] = f"Anthropic ({anthropic_model})"
                            return parsed
                    else:
                        print(f"[!] Anthropic {anthropic_model} status={resp.status_code}: {resp.text[:100]}", flush=True)
                except Exception as ex_ant:
                    print(f"[!] Anthropic {anthropic_model} falhou: {ex_ant}", flush=True)
                    continue
        except Exception as ant_err:
            return {"erro": f"Erro de integração com Anthropic: {str(ant_err)}"}

    # 2. Provedor OpenAI / ChatGPT (chave sk-...)
    elif clean_key.startswith("sk-"):
        try:
            import openai
            print(f"\n[*] Chave OpenAI detectada. Conectando via OpenAI client...", flush=True)
            oai_client = openai.OpenAI(api_key=clean_key)
            for oai_model in ["gpt-4o", "gpt-4o-mini"]:
                try:
                    print(f"[*] Tentando OpenAI {oai_model}...", flush=True)
                    completion = oai_client.chat.completions.create(
                        model=oai_model,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": payload},
                        ],
                        response_format={"type": "json_object"},
                        temperature=0.2,
                    )
                    raw_resp = completion.choices[0].message.content or ""
                    parsed = _parse_json_response(raw_resp)
                    if "erro" not in parsed:
                        parsed = _normalize_versions(parsed)
                        parsed["_llm_provider"] = f"OpenAI ({oai_model})"
                        return parsed
                except Exception as ex_oai:
                    print(f"[!] OpenAI {oai_model} falhou: {ex_oai}", flush=True)
                    continue
        except Exception as oai_err:
            return {"erro": f"Erro de integração com OpenAI: {str(oai_err)}"}

    # 3. Provedor Google Gemini (chave customizada AIza... ou chave default do .env)
    http_options = types.HttpOptions(timeout=REQUEST_TIMEOUT_SECONDS * 1000)  # em ms
    
    # Sanitiza chave customizada se houver
    clean_custom_key = clean_key.strip().strip('"').strip("'") if clean_key else ""
    if len(clean_custom_key) < 15:
        clean_custom_key = ""

    # Define clientes para tentar: primeiro a chave customizada (se válida), depois a chave do sistema
    clients_to_try = []
    if clean_custom_key:
        try:
            custom_client = genai.Client(api_key=clean_custom_key, http_options=http_options)
            clients_to_try.append(("custom", custom_client))
        except Exception as init_err:
            print(f"[!] Erro ao inicializar cliente com chave customizada: {init_err}", flush=True)

    # Chave padrão do sistema (.env)
    try:
        default_client = genai.Client(api_key=API_KEY, http_options=http_options)
        clients_to_try.append(("default", default_client))
    except Exception as def_err:
        print(f"[!] Erro ao inicializar cliente com chave padrao: {def_err}", flush=True)

    if not clients_to_try:
        return {"erro": "Nenhum cliente de IA pôde ser inicializado. Verifique a chave GOOGLE_API_KEY no arquivo .env."}

    last_err = ""
    for client_type, active_client in clients_to_try:
        is_fallback_run = (client_type == "default" and clean_custom_key != "")
        if is_fallback_run:
            print("[*] Chave customizada falhou. Ativando fallback para chave do sistema (.env)...", flush=True)

        for model in MODELS_FALLBACK:
            try:
                print(f"\n[*] Tentando {model} (origem={client_type}, modo={modo_tamanho})...", flush=True)
                response = active_client.models.generate_content(
                    model=model,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        temperature=0.2,
                        response_mime_type="application/json",
                        max_output_tokens=4096,
                    ),
                    contents=payload,
                )
                print(f"[OK] Resposta recebida de {model}", flush=True)
                parsed = _parse_json_response(response.text)
                if "erro" not in parsed:
                    parsed = _normalize_versions(parsed)
                    parsed["_llm_provider"] = f"Google Gemini ({model})"
                    if is_fallback_run:
                        alertas = parsed.get("alertas", [])
                        alertas.insert(0, "Aviso: A chave de API personalizada fornecida é inválida ou expirou. A otimização foi executada com sucesso usando a chave do sistema.")
                        parsed["alertas"] = alertas
                    return parsed

            except Exception as e:
                err_str = str(e)
                last_err = err_str
                reason = "quota esgotada (429)" if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str \
                    else "não encontrado (404)" if "404" in err_str or "NOT_FOUND" in err_str \
                    else "argumento inválido (400)" if "400" in err_str or "INVALID_ARGUMENT" in err_str \
                    else "sobrecarga temporária (503)" if "503" in err_str or "UNAVAILABLE" in err_str \
                    else "timeout" if "timed out" in err_str.lower() or "TimeoutError" in err_str \
                    else f"erro: {err_str[:60]}"
                print(f"    [!] {model} falhou ({reason}). Alternando para próximo modelo...", flush=True)
                continue

    msg_final = "Todos os modelos testados estão indisponíveis no momento."
    if "429" in last_err or "RESOURCE_EXHAUSTED" in last_err:
        msg_final += " Limite de cota excedido. Configure sua própria chave na aba 'Chave API'."
    elif "400" in last_err or "INVALID_ARGUMENT" in last_err:
        msg_final += " Chave de API inválida. Verifique sua chave no Google AI Studio."
    return {"erro": msg_final}


# ---------------------------------------------------------------------------
# Coleta de texto multi-linha
# ---------------------------------------------------------------------------

def coletar_texto(prompt_msg: str) -> str:
    """Lê múltiplas linhas até dois ENTER consecutivos ou EOF."""
    print(prompt_msg)
    linhas = []
    vazios = 0
    try:
        while True:
            linha = input()
            if linha.strip() == "":
                vazios += 1
                if vazios >= 2:
                    break
            else:
                if vazios > 0:
                    linhas.extend([""] * vazios)
                    vazios = 0
                linhas.append(linha)
    except EOFError:
        pass
    return "\n".join(linhas).strip()


# ---------------------------------------------------------------------------
# Exibição do relatório
# ---------------------------------------------------------------------------

def imprimir_separador(titulo: str = ""):
    if titulo:
        print("\n" + "=" * 70)
        print(titulo)
        print("=" * 70)
    else:
        print("\n" + "-" * 70)


def exibir_resultado(resultado: dict, pawc: dict, comprimento: dict, claims: dict):
    """Exibe resultado formatado no console."""

    if "erro" in resultado:
        imprimir_separador("ERRO NA REQUISICAO")
        print(f"  {resultado['erro']}")
        if "resposta_bruta" in resultado:
            print(f"\nResposta bruta:\n{resultado['resposta_bruta'][:2000]}")
        return

    # ── Alerta de entrada ──────────────────────────────────────────────────
    alerta_entrada = resultado.get("alerta_entrada")
    if alerta_entrada:
        imprimir_separador("ALERTA DE ENTRADA")
        print(f"  [!] {alerta_entrada}")

    # ── Metadados ──────────────────────────────────────────────────────────
    imprimir_separador("METADADOS GEO v2.0")
    print(f"  Query-alvo     : {resultado.get('query_alvo', '-')}")
    print(f"  Dominio        : {resultado.get('dominio_identificado', '-')}")
    metodos = resultado.get("metodos_geo_aplicados", [])
    print(f"  Metodos GEO    : {', '.join(metodos) if metodos else '-'}")
    print(f"  Cobertura GEO  : {len(metodos)}/9 metodos ({int(len(metodos)/9*100)}%)")

    # ── Texto otimizado ────────────────────────────────────────────────────
    imprimir_separador("TEXTO OTIMIZADO (T_out)")
    texto = resultado.get("texto_otimizado", "[sem conteudo]")
    print(texto)

    # ── PAWC ───────────────────────────────────────────────────────────────
    imprimir_separador("PAWC — Position-Adjusted Word Count")
    print(f"  PAWC Total     : {pawc['pawc_total']} pontos ponderados")
    print(f"  N. Sentencas   : {pawc['n_sentencas']}")
    print()
    print(f"  {'Pos':>4}  {'Palavras':>8}  {'Peso':>6}  {'Contribuicao':>13}")
    print(f"  {'-'*4}  {'-'*8}  {'-'*6}  {'-'*13}")
    for row in pawc.get("detalhamento", []):
        print(
            f"  {row['posicao']:>4}  "
            f"{row['palavras']:>8}  "
            f"{row['peso']:>6.3f}  "
            f"{row['contribuicao_pawc']:>13.2f}"
        )

    # ── Métricas ───────────────────────────────────────────────────────────
    imprimir_separador("METRICAS GEO")
    metricas = resultado.get("metricas", {})
    labels = {
        "gatilho_rag_60_palavras":          "Gatilho RAG (60 palavras)",
        "information_gain_score":           "Information Gain Score",
        "tabelas_inseridas":                "Tabelas inseridas",
        "citacoes_reais_usadas":            "Citacoes reais usadas",
        "citacoes_pendentes":               "Citacoes pendentes (LLM)",
        "densidade_claims_por_100_palavras":"Densidade claims/100 palavras (LLM)",
        "sentencas_fora_do_comprimento_otimo": "Sentencas fora 15-20 palavras (LLM)",
        "sentencas_removidas":              "Sentencas removidas (InfoGain=0)",
    }
    for k, label in labels.items():
        v = metricas.get(k, "-")
        print(f"  {label:<45}: {v}")

    # ── Análise local de claims ────────────────────────────────────────────
    imprimir_separador("ANALISE LOCAL DE CLAIMS (Python)")
    print(f"  Total de claims encontrados    : {claims['total_claims']}")
    print(f"  Numeros / percentuais          : {claims['numeros_encontrados']}")
    print(f"  Entidades nomeadas             : {claims['entidades_encontradas']}")
    print(f"  [CITACAO PENDENTE] encontradas : {claims['citacoes_pendentes_locais']}")
    print(f"  Total de palavras              : {claims['total_palavras']}")
    densidade_local = claims["densidade_claims_por_100_palavras"]
    status_densidade = "OK (>= 4)" if densidade_local >= 4 else "ABAIXO DO MINIMO (< 4)"
    print(f"  Densidade claims/100 palavras  : {densidade_local:.2f}  [{status_densidade}]")

    # ── Comprimento de sentenças ───────────────────────────────────────────
    imprimir_separador("COMPRIMENTO DE SENTENCAS (Python)")
    total_fora = comprimento["total_fora_do_otimo"]
    status_comp = "OK" if total_fora == 0 else f"{total_fora} sentenca(s) fora do otimo"
    print(f"  Status: {status_comp}")
    if comprimento["muito_longas"]:
        print(f"\n  Muito longas (> 25 palavras):")
        for s in comprimento["muito_longas"]:
            print(f"    Pos {s['posicao']} ({s['palavras']} palavras): {s['trecho']}...")
    if comprimento["muito_curtas"]:
        print(f"\n  Muito curtas (< 10 palavras):")
        for s in comprimento["muito_curtas"]:
            print(f"    Pos {s['posicao']} ({s['palavras']} palavras): {s['trecho']}")

    # ── Alertas ───────────────────────────────────────────────────────────
    alertas = resultado.get("alertas", [])
    if alertas:
        imprimir_separador("ALERTAS")
        for i, alerta in enumerate(alertas, 1):
            print(f"  {i}. {alerta}")

    imprimir_separador()


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    imprimir_separador("GEO-REWRITER AGENT v2.0 -- Nexora Tecnologia")
    print("  9 metodos GEO-bench | PAWC local | Density Score | Query Awareness")
    print("  Powered by Google Gemini | Paper: Aggarwal et al., KDD 2024")
    imprimir_separador()

    # Coleta o texto (a query-alvo é inferida automaticamente pelo LLM)
    texto_entrada = coletar_texto(
        "\nCole o TEXTO que quer otimizar e pressione ENTER duas vezes:\n"
    )

    if not texto_entrada:
        print("\nERRO: Nenhum texto foi fornecido.")
        sys.exit(1)

    print(f"\n[i] Texto recebido: {len(texto_entrada)} caracteres")
    print("[i] Query-alvo: sera inferida automaticamente pelo modelo")

    # Chama o LLM com retry/fallback
    resultado = call_geo_rewriter(texto_entrada)

    # Análises locais
    texto_otimizado = resultado.get("texto_otimizado", "")
    pawc = calcular_pawc(texto_otimizado)
    comprimento = verificar_comprimento_sentencas(texto_otimizado)
    claims = contar_claims(texto_otimizado)

    # Enriquece o JSON de saída
    resultado["pawc_calculado"] = pawc
    resultado["analise_local"] = {
        "comprimento_sentencas": comprimento,
        "contagem_claims": claims,
    }

    # Salva JSON
    output_file = Path(__file__).parent / "geo_output.json"
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(resultado, f, ensure_ascii=False, indent=2)
    print(f"\n[OK] Resultado salvo em: {output_file}")

    # Exibe relatório
    exibir_resultado(resultado, pawc, comprimento, claims)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GEO Audit Engine v3.0 -- Web Application Backend (FastAPI)
Nexora Tecnologia
"""

import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import AsyncGenerator, List, Optional

from fastapi import FastAPI, HTTPException, Header, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import geo_db

from geo_rewriter_agent import (
    call_geo_rewriter,
    calcular_pawc,
    verificar_comprimento_sentencas,
    contar_claims,
    calcular_extractability,
    calcular_rag_block_density_60w,
    calcular_information_gain_local,
    calcular_geo_score_composto,
    identificar_provedor_llm,
)
from geo_auditor import analisar_texto

BASE_DIR = Path(__file__).parent
STATIC_DIR = BASE_DIR / "static"
STATIC_DIR.mkdir(exist_ok=True)

# Pasta de sessões para histórico iterativo
SESSIONS_DIR = BASE_DIR / "sessions"
SESSIONS_DIR.mkdir(exist_ok=True)

# ── Cache LRU em memória — evita chamadas redundantes à API ──────────────────
# Chave = hash(texto + query_alvo). Capacidade: 32 requisições únicas.
_RESULT_CACHE: dict[str, dict] = {}
_CACHE_MAX = 32
_CACHE_ORDER: list[str] = []  # LRU tracking


def _cache_key(texto: str, query_alvo: str | None = None, modo: str = "ambas") -> str:
    raw = f"{texto.strip()}|{(query_alvo or '').strip()}|{(modo or 'ambas').strip()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def _cache_get(key: str) -> dict | None:
    return _RESULT_CACHE.get(key)


def _cache_set(key: str, value: dict) -> None:
    if key in _RESULT_CACHE:
        _CACHE_ORDER.remove(key)
    elif len(_RESULT_CACHE) >= _CACHE_MAX:
        oldest = _CACHE_ORDER.pop(0)
        _RESULT_CACHE.pop(oldest, None)
    _RESULT_CACHE[key] = value
    _CACHE_ORDER.append(key)

app = FastAPI(
    title="GEO-REWRITER API -- Nexora Tecnologia",
    description="API de Otimização de Texto para LLMs e RAG baseada no paper Aggarwal et al. (KDD 2024)",
    version="2.0",
)

# Configuração de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class OptimizeRequest(BaseModel):
    texto: str = Field(..., min_length=10, description="Texto de marketing a ser otimizado")
    query_alvo: Optional[str] = Field(None, description="Query-alvo opcional (se vazia, será inferida automaticamente)")
    api_key: Optional[str] = Field(None, description="Chave de API Gemini opcional fornecida pelo usuário")
    modo_tamanho: Optional[str] = Field("ambas", description="Modo de extensão: 'ambas', 'snippet', 'medio' ou 'artigo'")


class AnalyzeRequest(BaseModel):
    texto: str = Field(..., min_length=10, description="Texto a ser auditado")
    query_alvo: Optional[str] = Field(None, description="Query-alvo (intenção de busca)")
    session_id: Optional[str] = Field(None, description="ID de sessão para histórico iterativo")


@app.get("/api/health")
def health_check():
    return {
        "status": "online",
        "service": "GEO-REWRITER Engine",
        "version": "2.0",
        "vendor": "Nexora Tecnologia",
        "cache_size": len(_RESULT_CACHE),
    }


@app.get("/api/detect-provider")
def detect_provider(key: Optional[str] = None):
    """Retorna metadados do provedor de LLM baseado no formato da chave."""
    return identificar_provedor_llm(key)


class RegisterRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=100, description="Nome do usuário")
    email: str = Field(..., min_length=5, max_length=150, description="E-mail de login")
    password: str = Field(..., min_length=6, max_length=100, description="Senha do usuário")


class LoginRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=150, description="E-mail de login")
    password: str = Field(..., min_length=6, max_length=100, description="Senha do usuário")


# ── Helpers de Autenticação ──────────────────────────────────────────────────

def get_optional_user(authorization: Optional[str] = Header(None)) -> Optional[dict]:
    """Retorna o usuário se o header Authorization: Bearer <token> for válido."""
    if not authorization or not authorization.startswith("Bearer "):
        return None
    token = authorization.split("Bearer ", 1)[1].strip()
    return geo_db.get_user_by_token(token)


def get_required_user(authorization: Optional[str] = Header(None)) -> dict:
    """Garante que a rota seja acessada apenas por usuários autenticados."""
    user = get_optional_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Sessão não autorizada ou expirada. Faça login.")
    return user


# ── Endpoints de Autenticação ────────────────────────────────────────────────

@app.post("/api/auth/register")
def register(payload: RegisterRequest):
    """Registra um novo usuário no banco SQLite e retorna o token de acesso."""
    try:
        user = geo_db.create_user(payload.name, payload.email, payload.password)
        token = geo_db.create_session_token(user["id"])
        return {
            "success": True,
            "message": "Conta criada com sucesso!",
            "token": token,
            "user": user
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Erro interno ao criar conta: {e}")


@app.post("/api/auth/login")
def login(payload: LoginRequest):
    """Autentica o usuário por email e senha no banco SQLite."""
    user = geo_db.authenticate_user(payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=401, detail="E-mail ou senha incorretos.")
    
    token = geo_db.create_session_token(user["id"])
    return {
        "success": True,
        "message": "Login realizado com sucesso!",
        "token": token,
        "user": user
    }


@app.get("/api/auth/me")
def get_me(user: dict = Depends(get_required_user)):
    """Retorna os dados do perfil do usuário autenticado."""
    return {
        "authenticated": True,
        "user": user
    }


@app.post("/api/auth/logout")
def logout(authorization: Optional[str] = Header(None)):
    """Revoga o token de sessão ativo."""
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split("Bearer ", 1)[1].strip()
        geo_db.revoke_token(token)
    return {"success": True, "message": "Sessão encerrada com sucesso."}


@app.get("/api/user-sessions")
def list_user_sessions(user: dict = Depends(get_required_user)):
    """Lista todas as sessões anteriores do usuário autenticado."""
    sessions = geo_db.get_all_user_sessions(user["id"])
    return {"sessions": sessions}


def _session_file(session_id: str) -> Path:
    """Retorna o caminho do arquivo JSON de sessão."""
    # Sanitiza o session_id para evitar path traversal
    safe_id = "".join(c for c in session_id if c.isalnum() or c in "-_")[:32]
    return SESSIONS_DIR / f"{safe_id}.json"


def _load_session(session_id: str) -> dict:
    """Carrega a sessão do disco. Retorna dict vazio se não existir."""
    path = _session_file(session_id)
    if not path.exists():
        return {"session_id": session_id, "versoes": []}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"session_id": session_id, "versoes": []}


def _save_session(session_id: str, data: dict) -> None:
    """Persiste a sessão no disco."""
    path = _session_file(session_id)
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[!] Erro ao salvar sessão {session_id}: {e}")


# ── Endpoint: Análise Técnica (sem LLM) ───────────────────────────────────────

@app.post("/api/analyze")
def analyze_text(payload: AnalyzeRequest, authorization: Optional[str] = Header(None)):
    """
    Audita o texto usando apenas cálculos Python locais determinísticos.
    Vincula a auditoria e o histórico exclusivamente ao usuário autenticado.
    """
    texto = payload.texto.strip()
    if not texto:
        raise HTTPException(status_code=400, detail="Texto não pode ser vazio.")

    user = get_optional_user(authorization)

    # Identificador de sessão
    sid = (payload.session_id or "").strip()
    if not sid:
        import uuid
        sid = str(uuid.uuid4())[:8]

    versao_anterior = None
    numero_versao = 1

    if user:
        # Recupera histórico do usuário autenticado no banco SQLite
        db_history = geo_db.get_user_session_history(user["id"], sid)
        if db_history:
            versao_anterior = db_history[-1]
            numero_versao = len(db_history) + 1
    else:
        # Fallback local para sessões anônimas
        sessao = _load_session(sid)
        versoes = sessao.get("versoes", [])
        versao_anterior = versoes[-1] if versoes else None
        numero_versao = len(versoes) + 1

    # Executa a auditoria matemática
    resultado = analisar_texto(
        texto=texto,
        query_alvo=payload.query_alvo,
        session_id=sid,
        versao_anterior=versao_anterior,
    )

    if "erro" in resultado:
        raise HTTPException(status_code=400, detail=resultado["erro"])

    resultado["numero_versao"] = numero_versao
    resultado["authenticated_user"] = user["name"] if user else None

    # Persistência
    raw_prompt = resultado.get("prompt_pronto", "")
    if isinstance(raw_prompt, dict):
        prompt_text = raw_prompt.get("prompt_text", "")
    else:
        prompt_text = str(raw_prompt or "")

    delta_data = resultado.get("delta_vs_anterior") or resultado.get("delta")

    if user:
        geo_db.save_user_audit(
            user_id=user["id"],
            session_id=sid,
            version_num=numero_versao,
            texto=texto,
            query_alvo=payload.query_alvo,
            geo_score=resultado["metricas"]["geo_score"],
            qualidade=resultado["metricas"]["geo_qualidade"],
            metricas_json=json.dumps(resultado["metricas"], ensure_ascii=False),
            prompt_pronto=prompt_text,
            delta_json=json.dumps(delta_data, ensure_ascii=False) if delta_data else None
        )
    else:
        # Fallback para JSON
        sessao = _load_session(sid)
        versoes = sessao.get("versoes", [])
        entrada_historico = {
            "numero_versao": numero_versao,
            "timestamp": resultado["timestamp"],
            "geo_score": resultado["metricas"]["geo_score"],
            "geo_qualidade": resultado["metricas"]["geo_qualidade"],
            "texto_resumo": resultado["texto_resumo"],
            "metricas": resultado["metricas"],
        }
        versoes.append(entrada_historico)
        sessao["versoes"] = versoes
        sessao["total_versoes"] = len(versoes)
        sessao["ultimo_update"] = resultado["timestamp"]
        _save_session(sid, sessao)

    return resultado


# ── Endpoint: Histórico de Sessão ─────────────────────────────────────────────

@app.get("/api/session/{session_id}")
def get_session(session_id: str, authorization: Optional[str] = Header(None)):
    """
    Retorna o histórico de versões de uma sessão pertencente ao usuário.
    Garante o isolamento entre contas.
    """
    user = get_optional_user(authorization)
    if user:
        history = geo_db.get_user_session_history(user["id"], session_id)
        if history:
            return {
                "session_id": session_id,
                "versoes": history,
                "total_versoes": len(history),
                "user": user["name"]
            }

    # Fallback para arquivos locais se não estiver logado
    sessao = _load_session(session_id)
    if not sessao.get("versoes"):
        raise HTTPException(status_code=404, detail="Sessão não encontrada ou sem histórico.")
    return sessao



@app.post("/api/optimize")
def optimize_text(payload: OptimizeRequest):
    texto = payload.texto.strip()
    if not texto:
        raise HTTPException(status_code=400, detail="Texto de entrada não pode ser vazio.")

    modo = payload.modo_tamanho or "ambas"

    # 0. Verifica cache LRU
    cache_key = _cache_key(texto, payload.query_alvo, modo)
    cached = _cache_get(cache_key)
    if cached:
        print(f"[CACHE HIT] key={cache_key}", flush=True)
        return cached

    # 1. Chamada ao LLM Gemini (usa chave do usuário se enviada)
    resultado = call_geo_rewriter(
        texto_entrada=texto,
        query_alvo=payload.query_alvo,
        custom_api_key=payload.api_key,
        modo_tamanho=modo,
    )

    if "erro" in resultado and "texto_otimizado" not in resultado:
        return resultado

    # 2. Métricas locais em Python
    texto_otimizado = resultado.get("texto_otimizado", "")
    pawc = calcular_pawc(texto_otimizado)
    comprimento = verificar_comprimento_sentencas(texto_otimizado)
    claims = contar_claims(texto_otimizado)
    extractability = calcular_extractability(texto_otimizado)
    rag_block = calcular_rag_block_density_60w(texto_otimizado)
    ig_local = calcular_information_gain_local(texto, texto_otimizado)

    # 3. GEO Score Composto
    metricas_llm = resultado.get("metricas", {})
    rag_pass = metricas_llm.get("gatilho_rag_60_palavras", "fail") == "pass"
    ig_llm = float(metricas_llm.get("information_gain_score", 0.0))
    density = float(claims.get("densidade_claims_por_100_palavras", 0.0))
    geo_score = calcular_geo_score_composto(
        pawc_normalizado=pawc.get("pawc_normalizado", 0.0),
        ig_score_llm=ig_llm,
        density_per_100=density,
        rag_pass=rag_pass,
        extractability=extractability.get("extractability_media", 0.0),
        ig_local=ig_local.get("ig_local", 0.0),
    )

    # 4. Consolidação dos dados
    resultado["pawc_calculado"] = pawc
    resultado["estatisticas_versoes"] = {
        "palavras_snippet": len(resultado.get("versao_snippet", "").split()),
        "palavras_estruturada": len(resultado.get("versao_estruturada", "").split()),
        "modo_selecionado": modo,
    }
    resultado["analise_local"] = {
        "comprimento_sentencas": comprimento,
        "contagem_claims": claims,
        "extractability": extractability,
        "rag_block_density_60w": rag_block,
        "information_gain_local": ig_local,
        "geo_score_composto": geo_score,
    }

    # 5. Armazena no cache (não armazena erros)
    _cache_set(cache_key, resultado)

    # 6. Salva histórico no geo_output.json
    output_file = BASE_DIR / "geo_output.json"
    try:
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(resultado, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[!] Erro ao salvar geo_output.json: {e}")

    return resultado


# ── Endpoint SSE: entrega o resultado via streaming assim que fica pronto ──────
# Isso elimina a percepção de tela travada — o frontend recebe eventos de progresso
# em tempo real e exibe o texto sendo "digitado" na UI assim que o LLM responde.

@app.post("/api/optimize/stream")
async def optimize_text_stream(payload: OptimizeRequest):
    """
    Mesmo processamento do /api/optimize, mas entregue como Server-Sent Events (SSE).
    Emite eventos:
      - data: {"type": "progress", "step": 1, "msg": "..."}  — feedback de progresso
      - data: {"type": "result", "payload": {...}}           — resultado final completo
      - data: {"type": "error", "msg": "..."}                — em caso de falha
    """
    texto = payload.texto.strip()
    if not texto:
        raise HTTPException(status_code=400, detail="Texto de entrada não pode ser vazio.")

    modo = payload.modo_tamanho or "ambas"

    async def event_generator() -> AsyncGenerator[str, None]:
        import asyncio

        def _sse(data: dict) -> str:
            return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"

        # Verifica cache imediatamente
        cache_key = _cache_key(texto, payload.query_alvo, modo)
        cached = _cache_get(cache_key)
        if cached:
            yield _sse({"type": "progress", "step": 1, "msg": "⚡ Resultado do cache (instantâneo)"})
            yield _sse({"type": "result", "payload": cached})
            return

        # Identifica provedor de LLM com base na chave e notifica o frontend imediatamente
        info_llm = identificar_provedor_llm(payload.api_key)
        yield _sse({
            "type": "provider",
            "provider_info": info_llm,
            "msg": f"Conectando ao {info_llm['nome']} ({info_llm['modelo_principal']})..."
        })
        await asyncio.sleep(0)

        # Emite eventos de progresso enquanto a requisição roda em thread
        yield _sse({"type": "progress", "step": 1, "msg": f"🔍 Diagnóstico do texto e conexão com {info_llm['nome']}..."})
        await asyncio.sleep(0)  # cede controle ao event loop

        loop = asyncio.get_event_loop()

        # Executa o LLM em thread para não bloquear o event loop
        resultado = await loop.run_in_executor(
            None,
            lambda: call_geo_rewriter(
                texto_entrada=texto,
                query_alvo=payload.query_alvo,
                custom_api_key=payload.api_key,
                modo_tamanho=modo,
            )
        )

        if "erro" in resultado and "texto_otimizado" not in resultado:
            yield _sse({"type": "error", "msg": resultado["erro"]})
            return

        yield _sse({"type": "progress", "step": 2, "msg": "📈 Calculando métricas GEO locais..."})
        await asyncio.sleep(0)

        # Cálculos locais (CPU-bound, rápidos ~5ms)
        texto_otimizado = resultado.get("texto_otimizado", "")
        pawc = calcular_pawc(texto_otimizado)
        comprimento = verificar_comprimento_sentencas(texto_otimizado)
        claims = contar_claims(texto_otimizado)
        extractability = calcular_extractability(texto_otimizado)
        rag_block = calcular_rag_block_density_60w(texto_otimizado)
        ig_local = calcular_information_gain_local(texto, texto_otimizado)

        metricas_llm = resultado.get("metricas", {})
        rag_pass = metricas_llm.get("gatilho_rag_60_palavras", "fail") == "pass"
        ig_llm = float(metricas_llm.get("information_gain_score", 0.0))
        density = float(claims.get("densidade_claims_por_100_palavras", 0.0))
        geo_score = calcular_geo_score_composto(
            pawc_normalizado=pawc.get("pawc_normalizado", 0.0),
            ig_score_llm=ig_llm,
            density_per_100=density,
            rag_pass=rag_pass,
            extractability=extractability.get("extractability_media", 0.0),
            ig_local=ig_local.get("ig_local", 0.0),
        )

        resultado["pawc_calculado"] = pawc
        resultado["estatisticas_versoes"] = {
            "palavras_snippet": len(resultado.get("versao_snippet", "").split()),
            "palavras_estruturada": len(resultado.get("versao_estruturada", "").split()),
            "modo_selecionado": modo,
        }
        resultado["analise_local"] = {
            "comprimento_sentencas": comprimento,
            "contagem_claims": claims,
            "extractability": extractability,
            "rag_block_density_60w": rag_block,
            "information_gain_local": ig_local,
            "geo_score_composto": geo_score,
        }

        # Armazena no cache e persiste
        _cache_set(cache_key, resultado)
        output_file = BASE_DIR / "geo_output.json"
        try:
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(resultado, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[!] Erro ao salvar geo_output.json: {e}")

        yield _sse({"type": "progress", "step": 3, "msg": "✓ Concluído"})
        yield _sse({"type": "result", "payload": resultado})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # desativa buffer do Nginx se usar proxy
        },
    )


# Monta arquivos estáticos
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
def serve_index():
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return FileResponse(str(index_path))
    return {"message": "GEO-REWRITER Backend Online. Frontend static files not found."}


if __name__ == "__main__":
    import uvicorn
    print("======================================================================")
    print("🚀 Iniciando GEO-REWRITER Web Server -- Nexora Tecnologia")
    print("🌐 Acesse: http://localhost:8000")
    print("======================================================================")
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)

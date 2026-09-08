#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Módulo de Banco de Dados Local SQLite para Autenticação e Isolamento de Sessões
Nexora Tecnologia - GEO Audit Engine
"""

import hashlib
import json
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

DB_PATH = Path(__file__).parent / "geo_database.db"


def get_connection() -> sqlite3.Connection:
    """Cria e retorna uma conexão SQLite configurada."""
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    # Habilita chaves estrangeiras e modo WAL para alta performance concorrente
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def init_db() -> None:
    """Inicializa as tabelas do banco de dados caso não existam."""
    with get_connection() as conn:
        cursor = conn.cursor()

        # Tabela de Usuários
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
        """)

        # Tabela de Tokens de Autenticação
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS auth_tokens (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
        """)

        # Tabela de Auditorias Isoladas por Usuário
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS user_audits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_id TEXT NOT NULL,
                version_num INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                texto TEXT NOT NULL,
                query_alvo TEXT,
                geo_score REAL NOT NULL,
                qualidade TEXT NOT NULL,
                metricas_json TEXT NOT NULL,
                prompt_pronto TEXT NOT NULL,
                delta_json TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
        """)

        # Índices para consultas rápidas
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tokens_token ON auth_tokens(token);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_audits_user_session ON user_audits(user_id, session_id);")

        conn.commit()


# ── Criptografia de Senhas ───────────────────────────────────────────────────

def hash_password(password: str) -> tuple[str, str]:
    """Gera hash PBKDF2-HMAC-SHA256 com salt individual de 32 bytes."""
    salt = secrets.token_hex(16)
    pw_hash = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        iterations=300_000
    ).hex()
    return pw_hash, salt


def verify_password(password: str, salt: str, expected_hash: str) -> bool:
    """Verifica se a senha fornecida corresponde ao hash esperado."""
    pw_hash = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt.encode('utf-8'),
        iterations=300_000
    ).hex()
    return secrets.compare_digest(pw_hash, expected_hash)


# ── Operações de Usuários ────────────────────────────────────────────────────

def create_user(name: str, email: str, password: str) -> Dict[str, Any]:
    """Cria um novo usuário. Lança ValueError se o email já estiver cadastrado."""
    clean_email = email.strip().lower()
    clean_name = name.strip()
    
    if len(password) < 6:
        raise ValueError("A senha deve ter no mínimo 6 caracteres.")
    if not clean_email or "@" not in clean_email:
        raise ValueError("Endereço de e-mail inválido.")
    if not clean_name:
        raise ValueError("O nome é obrigatório.")

    pw_hash, salt = hash_password(password)
    now_iso = datetime.now(timezone.utc).isoformat()

    with get_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO users (name, email, password_hash, salt, created_at)
                VALUES (?, ?, ?, ?, ?)
            """, (clean_name, clean_email, pw_hash, salt, now_iso))
            conn.commit()
            user_id = cursor.lastrowid
            return {
                "id": user_id,
                "name": clean_name,
                "email": clean_email,
                "created_at": now_iso
            }
        except sqlite3.IntegrityError:
            raise ValueError("Este e-mail já está cadastrado no sistema.")


def authenticate_user(email: str, password: str) -> Optional[Dict[str, Any]]:
    """Autentica o usuário por email e senha. Retorna dados do usuário ou None."""
    clean_email = email.strip().lower()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (clean_email,))
        row = cursor.fetchone()
        if not row:
            return None
        
        if verify_password(password, row["salt"], row["password_hash"]):
            return {
                "id": row["id"],
                "name": row["name"],
                "email": row["email"],
                "created_at": row["created_at"]
            }
        return None


def create_session_token(user_id: int, days_valid: int = 30) -> str:
    """Gera um token de acesso de 64 caracteres e persiste no banco."""
    token = secrets.token_hex(32)
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=days_valid)
    
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO auth_tokens (token, user_id, created_at, expires_at)
            VALUES (?, ?, ?, ?)
        """, (token, user_id, now.isoformat(), expires.isoformat()))
        conn.commit()
    
    return token


def get_user_by_token(token: str) -> Optional[Dict[str, Any]]:
    """Recupera o usuário associado ao token se for válido e não expirado."""
    if not token:
        return None
        
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT u.id, u.name, u.email, u.created_at, t.expires_at
            FROM auth_tokens t
            JOIN users u ON u.id = t.user_id
            WHERE t.token = ?
        """, (token,))
        row = cursor.fetchone()
        if not row:
            return None
            
        expires_at = datetime.fromisoformat(row["expires_at"])
        if datetime.now(timezone.utc) > expires_at:
            # Token expirado, remove
            cursor.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))
            conn.commit()
            return None
            
        return {
            "id": row["id"],
            "name": row["name"],
            "email": row["email"],
            "created_at": row["created_at"]
        }


def revoke_token(token: str) -> None:
    """Invalida um token de autenticação (Logout)."""
    if not token:
        return
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM auth_tokens WHERE token = ?", (token,))
        conn.commit()


# ── Operações de Auditoria Isolada ───────────────────────────────────────────

def save_user_audit(
    user_id: int,
    session_id: str,
    version_num: int,
    texto: str,
    query_alvo: Optional[str],
    geo_score: float,
    qualidade: str,
    metricas_json: str,
    prompt_pronto: str,
    delta_json: Optional[str] = None
) -> Dict[str, Any]:
    """Salva uma rodada de auditoria vinculada exclusivamente ao user_id."""
    now_iso = datetime.now(timezone.utc).isoformat()
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO user_audits (
                user_id, session_id, version_num, created_at, texto,
                query_alvo, geo_score, qualidade, metricas_json, prompt_pronto, delta_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user_id, session_id, version_num, now_iso, texto,
            query_alvo, geo_score, qualidade, metricas_json, prompt_pronto, delta_json
        ))
        conn.commit()
        audit_id = cursor.lastrowid

    return {
        "id": audit_id,
        "user_id": user_id,
        "session_id": session_id,
        "version_num": version_num,
        "created_at": now_iso
    }


def get_user_session_history(user_id: int, session_id: str) -> List[Dict[str, Any]]:
    """Recupera todas as versões da sessão pertencentes a este usuário em ordem cronológica."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, user_id, session_id, version_num, created_at, texto,
                   query_alvo, geo_score, qualidade, metricas_json, prompt_pronto, delta_json
            FROM user_audits
            WHERE user_id = ? AND session_id = ?
            ORDER BY version_num ASC
        """, (user_id, session_id))
        rows = cursor.fetchall()
        
        history = []
        for r in rows:
            history.append({
                "id": r["id"],
                "version_num": r["version_num"],
                "created_at": r["created_at"],
                "texto_snippet": r["texto"][:120] + ("..." if len(r["texto"]) > 120 else ""),
                "query_alvo": r["query_alvo"],
                "geo_score": r["geo_score"],
                "qualidade": r["qualidade"],
                "metricas": json.loads(r["metricas_json"]) if r["metricas_json"] else {},
                "prompt_pronto": r["prompt_pronto"],
                "delta": json.loads(r["delta_json"]) if r["delta_json"] else None
            })
        return history


def get_all_user_sessions(user_id: int) -> List[Dict[str, Any]]:
    """Lista as sessões distintas de um usuário com contagem de versões e último score."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT session_id, 
                   COUNT(*) as total_versoes, 
                   MAX(version_num) as ultima_versao,
                   MAX(created_at) as atualizado_em,
                   MIN(texto) as primeiro_texto
            FROM user_audits
            WHERE user_id = ?
            GROUP BY session_id
            ORDER BY atualizado_em DESC
        """, (user_id,))
        rows = cursor.fetchall()
        
        sessions = []
        for r in rows:
            sessions.append({
                "session_id": r["session_id"],
                "total_versoes": r["total_versoes"],
                "ultima_versao": r["ultima_versao"],
                "atualizado_em": r["atualizado_em"],
                "snippet": r["primeiro_texto"][:80] + "..." if r["primeiro_texto"] else ""
            })
        return sessions


# Inicializa o banco imediatamente ao carregar o módulo
init_db()

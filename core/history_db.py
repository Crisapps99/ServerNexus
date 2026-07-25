# history_db.py
import sqlite3
import json
from typing import List, Dict, Optional
import os

DB_PATH = "/assets/nexus_history.db"

def init_db():
    """Crea la tabla si no existe."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS chat_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            tag TEXT,
            display_text TEXT,
            payload_json TEXT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    c.execute('CREATE INDEX IF NOT EXISTS idx_session ON chat_history(session_id)')
    conn.commit()
    conn.close()
    print("[DB] Base de datos inicializada correctamente.")

def get_history(session_id: str, limit: int = 15) -> List[Dict]:
    """Recupera los últimos N mensajes de la sesión."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''
        SELECT role, content, tag, display_text, payload_json
        FROM chat_history
        WHERE session_id = ?
        ORDER BY timestamp DESC
        LIMIT ?
    ''', (session_id, limit))
    rows = c.fetchall()
    conn.close()
    
    history = []
    for role, content, tag, display_text, payload_json in reversed(rows):
        entry = {"role": role, "content": content}
        if tag:
            entry["tag"] = tag
        if display_text:
            entry["display_text"] = display_text
        if payload_json:
            try:
                entry["payload"] = json.loads(payload_json)
            except:
                entry["payload"] = None
        history.append(entry)
    return history

def add_message(session_id: str, role: str, content: str, tag: Optional[str] = None,
                display_text: Optional[str] = None, payload: Optional[dict] = None):
    """Inserta un mensaje en el historial."""
    print(f"[DB] add_message: role={role}, content={content[:50]}...")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    payload_str = json.dumps(payload) if payload else None
    c.execute('''
        INSERT INTO chat_history (session_id, role, content, tag, display_text, payload_json)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (session_id, role, content, tag, display_text, payload_str))
    conn.commit()
    conn.close()
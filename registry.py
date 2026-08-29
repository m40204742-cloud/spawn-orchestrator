import json
import sqlite3
import time
from typing import Optional
from sentence_transformers import SentenceTransformer, util

DB_FILE = "spawn_engine.db"
MODEL_NAME = "all-MiniLM-L6-v2"


def init_db():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    # Capabilities (Tools) Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS capabilities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            intent TEXT UNIQUE NOT NULL,
            code TEXT NOT NULL,
            embedding TEXT NOT NULL,
            execution_count INTEGER DEFAULT 0,
            success_count INTEGER DEFAULT 0,
            created_at REAL NOT NULL
        )
    """)
    # Persistent Tasks Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id TEXT PRIMARY KEY,
            prompt TEXT NOT NULL,
            status TEXT NOT NULL,
            result TEXT,
            created_at REAL NOT NULL,
            updated_at REAL NOT NULL
        )
    """)
    conn.commit()
    conn.close()


class SemanticRegistry:
    def __init__(self, model_name: str = MODEL_NAME):
        self.model = SentenceTransformer(model_name)
        init_db()

    def get_embedding(self, text: str) -> list[float]:
        return self.model.encode(text, convert_to_tensor=False).tolist()

    def find_best_match(self, prompt: str, threshold: float = 0.80) -> Optional[dict]:
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("SELECT id, intent, code, embedding FROM capabilities")
        rows = cursor.fetchall()
        conn.close()

        if not rows:
            return None

        prompt_embedding = self.model.encode(prompt, convert_to_tensor=True)
        best_score = 0.0
        best_match = None

        for cap_id, intent, code, emb_json in rows:
            intent_embedding = self.model.encode(
                intent, convert_to_tensor=True)
            score = float(util.cos_sim(
                prompt_embedding, intent_embedding)[0][0])
            if score > best_score and score >= threshold:
                best_score = score
                best_match = {"id": cap_id, "intent": intent,
                              "code": code, "similarity": round(best_score, 4)}

        return best_match

    def register_capability(self, intent: str, code: str) -> int:
        embedding = json.dumps(self.get_embedding(intent))
        conn = sqlite3.connect(DB_FILE)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT OR REPLACE INTO capabilities (intent, code, embedding, created_at)
            VALUES (?, ?, ?, ?)
        """, (intent, code, embedding, time.time()))
        cap_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return cap_id


registry = SemanticRegistry()

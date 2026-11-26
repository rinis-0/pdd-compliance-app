"""Единая точка конфигурации путей и констант.

Любой модуль, которому нужен путь к данным или настройка модели,
берёт его отсюда, а не собирает строку заново — это специально
сделано так, чтобы при переносе на другую инфраструктуру (другой
диск, облачное хранилище, другая модель) правки были в одном месте.
"""

import os
from pathlib import Path

# backend/app/
APP_DIR = Path(__file__).resolve().parent
DATA_DIR = APP_DIR / "data"
STORAGE_DIR = DATA_DIR / "storage"

REQUIREMENTS_PATH = DATA_DIR / "requirements.json"
SAMPLE_DOCUMENTS_DIR = DATA_DIR / "sample_documents"

UPLOADS_DIR = STORAGE_DIR / "uploads"
REPORTS_DIR = STORAGE_DIR / "reports"
CHROMA_DIR = STORAGE_DIR / "chroma_db"

for _dir in (UPLOADS_DIR, REPORTS_DIR, CHROMA_DIR):
    _dir.mkdir(parents=True, exist_ok=True)

# --- Модели ---

# Многоязычная модель эмбеддингов (важно: требования и документы на русском).
# Переопределяется переменной окружения — удобно для команды "интерфейс"/"пайплайн",
# если понадобится попробовать другую модель без правки кода.
EMBEDDING_MODEL = os.environ.get("EMBEDDING_MODEL", "intfloat/multilingual-e5-base")

# Модель, которая выносит вердикт по паре (требование, фрагмент документа).
LLM_MODEL = os.environ.get("LLM_MODEL", "gemini-2.5-flash")

COLLECTION_NAME = "requirements"
TOP_K = int(os.environ.get("RAG_TOP_K", "3"))

# SDK google-genai также понимает GOOGLE_API_KEY; поддерживаем обе переменные.
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

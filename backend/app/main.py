"""Точка входа приложения.

Запуск (из backend/):
    uvicorn app.main:app --reload --port 8000

Собирает воедино:
  - API под /api/* (app/api/routes.py);
  - статику фронтенда (../frontend) на корне "/".

При старте пытается построить векторный индекс требований, если он ещё
не существует. Если модель эмбеддингов не удаётся скачать (нет сети) —
приложение всё равно поднимается, но /api/evaluate* вернёт ошибку
до тех пор, пока индекс не будет построен (см. /api/requirements/reindex).
"""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import router as api_router
from app.rag.indexer import build_index

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).resolve().parent.parent.parent / "frontend"

app = FastAPI(
    title="Комплаенс-ассистент 152-ФЗ",
    description="RAG-пайплайн оценки соответствия документов компании требованиям "
    "законодательства о персональных данных.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # пилот: фронтенд и бэкенд считаются доверенными друг другу
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.on_event("startup")
def on_startup():
    try:
        count = build_index(force=False)
        logger.info("Индекс требований готов (%d записей).", count)
    except Exception as exc:  # модель эмбеддингов недоступна и т.п.
        logger.warning(
            "Не удалось построить индекс при старте: %s. "
            "Вызовите POST /api/requirements/reindex вручную после устранения причины.",
            exc,
        )


if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
else:
    logger.warning("Папка фронтенда не найдена: %s", FRONTEND_DIR)

#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

if [ -f .env ]; then
  set -a
  source .env
  set +a
fi

if [ -z "${GEMINI_API_KEY:-}" ] && [ -z "${GOOGLE_API_KEY:-}" ]; then
  echo "GEMINI_API_KEY не задан. Скопируйте .env.example в .env и заполните ключ."
  exit 1
fi

cd backend

if [ ! -d .venv ]; then
  echo "Создаю виртуальное окружение..."
  python3 -m venv .venv
fi

source .venv/bin/activate
pip install -q -r requirements.txt

if [[ "${1:-}" == "--reindex" ]]; then
  python -c "from app.rag.indexer import build_index; print('Проиндексировано:', build_index(force=True))"
fi

echo "Приложение поднимается на http://localhost:8000"
uvicorn app.main:app --reload --port 8000

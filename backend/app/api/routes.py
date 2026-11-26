"""HTTP-эндпоинты приложения.

Это тонкий слой: вся логика живёт в app.rag.*, здесь только разбор
запроса, вызов пайплайна и формирование ответа.
"""

import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.config import SAMPLE_DOCUMENTS_DIR, UPLOADS_DIR
from app.rag.indexer import build_index, load_requirements
from app.rag.pipeline import evaluate_document, get_report, list_reports

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api")

MAX_UPLOAD_SIZE_BYTES = 2 * 1024 * 1024  # 2 МБ — достаточно для текстовых документов


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/requirements")
def get_requirements():
    """Полный список требований, на которых обучен индекс."""
    return load_requirements()


@router.post("/requirements/reindex")
def reindex_requirements():
    """Пересобирает векторный индекс — вызывать после правки requirements.json."""
    count = build_index(force=True)
    return {"indexed": count}


@router.get("/sample-documents")
def list_sample_documents():
    """Документы демо-кейса «ШопБот», которые идут в комплекте с приложением."""
    files = sorted(SAMPLE_DOCUMENTS_DIR.glob("*.txt"))
    return [{"name": f.name, "title": _title_from_filename(f.name)} for f in files]


@router.get("/sample-documents/{name}")
def get_sample_document(name: str):
    path = _safe_join(SAMPLE_DOCUMENTS_DIR, name)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Документ не найден")
    return {"name": name, "text": path.read_text(encoding="utf-8")}


@router.post("/evaluate/sample/{name}")
def evaluate_sample_document(name: str):
    path = _safe_join(SAMPLE_DOCUMENTS_DIR, name)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Документ не найден")

    text = path.read_text(encoding="utf-8")
    try:
        report = evaluate_document(text, document_name=name)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return report


@router.post("/evaluate")
async def evaluate_uploaded_document(file: UploadFile = File(...)):
    """Принимает текстовый файл (.txt), прогоняет через пайплайн, возвращает отчёт."""
    if not file.filename.lower().endswith(".txt"):
        raise HTTPException(
            status_code=400,
            detail="Пока поддерживаются только .txt файлы. См. ROADMAP.md: "
            "конвертация .docx/.pdf — следующий шаг.",
        )

    raw = await file.read()
    if len(raw) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=400, detail="Файл слишком большой (лимит 2 МБ).")

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=400, detail="Файл должен быть в кодировке UTF-8.")

    safe_name = f"{uuid.uuid4().hex[:8]}_{Path(file.filename).name}"
    (UPLOADS_DIR / safe_name).write_text(text, encoding="utf-8")

    try:
        report = evaluate_document(text, document_name=file.filename)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    return report


@router.get("/reports")
def get_reports():
    return list_reports()


@router.get("/reports/{report_id}")
def get_report_by_id(report_id: str):
    report = get_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Отчёт не найден")
    return report


def _title_from_filename(name: str) -> str:
    titles = {
        "privacy_policy.txt": "Политика обработки персональных данных",
        "technical_description.txt": "Техническое описание чат-бота",
        "internal_regulation.txt": "Внутренний регламент обработки ПДн",
    }
    return titles.get(name, name)


def _safe_join(base: Path, name: str) -> Path:
    """Защита от path traversal при обращении к файлу по имени из запроса."""
    candidate = (base / name).resolve()
    if base.resolve() not in candidate.parents and candidate != base.resolve():
        raise HTTPException(status_code=400, detail="Недопустимое имя файла")
    return candidate

"""Оркестратор всего RAG-конвейера: документ -> чанки -> поиск требований ->
вердикты -> отчёт.

Это единственная точка входа, которой должен пользоваться остальной код
(API-слой). Внутренние модули (chunking, retriever, verdict, indexer)
не вызываются напрямую снаружи rag/.
"""

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from app.config import REPORTS_DIR
from app.rag.chunking import chunk_document
from app.rag.retriever import find_relevant_requirements
from app.rag.verdict import get_verdict, verify_quote

logger = logging.getLogger(__name__)


def evaluate_document(document_text: str, document_name: str) -> dict:
    """Прогоняет текст документа через весь конвейер и возвращает отчёт.

    Отчёт одновременно возвращается вызывающей стороне и сохраняется
    на диск в REPORTS_DIR, чтобы им можно было поделиться ссылкой
    (см. api/reports.py) без повторного прогона пайплайна.
    """
    chunks = chunk_document(document_text)
    logger.info("Документ '%s' разбит на %d чанков.", document_name, len(chunks))

    items = []
    seen_pairs = set()

    for chunk_index, chunk in enumerate(chunks):
        relevant = find_relevant_requirements(chunk)

        for req in relevant:
            pair_key = (req["id"], chunk_index)
            if pair_key in seen_pairs:
                continue
            seen_pairs.add(pair_key)

            verdict = get_verdict(req, chunk)
            quote_verified = verify_quote(verdict.get("document_quote"), chunk)

            items.append(
                {
                    "requirement_id": req["id"],
                    "requirement_source": req["source"],
                    "document_chunk": chunk,
                    "verdict": verdict.get("verdict"),
                    "requirement_quote": verdict.get("requirement_quote"),
                    "document_quote": verdict.get("document_quote"),
                    "explanation": verdict.get("explanation"),
                    "quote_verified": quote_verified,
                    "retrieval_distance": req["distance"],
                }
            )

    report_id = f"{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{Path(document_name).stem}"

    summary = _build_summary(items)

    report = {
        "report_id": report_id,
        "document_name": document_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "chunk_count": len(chunks),
        "summary": summary,
        "items": items,
    }

    _save_report(report_id, report)
    return report


def _build_summary(items: list[dict]) -> dict:
    counts = {"compliant": 0, "non_compliant": 0, "insufficient_data": 0, "parse_error": 0}
    for item in items:
        verdict = item.get("verdict")
        if verdict in counts:
            counts[verdict] += 1

    suspicious = sum(1 for item in items if not item["quote_verified"])
    covered_requirements = len({item["requirement_id"] for item in items})

    return {
        **counts,
        "total_items": len(items),
        "covered_requirements": covered_requirements,
        "suspicious_quotes": suspicious,
    }


def _save_report(report_id: str, report: dict) -> None:
    path = REPORTS_DIR / f"{report_id}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)


def list_reports() -> list[dict]:
    """Краткий список сохранённых отчётов (без деталей) — для экрана истории."""
    reports = []
    for path in sorted(REPORTS_DIR.glob("*.json"), reverse=True):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            reports.append(
                {
                    "report_id": data["report_id"],
                    "document_name": data["document_name"],
                    "created_at": data["created_at"],
                    "summary": data["summary"],
                }
            )
        except (json.JSONDecodeError, KeyError):
            logger.warning("Повреждённый файл отчёта пропущен: %s", path)
    return reports


def get_report(report_id: str) -> dict | None:
    path = REPORTS_DIR / f"{report_id}.json"
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

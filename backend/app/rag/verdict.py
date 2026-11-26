"""Генерация вердикта по паре (требование, фрагмент документа) и его самопроверка.

Именно здесь находится логика, которая отличает инструмент от «просто чат
с документом»: жёсткий формат ответа и проверка цитат.
"""

import json
import re
import threading

from google import genai
from google.genai import types

from app.config import LLM_MODEL, GEMINI_API_KEY

_client = None
_lock = threading.Lock()

VERDICT_SYSTEM_PROMPT = """Ты — ассистент по оценке соответствия документов компании \
требованиям законодательства о персональных данных (152-ФЗ и связанные акты).

Тебе дают:
- текст требования и его источник;
- фрагмент документа компании.

Твоя задача — определить, подтверждает, опровергает или никак не затрагивает \
данный фрагмент документа это требование.

Правила:
- Не придумывай факты, которых нет во фрагменте документа.
- Цитаты должны быть дословными подстроками из переданных текстов, не перефразируй их.
- Если фрагмент не содержит релевантной информации по данному требованию, \
верни verdict: "insufficient_data".
- Отвечай ТОЛЬКО валидным JSON, без markdown-разметки и пояснений вокруг.

Формат ответа:
{
  "verdict": "compliant" | "non_compliant" | "insufficient_data",
  "requirement_quote": "дословная цитата требования (или его ключевой части)",
  "document_quote": "дословная цитата фрагмента документа, на основании которой сделан вывод, или null",
  "explanation": "краткое обоснование вывода, 1-2 предложения"
}
"""


def get_client() -> genai.Client:
    global _client
    if _client is None:
        with _lock:
            if _client is None:
                if not GEMINI_API_KEY:
                    raise RuntimeError(
                        "Не задана переменная окружения GEMINI_API_KEY."
                    )
                _client = genai.Client(api_key=GEMINI_API_KEY)
    return _client


def get_verdict(requirement: dict, document_chunk: str) -> dict:
    client = get_client()

    user_message = f"""Требование ({requirement['source']}):
{requirement['text']}

Фрагмент документа компании:
{document_chunk}
"""

    try:
        response = client.models.generate_content(
            model=LLM_MODEL,
            contents=user_message,
            config=types.GenerateContentConfig(
                system_instruction=VERDICT_SYSTEM_PROMPT,
                response_mime_type="application/json",
                temperature=0.0,
                max_output_tokens=1000,
            ),
        )
    except Exception as exc:  # ошибки сети/квот/ключа Gemini API
        raise RuntimeError(f"Ошибка обращения к Gemini API: {exc}") from exc

    raw_text = (response.text or "").strip()
    raw_text = re.sub(r"^```json|```$", "", raw_text, flags=re.MULTILINE).strip()

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        return {
            "verdict": "parse_error",
            "requirement_quote": None,
            "document_quote": None,
            "explanation": f"Не удалось распарсить ответ модели: {raw_text[:200]}",
        }

    if not isinstance(parsed, dict):
        return {
            "verdict": "parse_error",
            "requirement_quote": None,
            "document_quote": None,
            "explanation": f"Модель вернула не объект JSON: {raw_text[:200]}",
        }

    return parsed


def verify_quote(quote: str | None, source_text: str) -> bool:
    """Проверяет, что цитата реально дословно встречается в исходном тексте.

    Ловит случаи, когда модель выдумывает подтверждающую цитату.
    """
    if not quote:
        return True
    return quote.strip() in source_text

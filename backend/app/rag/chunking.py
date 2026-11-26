"""Чанкинг документов компании.

Сейчас чанкинг наивный — по пустым строкам. Это сознательное упрощение
для пилота, а не случайность: см. README.md, раздел "Что доработать".
"""

import re


MIN_CHUNK_LENGTH = 30


def chunk_document(text: str) -> list[str]:
    """Разбивает текст документа на абзацы.

    Разделитель — одна или несколько пустых строк. Чанки короче
    MIN_CHUNK_LENGTH символов отбрасываются как шум (заголовки-цифры,
    одиночные переносы и т.п.).
    """
    raw_chunks = re.split(r"\n\s*\n", text)
    chunks = [c.strip() for c in raw_chunks if len(c.strip()) >= MIN_CHUNK_LENGTH]
    return chunks

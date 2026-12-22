"""Разбор пользовательского ввода для программы."""

from dataclasses import dataclass
import re


@dataclass
class ParsedInput:
    folder: str | None
    title: str | None
    source_note: str | None
    queries: list[str]
    note_hints: list[str | None]
    font_size: int | None
    title_font_size: int | None


_MARKER_RE = re.compile(r"^(\d+\s*[\.\)\:\-]|\s*[-•\*]\s*)\s*")


def _strip_marker(line: str) -> str:
    """Убрать нумерацию/маркер в начале строки, если он есть.

    Число убирается только если за ним сразу идёт . ) : или -.
    «3 доктора» и «1 2 3 песня» остаются нетронутыми.
    """
    return _MARKER_RE.sub("", line, count=1)


def _normalize_apostrophes(text: str) -> str:
    """Привести разные апострофы к обычной ' (только для ключа сравнения)."""
    return text.replace("’", "'").replace("‘", "'").replace("`", "'")


def _extract_note_hint(line: str) -> tuple[str, str | None]:
    """Вернуть (запрос, note_hint) из строки трека.

    Суффикс " @" (пробел + @ + текст до конца строки) задаёт note_hint.
    Запрос — текст до " @". Собака внутри слова (без пробела перед ней)
    суффиксом не считается.
    """
    at_idx = line.find(" @")
    if at_idx >= 0:
        query = line[:at_idx].strip()
        hint = line[at_idx + 2 :].strip()
        return query, hint
    return line, None


def parse_input(text: str) -> ParsedInput:
    """Разобрать текст ввода на папку, название, источник и список запросов."""
    lines = [ln.strip() for ln in text.split("\n")]

    folder: str | None = None
    title: str | None = None
    source_note: str | None = None
    queries: list[str] = []
    note_hints: list[str | None] = []
    font_size: int | None = None
    title_font_size: int | None = None

    for line in lines:
        if not line:
            continue

        low = line.lower()

        # Размер заголовка нужно проверять раньше общего "Размер:".
        m = re.match(r"^размер\s+заголовка\s*:\s*(\d+)\s*(?:px)?$", low)
        if m:
            title_font_size = int(m.group(1))
            continue

        m = re.match(r"^размер\s*:\s*(\d+)\s*(?:px)?$", low)
        if m:
            font_size = int(m.group(1))
            continue

        # Папка: "папка" [.:- или пробел] <название>
        if folder is None:
            m = re.match(r"^папка[\s:\-]+(.+)$", low)
            if m:
                orig_m = re.match(r"^[^\s:\-]+[\s:\-]+(.+)$", line)
                rest = orig_m.group(1) if orig_m else m.group(1)
                idx = rest.find(" - ")
                if idx >= 0:
                    rest = rest[:idx]
                folder = rest.strip()
                continue

        # Источник: "источник" [.: или пробел] <фрагмент названия заметки>
        if source_note is None:
            m = re.match(r"^источник[\s:\-]+(.+)$", low)
            if m:
                orig_m = re.match(r"^[^\s:\-]+[\s:\-]+(.+)$", line)
                rest = orig_m.group(1) if orig_m else m.group(1)
                idx = rest.find(" - ")
                if idx >= 0:
                    rest = rest[:idx]
                source_note = rest.strip()
                continue

        # Название
        m = re.match(r"^название[:\s]+(.+)$", low)
        if m:
            orig_m = re.match(r"^название[:\s]+(.+)$", line, re.IGNORECASE)
            title = orig_m.group(1).strip() if orig_m else m.group(1).strip()
            continue

        # Обычный трек: убрать маркер, затем извлечь note_hint суффикс
        query = _strip_marker(line)
        query, hint = _extract_note_hint(query)
        query = query.strip()
        if query:
            queries.append(query)
            note_hints.append(hint)

    # Предупреждение о дублях
    seen: set[str] = set()
    for q in queries:
        key = _normalize_apostrophes(q.lower())
        if key in seen:
            print(f"Предупреждение: дубль песни '{q}'")
        else:
            seen.add(key)

    return ParsedInput(
        folder=folder,
        title=title,
        source_note=source_note,
        queries=queries,
        note_hints=note_hints,
        font_size=font_size,
        title_font_size=title_font_size,
    )

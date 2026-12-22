"""Разрешение запросов песен через нечёткое совпадение."""

import re
from dataclasses import dataclass, field
from rapidfuzz import fuzz

from library import LibrarySong


_SERVICE_WORDS = {
    "тамб", "сразу", "бис", "счёт", "счет", "короткий", "быстр", "клик", "фор",
}


@dataclass
class Candidate:
    lib_song: LibrarySong
    score: int
    duplicates_in: list[str] = field(default_factory=list)


@dataclass
class Resolution:
    query: str
    status: str  # "ok" | "ambiguous" | "not_found"
    matches: list[Candidate]
    chosen: Candidate | None
    message: str | None = None


def _normalize(text: str) -> str:
    """Нормализовать строку для сравнения (оригинал не меняется)."""
    text = text.lower().replace("ё", "е")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[^\w\s]", " ", text)
    text = re.sub(r"\bthe\b", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _clean_name(name: str) -> str:
    """Очистить название библиотечной песни: убрать цифровые слова и служебные."""
    words = name.split()
    cleaned = []
    for w in words:
        if w.isdigit():
            continue
        if w in _SERVICE_WORDS:
            continue
        cleaned.append(w)
    return " ".join(cleaned)


def _window_score(query_norm: str, title_norm: str) -> int:
    """Оценка по скользящему окну слов + полное сравнение (без partial_ratio/WRatio)."""
    q_words = query_norm.split()
    t_words = title_norm.split()

    if not q_words:
        return 0

    best = 0
    q_reversed = " ".join(reversed(q_words))

    # 1. Запрос — начало названия по границе слова → 100
    if len(q_words) <= len(t_words):
        prefix = " ".join(t_words[:len(q_words)])
        if prefix == query_norm:
            return 100

    # 2. Скользящие окна длиной len(q_words) по словам названия
    if len(t_words) >= len(q_words):
        window_size = len(q_words)
        for i in range(len(t_words) - window_size + 1):
            window = " ".join(t_words[i : i + window_size])
            best = max(best, fuzz.ratio(query_norm, window))
            best = max(best, fuzz.ratio(q_reversed, window))
    else:
        window = " ".join(t_words)
        best = max(best, fuzz.ratio(query_norm, window))
        best = max(best, fuzz.ratio(q_reversed, window))

    # 3. Сравнение с полным названием целиком
    best = max(best, fuzz.ratio(query_norm, title_norm))
    best = max(best, fuzz.ratio(q_reversed, title_norm))

    return best


def _deduplicate_library(library: list[LibrarySong]) -> list[tuple[LibrarySong, list[str]]]:
    """Сгруппировать песни с идентичными HTML-блоками.

    Возвращает список (песня, список названий заметок дублей).
    Оставляет первую встреченную песню как представителя группы.
    """
    seen: dict[str, tuple[LibrarySong, list[str]]] = {}
    order: list[str] = []
    for lib_song in library:
        key = lib_song.song.header_html + "|" + lib_song.song.body_html
        if key in seen:
            seen[key][1].append(lib_song.source_note_title)
        else:
            seen[key] = (lib_song, [])
            order.append(key)
    return [seen[k] for k in order]


def _note_matches_fragment(note_title: str, fragment: str) -> bool:
    """Проверить, содержит ли название заметки фрагмент (без учёта регистра, ё=е)."""
    return _normalize(fragment) in _normalize(note_title)


def resolve(
    query: str,
    library: list[LibrarySong],
    note_hint: str | None = None,
    preferred_note: str | None = None,
) -> Resolution:
    """Найти лучшее совпадение запроса в библиотеке.

    note_hint: оставить только кандидатов из заметок, название которых содержит фрагмент.
    preferred_note: предпочесть кандидата из заметок, соответствующих этому фрагменту.
    """
    query_norm = _normalize(query)

    # preferred_note: сначала пробуем только в подходящих заметках
    if preferred_note is not None:
        preferred_lib = [
            ls for ls in library
            if _note_matches_fragment(ls.source_note_title, preferred_note)
        ]
        if preferred_lib:
            res = _resolve_single(query, preferred_lib, note_hint=None)
            if res.status == "ok":
                return res

    # Обычное разрешение (с note_hint если задан)
    return _resolve_single(query, library, note_hint=note_hint)


def _resolve_single(
    query: str,
    library: list[LibrarySong],
    note_hint: str | None = None,
) -> Resolution:
    """Внутреннее разрешение без preferred_note."""
    query_norm = _normalize(query)

    # Фильтр по note_hint (до deduplication, чтобы не потерять подходящую заметку)
    if note_hint is not None:
        filtered = [
            ls for ls in library
            if _note_matches_fragment(ls.source_note_title, note_hint)
        ]
        if not filtered:
            return Resolution(
                query=query,
                status="not_found",
                matches=[],
                chosen=None,
                message=f"в заметке '{note_hint}' такой песни нет",
            )
        library = filtered

    # Дeduplicate by identical HTML blocks
    deduped = _deduplicate_library(library)

    # Оценить всех кандидатов
    scored = []
    for lib_song, duplicates_in in deduped:
        title_norm = _normalize(lib_song.song.title_raw)
        cleaned = _clean_name(lib_song.song.name)
        cleaned_norm = _normalize(cleaned)

        score = max(
            _window_score(query_norm, title_norm),
            _window_score(query_norm, cleaned_norm),
        )
        scored.append((lib_song, score, duplicates_in, cleaned_norm))

    scored.sort(key=lambda x: -x[1])

    candidates = [
        Candidate(lib_song=ls, score=s, duplicates_in=dups)
        for ls, s, dups, _ in scored
    ]

    best = candidates[0] if candidates else None
    second = candidates[1] if len(candidates) > 1 else None

    # Точное совпадение запроса с очищенным названием — приоритет
    if best:
        best_cleaned = _normalize(_clean_name(best.lib_song.song.name))
        if best_cleaned == query_norm:
            # Есть ли другие кандидаты с тем же очищенным названием?
            same_cleaned = [
                c for c in candidates
                if _normalize(_clean_name(c.lib_song.song.name)) == best_cleaned
            ]
            if len(same_cleaned) > 1:
                # Одинаковое очищенное название у разных песен → ambiguous только >= 85
                if best.score >= 85:
                    return Resolution(
                        query=query,
                        status="ambiguous",
                        matches=same_cleaned[:3],
                        chosen=None,
                    )
            return Resolution(query=query, status="ok", matches=[best], chosen=best)

    # Единственный кандидат со счётом 70–84 → ambiguous
    above_70 = [c for c in candidates if c.score > 70]
    if len(above_70) == 1 and best and 70 <= best.score <= 84:
        return Resolution(query=query, status="ambiguous", matches=[best], chosen=None)

    # Score-based: ok если best >= 85 и отрыв >= 8
    if best and best.score >= 85:
        gap = best.score - (second.score if second else 0)
        if gap >= 8:
            return Resolution(query=query, status="ok", matches=[best], chosen=best)

    # Ambiguous: 2+ выше 70 без явного лидера (только если лучший >= 85)
    if best and best.score >= 85 and len(above_70) >= 2:
        return Resolution(
            query=query,
            status="ambiguous",
            matches=above_70[:3],
            chosen=None,
        )

    # Not found: ничего выше 70
    closest = candidates[:3] if candidates else []
    return Resolution(query=query, status="not_found", matches=closest, chosen=None)


def resolve_all(
    queries: list[str],
    library: list[LibrarySong],
    note_hints: list[str | None] | None = None,
    preferred_note: str | None = None,
) -> list[Resolution]:
    hints = note_hints or [None] * len(queries)
    return [
        resolve(q, library, note_hint=h, preferred_note=preferred_note)
        for q, h in zip(queries, hints)
    ]


def parse_queries(text: str) -> list[str]:
    """Разбить текст на строки, убрать пустые и нумерацию в начале."""
    queries = []
    for line in text.split("\n"):
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^\s*\d+[\.\)]\s*", "", line)
        line = re.sub(r"^\s*\d+\s*-\s*", "", line)
        line = re.sub(r"^\s*-\s*", "", line)
        line = line.strip()
        if line:
            queries.append(line)
    return queries


def main() -> None:
    import sys
    from library import build_library

    if len(sys.argv) < 3:
        print("Использование: python3 resolver.py <папка> <запрос1> [запрос2 ...]")
        return

    folder = sys.argv[1]
    queries = sys.argv[2:]

    library_songs, errors = build_library(folder)
    if errors:
        print(f"Ошибки чтения: {errors}")

    resolutions = resolve_all(queries, library_songs)
    for res in resolutions:
        if res.status == "ok" and res.chosen:
            c = res.chosen
            dup_info = ""
            if c.duplicates_in:
                dup_info = f" (идентичен в: {', '.join(c.duplicates_in)})"
            print(f"ok   | {c.lib_song.song.name} | {c.lib_song.source_note_title} | score={c.score}{dup_info}")
        elif res.status == "ambiguous":
            parts = ", ".join(
                f"{m.lib_song.song.name} ({m.lib_song.source_note_title}, {m.score})"
                for m in res.matches[:3]
            )
            print(f"ambiguous | {parts}")
        elif res.status == "not_found":
            if res.matches:
                parts = ", ".join(
                    f"{m.lib_song.song.name} ({m.lib_song.source_note_title}, {m.score})"
                    for m in res.matches[:3]
                )
                print(f"not_found | близкие: {parts}")
            else:
                print("not_found | совпадений нет")


if __name__ == "__main__":
    main()

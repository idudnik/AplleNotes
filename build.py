"""Сборка программы выступления из ввода и запись в Notes."""

import argparse
import html
import re
import subprocess
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

from input_parser import parse_input
from library import build_library
from notes_client import (
    create_note,
    count_attachments,
    get_note,
    list_attachment_names,
    update_note,
)
from ops import insert, remove, replace
from resolver import resolve_all
from setlist import parse, render


def _read_from_file(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _read_from_stdin() -> str:
    return sys.stdin.read()


def _read_interactive() -> str:
    """Читать строки до двух пустых подряд или EOF."""
    lines: list[str] = []
    empty_count = 0
    while True:
        try:
            line = input()
        except EOFError:
            break
        if not line.strip():
            empty_count += 1
            if empty_count >= 2:
                break
        else:
            empty_count = 0
        lines.append(line)
    return "\n".join(lines)


def _parse_pick_skip(value: str | None) -> dict[int, int | None]:
    """Разобрать --pick/--skip значения вида 'N=K' или 'N'.

    Возвращает словарь {номер_запроса: номер_кандидата_или_None_для_skip}.
    """
    result: dict[int, int | None] = {}
    if not value:
        return result
    for part in value.split(","):
        part = part.strip()
        if not part:
            continue
        if "=" in part:
            q_str, c_str = part.split("=", 1)
            result[int(q_str.strip())] = int(c_str.strip())
        else:
            result[int(part.strip())] = None
    return result


def _build_body(chosen: list[tuple[int, object]]) -> str:
    """Собрать тело на основе первой исходной заметки, сохранив её обрамление."""
    chosen.sort(key=lambda x: x[0])
    if not chosen:
        return ""

    base = parse(get_note(chosen[0][1].source_note_id)["body"])
    base.prefix = _heading_only(base.prefix)
    wanted = [library_song.song for _, library_song in chosen]

    common = min(len(base.songs), len(wanted))
    for index in range(common):
        base = replace(base, index, wanted[index])
    while len(base.songs) > len(wanted):
        base = remove(base, len(base.songs) - 1)
    for index in range(common, len(wanted)):
        base = insert(base, index, wanted[index])
    return render(base)


def _heading_only(prefix: str) -> str:
    """Оставить шапку заметки, отбросив нераспознанный песенный блок в prefix."""
    parts = prefix.split("</div>")
    kept: list[str] = []
    for index, part in enumerate(parts):
        fragment = part + "</div>" if index < len(parts) - 1 else part
        text = re.sub(r"<[^>]+>", "", fragment).strip()
        if len(text) >= 5 and len(set(text)) == 1 and text[0] in "—–-":
            break
        kept.append(fragment)
    return "".join(kept)


def _source_attachment_count(chosen: list[tuple[int, object]]) -> int:
    """Суммарное число вложений в уникальных исходных заметках."""
    note_ids = {song.source_note_id for _, song in chosen}
    return sum(count_attachments(note_id) for note_id in note_ids)


def _export_html(path: str, title: str, body_html: str) -> Path:
    """Записать самодостаточный HTML: data-URL картинок уже находятся в body."""
    output = Path(path).expanduser().resolve()
    document = (
        "<!doctype html>\n<html><head><meta charset=\"utf-8\">"
        f"<title>{html.escape(title)}</title>"
        "<style>body{font-family:-apple-system,BlinkMacSystemFont,sans-serif;"
        "max-width:1000px;margin:2rem auto;padding:0 1rem}img{max-width:100%;height:auto}</style>"
        f"</head><body>{body_html}</body></html>\n"
    )
    output.write_text(document, encoding="utf-8")
    return output


def _notes_document(
    title: str,
    body_html: str,
    font_size: int = 24,
    title_font_size: int = 34,
) -> str:
    """HTML для внутреннего rich-text буфера; файл пользователю не создаётся."""
    parsed = parse(body_html)
    parsed.prefix = ""
    content = _uniform_font_size(render(parsed), font_size)
    return (
        "<!doctype html><html><head><meta charset=\"utf-8\"></head><body>"
        f'<div><h1><span style="font-size:{title_font_size}px">{html.escape(title)}</span></h1></div>'
        + content
        + "</body></html>"
    )


def _uniform_font_size(body_html: str, size_px: int) -> str:
    """Удалить исходные размеры и назначить единый размер всему тексту."""
    result = re.sub(
        r"font-size\s*:\s*[^;\"']+;?",
        "",
        body_html,
        flags=re.IGNORECASE,
    )
    result = re.sub(
        r"(<font\b[^>]*?)\s+size\s*=\s*([\"'])?[^\s>\"']+\2?",
        r"\1",
        result,
        flags=re.IGNORECASE,
    )
    return re.sub(
        r"<div([^>]*)>(.*?)</div>",
        rf'<div\1><span style="font-size:{size_px}px">\2</span></div>',
        result,
        flags=re.IGNORECASE | re.DOTALL,
    )


def _visible_text(value: str) -> str:
    """Нормализованный видимый текст для проверки результата Notes."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", value)).split()).casefold()


def _song_image_count(candidate: object) -> int:
    song = candidate.lib_song.song
    return (song.header_html + song.body_html).lower().count("<img")


def _write_note_via_gui(
    title: str,
    body_html: str,
    song_names: list[str],
    font_size: int = 24,
    title_font_size: int = 34,
) -> str:
    """Создать заметку в Sandbox и вставить rich text через интерфейс Notes."""
    if not 8 <= font_size <= 96 or not 8 <= title_font_size <= 96:
        raise ValueError("Размер шрифта должен быть от 8 до 96")
    note_id = create_note(
        "Sandbox",
        title,
        f"<div><h1>{html.escape(title)}</h1></div>",
    )
    document = _notes_document(title, body_html, font_size, title_font_size)
    expected_attachments = document.lower().count("<img")
    helper = Path(__file__).resolve().parent / "clipboard_html.swift"

    subprocess.run(["open", "-a", "Notes"], check=True)
    main_increase = max(font_size - 13, 0)
    main_decrease = max(13 - font_size, 0)
    title_increase = max(title_font_size - font_size, 0)
    title_decrease = max(font_size - title_font_size, 0)
    select_script = '''
tell application "Notes"
    set targetNote to note id "{note_id}"
    set selection to {{targetNote}}
    activate
end tell
delay 2
tell application "System Events" to tell process "Notes"
    set frontmost to true
    if (count of windows) is 0 then
        key code 29 using command down
        delay 3
    end if
    if (count of windows) is 0 then
        error "Не удалось открыть главное окно Notes"
    end if
end tell
tell application "Notes"
    set selectedNotes to selection
    if (count of selectedNotes) is 0 then error "Заметка назначения не выбрана"
    set selectedNote to item 1 of selectedNotes
    if id of selectedNote is not "{note_id}" then
        error "Notes выбрал другую заметку; вставка отменена"
    end if
end tell
'''.format(note_id=note_id)
    subprocess.run(["osascript", "-e", select_script], check=True)

    # Notes меняет clipboard при переключении selection, поэтому rich text
    # формируется только после подтверждения выбранного ID.
    with tempfile.NamedTemporaryFile("w", suffix=".html", encoding="utf-8") as tmp:
        tmp.write(document)
        tmp.flush()
        subprocess.run(
            [
                "swift",
                str(helper),
                tmp.name,
                str(font_size),
                str(title_font_size),
            ],
            check=True,
        )

    paste_script = '''
tell application "System Events" to tell process "Notes"
    set pasteItem to menu item "Вставить" of menu "Правка" of menu bar 1
    repeat with focusAttempt from 1 to 20
        if enabled of pasteItem then exit repeat
        key code 48
        delay 0.2
    end repeat
    if not (enabled of pasteItem) then error "Не удалось сфокусировать редактор Notes"
    key code 0 using command down
    click pasteItem
    delay 5
    key code 0 using command down
    repeat {main_increase} times
        click menu item "Увеличить" of menu 1 of menu item "Шрифт" of menu "Формат" of menu bar 1
    end repeat
    repeat {main_decrease} times
        click menu item "Уменьшить" of menu 1 of menu item "Шрифт" of menu "Формат" of menu bar 1
    end repeat
    key code 126 using command down
    key code 125 using shift down
    repeat {title_increase} times
        click menu item "Увеличить" of menu 1 of menu item "Шрифт" of menu "Формат" of menu bar 1
    end repeat
    repeat {title_decrease} times
        click menu item "Уменьшить" of menu 1 of menu item "Шрифт" of menu "Формат" of menu bar 1
    end repeat
end tell
delay 8
'''.format(
        main_increase=main_increase,
        main_decrease=main_decrease,
        title_increase=title_increase,
        title_decrease=title_decrease,
    )
    subprocess.run(["osascript", "-e", paste_script], check=True)
    time.sleep(2)

    result = get_note(note_id)["body"]
    actual_attachments = count_attachments(note_id)
    result_text = _visible_text(result)
    missing = [name for name in song_names if _visible_text(name) not in result_text]
    actual_sizes = {
        int(value)
        for value in re.findall(r"font-size:\s*(\d+)px", result, re.IGNORECASE)
    }
    size_ok = font_size in actual_sizes and title_font_size in actual_sizes
    if missing or actual_attachments != expected_attachments or not size_ok:
        raise RuntimeError(
            "Проверка новой заметки не пройдена: "
            f"нет песен {missing}, вложения {actual_attachments}/{expected_attachments}. "
            f"Размеры {sorted(actual_sizes)}, ожидались {font_size}/{title_font_size}. "
            f"Диагностическая заметка оставлена в Sandbox: {note_id}"
        )
    return note_id


def main() -> None:
    parser = argparse.ArgumentParser(description="Сборка программы выступления")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--songs", help="Файл со списком песен")
    group.add_argument("--stdin", action="store_true", help="Читать из stdin")
    group.add_argument("--interactive", action="store_true", help="Интерактивный ввод")
    parser.add_argument("--folder", help="Папка-источник в Notes")
    parser.add_argument("--source", help="Предпочтительный источник (фрагмент названия заметки)")
    parser.add_argument("--title", help="Название программы / имя новой заметки")
    parser.add_argument(
        "--out",
        default="Sandbox",
        help="Папка назначения в Notes (по умолчанию: Sandbox)",
    )
    parser.add_argument(
        "--pick",
        help="Выбрать кандидата: 'N=K' (для запроса N взять кандидата K из списка)",
    )
    parser.add_argument(
        "--skip",
        help="Пропустить запрос: 'N' или 'N=K' (игнорировать кандидата K для запроса N)",
    )
    parser.add_argument("--write", action="store_true", help="Записать результат в Notes")
    parser.add_argument("--dry-run", action="store_true", help="Не записывать, только показать")
    parser.add_argument(
        "--placeholder-attachments",
        action="store_true",
        help="Добавить текстовый список потерянных вложений (запасной режим)",
    )
    parser.add_argument(
        "--export-html",
        metavar="PATH",
        help="Экспортировать программу в самодостаточный HTML с картинками",
    )

    args = parser.parse_args()

    # Чтение ввода
    if args.songs:
        text = _read_from_file(args.songs)
    elif args.stdin:
        text = _read_from_stdin()
    else:
        text = _read_interactive()

    parsed = parse_input(text)

    # Разрешение папки
    folder = args.folder or parsed.folder
    if not folder:
        print("Ошибка: не задана папка-источник (--folder или строка 'Папка: ...' во вводе)")
        sys.exit(1)

    # Разрешение источника (приоритет: --source, потом "Источник:" из ввода)
    preferred_note = args.source or parsed.source_note

    # Разрешение названия
    title = args.title or parsed.title or f"Программа {date.today()}"

    # pick / skip карты
    pick_map = _parse_pick_skip(args.pick)
    skip_map = _parse_pick_skip(args.skip)

    # Что поняли
    print(f"Папка: {folder}")
    if preferred_note:
        print(f"Источник: {preferred_note}")
    print(f"Название программы: {title}")
    print(f"Треков: {len(parsed.queries)}")

    # Библиотека и сопоставление
    library_songs, errors = build_library(folder)

    resolutions = resolve_all(
        parsed.queries,
        library_songs,
        note_hints=parsed.note_hints,
        preferred_note=preferred_note,
    )

    chosen_songs: list[tuple[int, object]] = []  # (query_index, LibrarySong)
    unresolved: list[int] = []

    for i, res in enumerate(resolutions):
        if i + 1 in skip_map:
            print(f"  [{i+1}] пропущен")
            continue

        if res.status == "ok" and res.chosen:
            c = res.chosen
            equally_good = [
                match
                for match in res.matches
                if match.score == c.score
                and "old" not in match.lib_song.source_note_title.lower()
            ]
            if equally_good:
                c = max(equally_good, key=_song_image_count)
            dup_info = ""
            if c.duplicates_in:
                dup_info = f" (идентичен в: {', '.join(c.duplicates_in)})"
            # --pick может переопределить выбор
            if (i + 1) in pick_map and pick_map[i + 1] is not None:
                pick_idx = pick_map[i + 1] - 1
                if 0 <= pick_idx < len(res.matches):
                    c = res.matches[pick_idx]
                    print(
                        f"  [{i+1}] ok (pick): {c.lib_song.song.name} "
                        f"(из {c.lib_song.source_note_title}, score={c.score}){dup_info}"
                    )
                else:
                    print(
                        f"  [{i+1}] ok: {c.lib_song.song.name} "
                        f"(из {c.lib_song.source_note_title}, score={c.score}){dup_info}"
                    )
            else:
                print(
                    f"  [{i+1}] ok: {c.lib_song.song.name} "
                    f"(из {c.lib_song.source_note_title}, score={c.score}){dup_info}"
                )
            chosen_songs.append((i + 1, c.lib_song))
        elif res.status == "ambiguous":
            print(f"  [{i+1}] ambiguous: {res.query}")
            for j, m in enumerate(res.matches[:3], 1):
                print(f"      [{j}] {m.lib_song.song.name} (из {m.lib_song.source_note_title}, score={m.score})")
            if (i + 1) in pick_map and pick_map[i + 1] is not None:
                pick_idx = pick_map[i + 1] - 1
                if 0 <= pick_idx < len(res.matches):
                    chosen = res.matches[pick_idx]
                    print(f"      -> выбран [{pick_idx + 1}]: {chosen.lib_song.song.name}")
                    chosen_songs.append((i + 1, chosen.lib_song))
            else:
                current = [
                    match for match in res.matches
                    if "old" not in match.lib_song.source_note_title.lower()
                ]
                if current:
                    chosen = max(current, key=_song_image_count)
                    print(
                        f"      -> автоматически выбран основной вариант: "
                        f"{chosen.lib_song.song.name} "
                        f"(из {chosen.lib_song.source_note_title})"
                    )
                    chosen_songs.append((i + 1, chosen.lib_song))
        elif res.status == "not_found":
            print(f"  [{i+1}] not_found: {res.query}")
            if res.message:
                print(f"      {res.message}")
            if res.matches:
                for j, m in enumerate(res.matches[:3], 1):
                    print(f"      [{j}] близко: {m.lib_song.song.name} (из {m.lib_song.source_note_title}, score={m.score})")
            unresolved.append(i + 1)

    # Ошибки чтения заметок — отдельным блоком в конце
    if errors:
        print()
        print("Ошибки чтения заметок:")
        for err in errors:
            if ": " in err:
                title_and_id, reason = err.split(": ", 1)
                note_title = title_and_id.split(" (")[0]
                print(f"  - {note_title}: {reason}")
            else:
                print(f"  - {err}")

    body_html = _build_body(chosen_songs) if chosen_songs else ""
    expected_attachments = (
        _source_attachment_count(chosen_songs) if chosen_songs else 0
    )

    if args.export_html:
        if not chosen_songs:
            print("Ошибка: нет выбранных песен для экспорта")
            sys.exit(1)
        output = _export_html(args.export_html, title, body_html)
        print(f"\nHTML создан: {output}")

    # Запись через GUI сохраняет rich text и вложения.
    if args.write:
        if not chosen_songs:
            print("Ошибка: нет выбранных песен для записи")
            sys.exit(1)
        if unresolved:
            print(
                "Ошибка: программа не создана — не найдены треки: "
                + ", ".join(map(str, unresolved))
            )
            sys.exit(2)
        if args.out.lower() != "sandbox":
            print("Ошибка: запись разрешена только в Sandbox")
            sys.exit(2)
        note_id = _write_note_via_gui(
            title,
            body_html,
            [song.song.name for _, song in chosen_songs],
            parsed.font_size or 24,
            parsed.title_font_size or 34,
        )
        print(f"\nЗаметка создана: '{title}' (id: {note_id})")


if __name__ == "__main__":
    main()

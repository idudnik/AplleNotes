"""Тесты для input_parser.py."""

from input_parser import parse_input


def test_full_example():
    text = (
        "Папка: Моя программа - первая часть\n"
        "Название: Вечер джаза\n"
        "1. Песня А\n"
        "2) Песня Б\n"
        "3 - Песня В\n"
        "- Песня Г\n"
        "• Песня Д\n"
        "* Песня Е\n"
    )
    parsed = parse_input(text)
    assert parsed.folder == "Моя программа"
    assert parsed.title == "Вечер джаза"
    assert parsed.queries == [
        "Песня А",
        "Песня Б",
        "Песня В",
        "Песня Г",
        "Песня Д",
        "Песня Е",
    ]


def test_folder_format_with_minus():
    parsed = parse_input("папка форма - последовательность треков\nПесня 1")
    assert parsed.folder == "форма"
    assert parsed.queries == ["Песня 1"]


def test_markers():
    parsed = parse_input("1. Первый\n2) Второй\n3 - Третий\n- Четвёртый\n• Пятый")
    assert parsed.queries == ["Первый", "Второй", "Третий", "Четвёртый", "Пятый"]


def test_numbers_in_titles_untouched():
    parsed = parse_input("3 доктора\n1 2 3 песня\n10 песен")
    assert parsed.queries == ["3 доктора", "1 2 3 песня", "10 песен"]


def test_apostrophe_normalization():
    q1 = "It’s Alright"
    q2 = "It's Alright"
    key1 = q1.replace("’", "'").lower()
    key2 = q2.replace("’", "'").lower()
    assert key1 == key2 == "it's alright"


def test_no_folder():
    parsed = parse_input("Песня 1\nПесня 2")
    assert parsed.folder is None
    assert parsed.title is None
    assert parsed.queries == ["Песня 1", "Песня 2"]


def test_empty_lines_and_spaces():
    parsed = parse_input("\n  Песня А  \n\n   \nПесня Б")
    assert parsed.queries == ["Песня А", "Песня Б"]


def test_duplicate_warning(capsys):
    parsed = parse_input("Песня А\nПесня А")
    assert parsed.queries == ["Песня А", "Песня А"]
    captured = capsys.readouterr()
    assert "Предупреждение: дубль песни 'Песня А'" in captured.out


# ---------- Новые тесты: источник и note_hint ----------


def test_source_note():
    parsed = parse_input("Источник: РАМИС\nПесня 1")
    assert parsed.source_note == "РАМИС"
    assert parsed.queries == ["Песня 1"]


def test_source_note_with_dash():
    parsed = parse_input("Источник форма - последовательность треков\nПесня 1")
    assert parsed.source_note == "форма"
    assert parsed.queries == ["Песня 1"]


def test_track_note_hint():
    parsed = parse_input("Песня А @Заметка 1\nПесня Б")
    assert parsed.queries == ["Песня А", "Песня Б"]
    assert parsed.note_hints == ["Заметка 1", None]


def test_track_no_note_hint():
    parsed = parse_input("Песня А\nПесня Б @Заметка 2")
    assert parsed.queries == ["Песня А", "Песня Б"]
    assert parsed.note_hints == [None, "Заметка 2"]


def test_at_inside_word_is_not_hint():
    parsed = parse_input("user@host.com\nПесня 1")
    assert parsed.queries == ["user@host.com", "Песня 1"]
    assert parsed.note_hints == [None, None]


def test_source_and_hint_together():
    parsed = parse_input(
        "Источник: РАМИС\nПесня А @Заметка 1\nПесня Б"
    )
    assert parsed.source_note == "РАМИС"
    assert parsed.queries == ["Песня А", "Песня Б"]
    assert parsed.note_hints == ["Заметка 1", None]


def test_no_source_note():
    parsed = parse_input("Песня 1\nПесня 2")
    assert parsed.source_note is None
    assert parsed.note_hints == [None, None]


def test_font_sizes():
    parsed = parse_input(
        "Размер: 24\nРазмер заголовка: 36 px\nПесня 1"
    )
    assert parsed.font_size == 24
    assert parsed.title_font_size == 36
    assert parsed.queries == ["Песня 1"]

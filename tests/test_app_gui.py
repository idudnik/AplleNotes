"""Тесты подготовки входа графическим приложением."""

from app_gui import compose_input, format_build_log
from input_parser import parse_input


def test_compose_input_round_trip():
    text = compose_input(
        "Концерт",
        "Форма",
        "",
        "24",
        "34",
        "Глухарь @Петрухин Тамбов\nKilling me softly @Школа Final",
    )
    parsed = parse_input(text)
    assert parsed.title == "Концерт"
    assert parsed.folder == "Форма"
    assert parsed.font_size == 24
    assert parsed.title_font_size == 34
    assert parsed.queries == ["Глухарь", "Killing me softly"]
    assert parsed.note_hints == ["Петрухин Тамбов", "Школа Final"]


def test_format_build_log_success_hides_technical_noise():
    output = """Папка: Форма
Название программы: Концерт
Треков: 1
  [1] ok: Глухарь 83 (из Петрухин Тамбов, score=100)
Заметка создана: 'Концерт' (id: note-1)
"""
    result = format_build_log(output, 0)
    assert "📁 Папка: Форма" in result
    assert "✓ 1. Глухарь 83 (из Петрухин Тамбов)" in result
    assert "✅ Заметка создана" in result
    assert "score=" not in result


def test_format_build_log_error_hides_traceback_and_keeps_reason():
    output = """Папка: Форма
Traceback (most recent call last):
  File \"build.py\", line 1, in main
RuntimeError: Не удалось сфокусировать редактор Notes
"""
    result = format_build_log(output, 1)
    assert "❌ Заметка не создана" in result
    assert "Причина: Не удалось сфокусировать редактор Notes" in result
    assert "Traceback" not in result
    assert 'File "build.py"' not in result

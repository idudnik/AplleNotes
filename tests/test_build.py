"""Тесты безопасной сборки и HTML-экспорта."""

import build
from library import LibrarySong
from setlist import Song


SOURCE_HTML = (
    "<div>Префикс</div>"
    "<div>-----</div><div>Первая</div><div>-----</div><div>Тело 1</div>"
    "<div><br></div>"
    "<div>-----</div><div>Вторая</div><div>-----</div><div>Тело 2</div>"
    "<div><br></div><div><br></div>"
)


def _library_song(name: str, body: str, index: int) -> LibrarySong:
    return LibrarySong(
        song=Song(
            header_html=f"<div>-----</div><div>{name}</div><div>-----</div>",
            title_raw=name,
            name=name,
            body_html=body,
        ),
        source_note_id="n1",
        source_note_title="Источник",
        index_in_note=index,
    )


def test_build_body_preserves_prefix_gaps_and_tail(monkeypatch):
    monkeypatch.setattr(build, "get_note", lambda note_id: {"body": SOURCE_HTML})
    chosen = [
        (1, _library_song("Вторая", "<div>Тело 2</div>", 1)),
        (2, _library_song("Первая", "<div>Тело 1</div>", 0)),
    ]

    result = build._build_body(chosen)

    assert result.startswith("<div>Префикс</div>")
    assert result.index("Вторая") < result.index("Первая")
    assert result.endswith("<div><br></div><div><br></div>")


def test_export_html_keeps_embedded_image(tmp_path):
    data_url = "data:image/png;base64,AAAA"
    output = build._export_html(
        str(tmp_path / "program.html"),
        "A & B",
        f'<div><img src="{data_url}"></div>',
    )

    text = output.read_text(encoding="utf-8")
    assert "<title>A &amp; B</title>" in text
    assert data_url in text


def test_heading_only_removes_unparsed_song_from_prefix():
    prefix = (
        "<div><b>Название заметки</b></div>"
        "<div><br></div>"
        "<div>—————————</div>"
        "<div>Лишняя нераспознанная песня</div>"
    )

    result = build._heading_only(prefix)

    assert "Название заметки" in result
    assert "Лишняя" not in result
    assert "—————————" not in result


def test_visible_text_normalizes_tags_entities_case_and_spaces():
    value = "<div>Любовь&nbsp;ты <b>светлая</b> 118   1234</div>"
    assert build._visible_text(value) == "любовь ты светлая 118 1234"


def test_notes_document_replaces_source_heading_with_program_title():
    body = (
        "<div>Исходная заметка</div>"
        "<div>-----</div><div>Песня</div><div>-----</div><div>Тело</div>"
    )
    result = build._notes_document("Новый концерт", body)
    assert "Новый концерт" in result
    assert "Исходная заметка" not in result
    assert 'font-size:34px' in result
    assert 'font-size:24px' in result


def test_notes_document_custom_font_sizes():
    body = "<div>-----</div><div>Песня</div><div>-----</div><div>Тело</div>"
    result = build._notes_document("Концерт", body, 28, 40)
    assert 'font-size:28px' in result
    assert 'font-size:40px' in result


def test_uniform_font_size_removes_old_sizes_and_keeps_formatting():
    source = (
        '<div><span style="font-size: 26px; color: red"><b>Жирный</b></span>'
        '<font size="5" face="Arial"><i>Курсив</i></font></div>'
    )
    result = build._uniform_font_size(source, 22)
    assert "26px" not in result
    assert 'size="5"' not in result
    assert "font-size:22px" in result
    assert "<b>Жирный</b>" in result
    assert "<i>Курсив</i>" in result
    assert "color: red" in result

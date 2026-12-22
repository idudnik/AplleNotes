"""Тесты для resolver.py на стабовой библиотеке."""

import pytest
from dataclasses import replace
from library import LibrarySong, Song
from resolver import resolve, resolve_all, parse_queries, Candidate, Resolution


def _make_lib_song(
    name: str, note_id: str, note_title: str, index: int = 0, body_html: str | None = None
) -> LibrarySong:
    return LibrarySong(
        song=Song(
            header_html="",
            title_raw=name,
            name=name,
            body_html=body_html if body_html is not None else f"<div>{name}</div>",
        ),
        source_note_id=note_id,
        source_note_title=note_title,
        index_in_note=index,
    )


@pytest.fixture
def library():
    return [
        _make_lib_song("Смородина чёрная короткий клик 70", "n1", "Заметка 1"),
        _make_lib_song("Одно на двоих небо 139", "n2", "Заметка 2"),
        _make_lib_song("Пластиночка 150 сразу 1234", "n3", "Заметка 3"),
        _make_lib_song("(До встречи ) 115", "n4", "Заметка 4"),
        _make_lib_song("Любовь ты светлая 118 1234", "n5", "Заметка 5"),
        _make_lib_song("Любовь моя 120", "n6", "Заметка 6"),
    ]


def test_typo(library):
    res = resolve("Смородинна", library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Смородина чёрная короткий клик 70"
    assert res.chosen.score >= 85


def test_different_case(library):
    res = resolve("СМОРОДИНА ЧЁРНАЯ", library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Смородина чёрная короткий клик 70"


def test_yo_and_e(library):
    res = resolve("черная смородина", library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Смородина чёрная короткий клик 70"


def test_query_shorter_than_title(library):
    res = resolve("Смородина", library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Смородина чёрная короткий клик 70"


def test_word_na_inside(library):
    res = resolve("Одно на двоих", library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Одно на двоих небо 139"


def test_brackets(library):
    res = resolve("До встречи", library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "(До встречи ) 115"


def test_similar_names_ambiguous(library):
    res = resolve("Любовь", library)
    assert res.status == "ambiguous"
    assert len(res.matches) >= 2


def test_not_found(library):
    res = resolve("Неизвестная песня", library)
    assert res.status == "not_found"
    assert res.chosen is None


def test_double_in_two_notes_ambiguous():
    lib = [
        _make_lib_song("Песня Дубль 100", "n1", "Заметка 1", body_html="<div>тело</div>"),
        _make_lib_song("Песня Дубль 100", "n2", "Заметка 2", body_html="<div>тело</div>"),
    ]
    res = resolve("Песня Дубль", lib)
    assert res.status == "ok"
    assert res.chosen is not None
    assert res.chosen.duplicates_in == ["Заметка 2"]


# ---------- Регрессионные тесты: смородина vs родина ----------


@pytest.fixture
def smorondina_library():
    return [
        _make_lib_song("Смородина чёрная короткий клик 70", "n1", "Заметка 1"),
        _make_lib_song("Родина", "n2", "Заметка 2"),
        _make_lib_song("Стой Быстр клик 169", "n3", "Заметка 3"),
    ]


def test_smoronda_ok(smorondina_library):
    res = resolve("смородина", smorondina_library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Смородина чёрная короткий клик 70"


def test_rodina_ok_not_ambiguous(smorondina_library):
    res = resolve("родина", smorondina_library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Родина"


def test_smorondina_typo_ok(smorondina_library):
    res = resolve("смородинна", smorondina_library)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Смородина чёрная короткий клик 70"


def test_stoika_not_ok_for_stoy_bystr(smorondina_library):
    res = resolve("стойка", smorondina_library)
    assert res.status != "ok"
    assert res.status in ("ambiguous", "not_found")


def test_parse_queries_removes_numbering():
    text = "1. Первая песня\n2) Вторая песня\n3 - Третья песня\n- Четвёртая песня\n\n"
    queries = parse_queries(text)
    assert queries == ["Первая песня", "Вторая песня", "Третья песня", "Четвёртая песня"]


def test_resolve_all_order():
    lib = [_make_lib_song("Песня А 100", "n1", "Заметка 1")]
    resolutions = resolve_all(["Песня А", "Неизвестная"], lib)
    assert len(resolutions) == 2
    assert resolutions[0].status == "ok"
    assert resolutions[1].status == "not_found"


# ---------- Новые тесты: note_hint, preferred_note, дубли ----------


def test_note_hint_filters_by_note():
    lib = [
        _make_lib_song("Смородина чёрная 70", "n1", "Заметка РАМИС"),
        _make_lib_song("Смородина чёрная 70", "n2", "Заметка Петрухин"),
    ]
    res = resolve("сморочина", lib, note_hint="Петрухин")
    assert res.status == "ok"
    assert res.chosen.lib_song.source_note_title == "Заметка Петрухин"


def test_note_hint_no_match_in_note():
    lib = [
        _make_lib_song("Смородина чёрная 70", "n1", "Заметка РАМИС"),
    ]
    res = resolve("сморочина", lib, note_hint="Петрухин")
    assert res.status == "not_found"
    assert res.message is not None
    assert "Петрухин" in res.message


def test_preferred_note_picks_ok_candidate():
    lib = [
        _make_lib_song("Песня А 100", "n1", "Заметка РАМИС"),
        _make_lib_song("Песня Б 200", "n2", "Заметка Петрухин"),
    ]
    # Запрос "Песня" с preferred_note="РАМИС" должен выбрать Песня А
    res = resolve("песня", lib, preferred_note="РАМИС")
    assert res.status == "ok"
    assert res.chosen.lib_song.source_note_title == "Заметка РАМИС"


def test_preferred_note_no_ok_falls_back():
    lib = [
        _make_lib_song("Песня А 100", "n1", "Заметка РАМИС"),
        _make_lib_song("Песня Б 200", "n2", "Заметка Петрухин"),
    ]
    # preferred_note="Несуществующая" → нет ok candidates там, ищем по всей папке
    res = resolve("песня Б", lib, preferred_note="Несуществующая")
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Песня Б 200"


def test_identical_duplicates_ok():
    lib = [
        _make_lib_song("Песня Дубль 100", "n1", "Заметка 1", body_html="<div>тело</div>"),
        _make_lib_song("Песня Дубль 100", "n2", "Заметка 2", body_html="<div>тело</div>"),
    ]
    res = resolve("Песня Дубль", lib)
    assert res.status == "ok"  # точное совпадение одного блока
    assert res.chosen is not None
    assert "Заметка 2" in res.chosen.duplicates_in


def test_different_duplicates_ambiguous():
    lib = [
        _make_lib_song("Песня Дубль 100", "n1", "Заметка 1", body_html="<div>тело 1</div>"),
        _make_lib_song("Песня Дубль 100", "n2", "Заметка 2", body_html="<div>тело 2</div>"),
    ]
    res = resolve("Песня Дубль", lib)
    assert res.status == "ambiguous"
    assert len(res.matches) == 2


def test_low_score_duplicates_not_found():
    """БАГ: оценка ниже 70 у дублей → not_found, независимо от числа дублей."""
    lib = [
        _make_lib_song("Абсолютно уникальная песня 999", "n1", "Заметка 1", body_html="<div>x</div>"),
        _make_lib_song("Абсолютно уникальная песня 999", "n2", "Заметка 2", body_html="<div>x</div>"),
    ]
    res = resolve("совсем другое название", lib)
    assert res.status == "not_found"


def test_smорочина_does_not_show_родина_below_85():
    """Регрессия: запрос "сморочина" не должен показывать "Родина" в candidats ниже 85."""
    lib = [
        _make_lib_song("Смородина чёрная короткий клик 70", "n1", "Заметка 1"),
        _make_lib_song("Родина", "n2", "Заметка 2"),
    ]
    res = resolve("сморочина", lib)
    assert res.status == "ok"
    assert res.chosen.lib_song.song.name == "Смородина чёрная короткий клик 70"
    # Родина не должна быть в matches при оценке ниже 85
    for m in res.matches:
        assert m.lib_song.song.name != "Родина"

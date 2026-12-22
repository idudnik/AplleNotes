"""Тесты для library.py с заглушкой notes_client."""

import sys
from types import SimpleNamespace

import pytest

import library
import notes_client


class _FakeNotesClient:
    """Заглушка notes_client для тестов."""

    def __init__(self, notes_by_folder: dict[str, list[dict]]):
        self.notes_by_folder = notes_by_folder
        self.notes_html = {}  # note_id -> {"title": ..., "body": ...}
        self.read_errors = set()  # note_ids that raise on read

    def list_notes(self, folder: str) -> list[dict]:
        return list(self.notes_by_folder.get(folder, []))

    def get_note(self, note_id: str) -> dict:
        if note_id in self.read_errors:
            raise RuntimeError(f"cannot read {note_id}")
        return self.notes_html[note_id]


@pytest.fixture
def fake_client(monkeypatch):
    notes = {
        "Sandbox": [
            {"id": "n1", "title": "Концерт 1"},
            {"id": "n2", "title": "Без разделителей"},
            {"id": "n3", "title": "Ошибка чтения"},
            {"id": "n4", "title": "Пустая"},
        ]
    }
    html_3_songs = (
        "<div>-----</div>"
        "<div>Песня А 100</div>"
        "<div>-----</div>"
        "<div>тело А</div>"
        "<div><br></div>"
        "<div>-----</div>"
        "<div>Песня Б 120</div>"
        "<div>-----</div>"
        "<div>тело Б</div>"
        "<div><br></div>"
        "<div>-----</div>"
        "<div>Песня В 90</div>"
        "<div>-----</div>"
        "<div>тело В</div>"
    )
    html_no_sep = "<div>Текст без разделителей</div>"
    html_empty = ""

    notes_html = {
        "n1": {"title": "Концерт 1", "body": html_3_songs},
        "n2": {"title": "Без разделителей", "body": html_no_sep},
        "n3": {"title": "Ошибка чтения", "body": "whatever"},
        "n4": {"title": "Пустая", "body": html_empty},
    }

    client = _FakeNotesClient(notes)
    client.notes_html = notes_html
    client.read_errors = {"n3"}

    monkeypatch.setattr(library, "notes_client", client)
    monkeypatch.setattr(notes_client, "list_notes", client.list_notes)
    monkeypatch.setattr(notes_client, "get_note", client.get_note)
    return client


def test_note_with_3_songs(fake_client):
    songs, errors = library.build_library("Sandbox")
    concert_songs = [s for s in songs if s.source_note_title == "Концерт 1"]
    assert len(concert_songs) == 3
    assert concert_songs[0].song.name == "Песня А 100"
    assert concert_songs[1].song.name == "Песня Б 120"
    assert concert_songs[2].song.name == "Песня В 90"
    assert concert_songs[0].index_in_note == 0
    assert concert_songs[1].index_in_note == 1
    assert concert_songs[2].index_in_note == 2


def test_note_without_separators(fake_client):
    songs, errors = library.build_library("Sandbox")
    no_sep = [s for s in songs if s.source_note_title == "Без разделителей"]
    assert len(no_sep) == 1
    assert no_sep[0].song.name == "Без разделителей"
    assert no_sep[0].song.header_html == ""
    assert no_sep[0].song.body_html == "<div>Текст без разделителей</div>"


def test_empty_note(fake_client):
    songs, errors = library.build_library("Sandbox")
    empty = [s for s in songs if s.source_note_title == "Пустая"]
    assert len(empty) == 1
    assert empty[0].song.name == "Пустая"
    assert empty[0].song.body_html == ""


def test_note_read_error(fake_client):
    songs, errors = library.build_library("Sandbox")
    error_titles = [e for e in errors if "Ошибка чтения" in e]
    assert len(error_titles) == 1
    # Незначимые песни из этой заметки не добавлены
    assert not any(s.source_note_title == "Ошибка чтения" for s in songs)


def test_build_library_returns_tuple(fake_client):
    songs, errors = library.build_library("Sandbox")
    assert isinstance(songs, list)
    assert isinstance(errors, list)
    # Всего песен: 3 (из n1) + 1 (n2) + 1 (n4) = 5
    assert len(songs) == 5
    assert len(errors) == 1


def test_library_song_dataclass(fake_client):
    from setlist import Song

    songs, _ = library.build_library("Sandbox")
    ls = songs[0]
    assert isinstance(ls, library.LibrarySong)
    assert isinstance(ls.song, Song)
    assert ls.source_note_id == "n1"
    assert ls.source_note_title == "Концерт 1"
    assert isinstance(ls.index_in_note, int)

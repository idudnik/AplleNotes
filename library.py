"""Библиотека песен из папки Notes."""

from dataclasses import dataclass
from setlist import Song, parse
import notes_client


@dataclass
class LibrarySong:
    song: Song
    source_note_id: str
    source_note_title: str
    index_in_note: int


def _song_from_note_title(title: str, body_html: str) -> Song:
    """Создать Song из названия заметки и её тела (когда разделителей нет)."""
    return Song(
        header_html="",
        title_raw=title,
        name=title.strip(),
        body_html=body_html,
    )


def build_library(folder: str) -> tuple[list[LibrarySong], list[str]]:
    """Собрать библиотеку песен из всех заметок папки.

    Возвращает (песни, ошибки). Ошибки — заметки, которые не удалось прочитать.
    """
    songs: list[LibrarySong] = []
    errors: list[str] = []

    folders = [folder]
    list_subfolders = getattr(notes_client, "list_subfolders", None)
    if list_subfolders is not None:
        seen_folders = {folder.casefold()}
        index = 0
        while index < len(folders):
            current = folders[index]
            index += 1
            try:
                children = list_subfolders(current)
            except Exception as exc:
                errors.append(f"Подпапки {current}: {exc}")
                continue
            for child in children:
                key = child.casefold()
                if key not in seen_folders:
                    seen_folders.add(key)
                    folders.append(child)

    notes: list[dict] = []
    seen_note_ids: set[str] = set()
    for current_folder in folders:
        try:
            folder_notes = notes_client.list_notes(current_folder)
        except Exception as exc:
            errors.append(f"Папка {current_folder}: {exc}")
            continue
        for note in folder_notes:
            if note["id"] not in seen_note_ids:
                seen_note_ids.add(note["id"])
                notes.append(note)

    for note in notes:
        note_id = note["id"]
        note_title = note["title"]
        try:
            data = notes_client.get_note(note_id)
            html = data["body"]
            setlist = parse(html)
        except Exception as exc:
            errors.append(f"{note_title} ({note_id}): {exc}")
            continue

        if setlist.songs:
            for idx, song in enumerate(setlist.songs):
                songs.append(
                    LibrarySong(
                        song=song,
                        source_note_id=note_id,
                        source_note_title=note_title,
                        index_in_note=idx,
                    )
                )
        else:
            # Нет разделителей — вся заметка — одна песня
            songs.append(
                LibrarySong(
                    song=_song_from_note_title(note_title, html),
                    source_note_id=note_id,
                    source_note_title=note_title,
                    index_in_note=0,
                )
            )

    return songs, errors


def main() -> None:
    import sys

    if len(sys.argv) < 2:
        print("Использование: python3 library.py <папка>")
        return

    folder = sys.argv[1]
    songs, errors = build_library(folder)

    print(f"{'№':>3}  {'Песня':<40}  {'Из заметки'}")
    print("-" * 70)
    for i, ls in enumerate(songs, 1):
        print(f"{i:>3}  {ls.song.name:<40}  {ls.source_note_title}")
    print("-" * 70)

    note_titles = {ls.source_note_title for ls in songs}
    notes_count = len(note_titles) + len(errors)
    print(f"песен: {len(songs)}, заметок: {notes_count}, ошибок: {len(errors)}")


if __name__ == "__main__":
    main()

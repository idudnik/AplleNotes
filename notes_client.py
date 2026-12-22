"""Apple Notes client: works only with the "Sandbox" folder."""

import subprocess
from datetime import datetime
from pathlib import Path

SANDBOX_FOLDER = "Sandbox"
WRITE_FOLDERS = ["Sandbox"]
BACKUP_DIR = Path(__file__).resolve().parent / "backups"


def _applescript_escape(value: str) -> str:
    """Escape backslashes and double quotes for AppleScript string literals."""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _run(script: str) -> str:
    """Execute AppleScript via osascript; raise on error."""
    result = subprocess.run(
        ["osascript", "-e", script],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"osascript error: {result.stderr.strip()}")
    return result.stdout.rstrip("\n")


_LIST_NOTES = """
tell application "Notes"
    tell folder "{folder}"
        set output to ""
        repeat with n in every note
            set output to output & name of n & "|" & id of n & linefeed
        end repeat
        return output
    end tell
end tell
"""


def list_notes(folder: str = SANDBOX_FOLDER) -> list[dict]:
    """Return [{"id": ..., "title": ...}] for notes in the folder."""
    script = _LIST_NOTES.format(folder=_applescript_escape(folder))
    output = _run(script)
    notes = []
    for line in output.split("\n"):
        if not line:
            continue
        title, nid = line.rsplit("|", 1)
        notes.append({"id": nid, "title": title})
    return notes


_LIST_SUBFOLDERS = """
tell application "Notes"
    tell folder "{folder}"
        set output to ""
        repeat with f in every folder
            set output to output & name of f & linefeed
        end repeat
        return output
    end tell
end tell
"""


def list_subfolders(folder: str) -> list[str]:
    """Вернуть имена непосредственных подпапок Notes (только чтение)."""
    output = _run(_LIST_SUBFOLDERS.format(folder=_applescript_escape(folder)))
    return [line for line in output.splitlines() if line]


_GET_NOTE = """
tell application "Notes"
    set n to note id "{note_id}"
    set b to body of n
    return name of n & linefeed & (count of b) & linefeed & b
end tell
"""


def get_note(note_id: str) -> dict:
    """Return {"title": ..., "body": ...} for the note."""
    script = _GET_NOTE.format(note_id=_applescript_escape(note_id))
    output = _run(script)
    parts = output.split("\n", 2)
    title = parts[0]
    length = int(parts[1])
    body = parts[2][:length] if len(parts) > 2 else ""
    return {"title": title, "body": body}


_UPDATE_NOTE = """
tell application "Notes"
    set body of note id "{note_id}" to "{body}"
end tell
"""


def _safe_filename(value: str) -> str:
    """Replace characters invalid in a filename with underscores."""
    return "".join(c if c.isalnum() or c in "-_." else "_" for c in value)


def _note_in_write_folders(note_id: str) -> bool:
    """Проверяет, что заметка с note_id находится в одной из папок WRITE_FOLDERS."""
    for folder in WRITE_FOLDERS:
        for note in list_notes(folder):
            if note["id"] == note_id:
                return True
    return False


def backup_note(note_id: str) -> Path:
    """Сохранить новый, не перезаписывающий предыдущие HTML-бэкап заметки."""
    current = get_note(note_id)
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    path = BACKUP_DIR / f"{_safe_filename(note_id)}-{timestamp}.html"
    path.write_text(current["body"], encoding="utf-8")
    return path


def update_note(note_id: str, body_html: str) -> None:
    """Replace the note body with body_html (backs up old version first).

    Разрешено только для заметок в папках WRITE_FOLDERS.
    """
    if not _note_in_write_folders(note_id):
        raise PermissionError(
            f"Запись в заметку {note_id} запрещена: разрешено только в папках {WRITE_FOLDERS}"
        )
    backup_note(note_id)
    script = _UPDATE_NOTE.format(
        note_id=_applescript_escape(note_id),
        body=_applescript_escape(body_html),
    )
    _run(script)


_CREATE_NOTE = """
tell application "Notes"
    set n to make new note at folder "{folder}" with properties {{name:"{title}", body:"{body}"}}
    return id of n
end tell
"""


def create_note(folder: str, title: str, body_html: str) -> str:
    """Create a note and return its id.

    Разрешено только для папок WRITE_FOLDERS (без учёта регистра).
    """
    if folder.lower() not in [f.lower() for f in WRITE_FOLDERS]:
        raise PermissionError(
            f"Создание заметки в папке '{folder}' запрещено: разрешено только в {WRITE_FOLDERS}"
        )
    script = _CREATE_NOTE.format(
        folder=_applescript_escape(folder),
        title=_applescript_escape(title),
        body=_applescript_escape(body_html),
    )
    return _run(script).strip()


_COUNT_ATTACHMENTS_SCRIPT = """
on run argv
    tell application "Notes"
        set n to note id (item 1 of argv)
        return count of attachments of n
    end tell
end run
"""

_LIST_ATTACHMENT_NAMES_SCRIPT = """
on run argv
    tell application "Notes"
        set n to note id (item 1 of argv)
        set out to ""
        repeat with a in attachments of n
            set out to out & name of a & linefeed
        end repeat
        return out
    end tell
end run
"""


def count_attachments(note_id: str) -> int:
    """Возвращает число вложений у заметки (только чтение)."""
    result = subprocess.run(
        ["osascript", "-e", _COUNT_ATTACHMENTS_SCRIPT, note_id],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"osascript error: {result.stderr.strip()}")
    return int(result.stdout.strip())


def list_attachment_names(note_id: str) -> list[str]:
    """Возвращает список имён вложений заметки (только чтение)."""
    result = subprocess.run(
        ["osascript", "-e", _LIST_ATTACHMENT_NAMES_SCRIPT, note_id],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"osascript error: {result.stderr.strip()}")
    output = result.stdout.strip()
    if not output:
        return []
    return [line for line in output.split("\n") if line]

"""Smoke test: read first note from Sandbox and write its body back unchanged."""

from notes_client import list_notes, get_note, update_note

notes = list_notes()
if not notes:
    print("No notes found in Sandbox folder.")
else:
    note = notes[0]
    data = get_note(note["id"])
    update_note(note["id"], data["body"])
    print(f"OK: {note['title']} ({note['id']}) - body written back unchanged")

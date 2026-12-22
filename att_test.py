import subprocess, sys, time
from notes_client import list_notes, get_note, update_note
from setlist import parse, render
from ops import swap

def body_of(n):
    if isinstance(n, dict):
        for k in ("body", "body_html", "html"):
            if k in n:
                return n[k]
    return n

def count_att(note_id):
    script = ('on run argv\n'
              ' tell application "Notes" to return count of attachments of note id (item 1 of argv)\n'
              'end run')
    r = subprocess.run(["osascript", "-e", script, note_id], capture_output=True, text=True)
    return (r.stdout or r.stderr).strip()

frag = sys.argv[1] if len(sys.argv) > 1 else "COPY TEST"
note = next(n for n in list_notes("Sandbox")
            if frag.lower() in (n.get("title") or n.get("name") or "").lower())
nid = note["id"]
html = body_of(get_note(nid))
open(f"backup_{int(time.time())}.html", "w", encoding="utf-8").write(html)

print("вложений до:", count_att(nid))

# Этап A: записываем то же тело обратно
update_note(nid, html)
print("вложений после записи без изменений:", count_att(nid))
input("Посмотри заметку в Notes: картинки на месте? Enter, чтобы продолжить...")

# Этап B: меняем местами две песни и записываем
s = parse(html)
print("песен:", len(s.songs))
update_note(nid, render(swap(s, 0, 1)))
print("вложений после перестановки:", count_att(nid))
print("Теперь посмотри в Notes, не уехали ли картинки.")
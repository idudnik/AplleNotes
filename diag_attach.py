"""Диагностика вложений (картинок) в заметках Apple Notes."""

import re
import subprocess
import sys

from notes_client import list_notes, get_note


def body_of(n):
    if isinstance(n, dict):
        for k in ("body", "body_html", "html"):
            if k in n:
                return n[k]
    return n


def short(tag):
    """Обрезаем длинные base64, чтобы вывод читался."""
    return re.sub(r"(data:[^,\"'\\]{0,40},)[^\"\\']{40,}", r"\1...BASE64...", tag)


def find(folder, frag):
    for n in list_notes(folder):
        title = n.get("title") or n.get("name") or ""
        if frag.lower() in title.lower():
            return n
    raise SystemExit(f"не найдена заметка '{frag}' в папке '{folder}'")


def attachments(note_id):
    script = (
        'on run argv\n tell application "Notes"\n set n to note id (item 1 of argv)\n'
        ' set out to {}\n repeat with a in attachments of n\n set end of out to (name of a)\n'
        ' end repeat\n return out\n end tell\nend run'
    )
    r = subprocess.run(["osascript", "-e", script, note_id], capture_output=True, text=True)
    return (r.stdout or r.stderr).strip()


def main():
    if len(sys.argv) < 3:
        print("Использование: python3 diag_attach.py <папка> <фрагмент названия>")
        sys.exit(1)

    folder, frag = sys.argv[1], sys.argv[2]
    n = find(folder, frag)
    html = body_of(get_note(n["id"]))
    print(f"Заметка: {n.get('title') or n.get('name')}")
    print(f"ID: {n['id']}")
    print(f"длина HTML: {len(html)}")
    for name, pat in [
        ("img", r"<img[^>]*>"),
        ("object", r"<object.*?</object>"),
        ("attachment", r"[^<>]{0,80}attachment[^<>]{0,80}"),
        ("cid", r"[^<>]{0,60}cid:[^<>]{0,60}"),
    ]:
        found = re.findall(pat, html, flags=re.S | re.I)
        print(f"{name}: {len(found)}")
        for f in found[:3]:
            print("   ", short(f)[:300])
    print("вложения по версии Notes:", attachments(n["id"]))


if __name__ == "__main__":
    main()

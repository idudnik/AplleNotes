import sys
from notes_client import list_notes, get_note, create_note


def body_of(n):
    if isinstance(n, dict):
        for k in ("body", "body_html", "html"):
            if k in n:
                return n[k]
    return n


folder, frag = sys.argv[1], sys.argv[2]
src = next(
    n
    for n in list_notes(folder)
    if frag.lower() in (n.get("title") or n.get("name") or "").lower()
)
html = body_of(get_note(src["id"]))
print("длина:", len(html), "| <img:", html.count("<img"), "| <object:", html.count("<object"))
note_id = create_note("Sandbox", "RT test raw copy", html)
print("создана:", note_id)

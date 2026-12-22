"""Графическое приложение для сборки программы в Apple Notes."""

from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from input_parser import parse_input


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT = PROJECT_DIR / "gig_input.txt"


def compose_input(
    title: str,
    folder: str,
    source: str,
    font_size: str,
    title_font_size: str,
    tracks: str,
) -> str:
    """Собрать текст, который понимает build.py."""
    lines: list[str] = []
    if title.strip():
        lines.append(f"Название: {title.strip()}")
    if folder.strip():
        lines.append(f"Папка: {folder.strip()}")
    if source.strip():
        lines.append(f"Источник: {source.strip()}")
    if font_size.strip():
        lines.append(f"Размер: {font_size.strip()}")
    if title_font_size.strip():
        lines.append(f"Размер заголовка: {title_font_size.strip()}")
    lines.append("")
    lines.extend(line.rstrip() for line in tracks.strip().splitlines())
    return "\n".join(lines).rstrip() + "\n"


def format_build_log(output: str, returncode: int) -> str:
    """Преобразовать технический вывод build.py в короткий понятный отчёт."""
    lines = output.splitlines()
    result: list[str] = ["ПАРАМЕТРЫ"]
    tracks: list[str] = []
    warnings: list[str] = []
    error_messages: list[str] = []
    created: str | None = None
    in_traceback = False

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("Traceback (most recent call last):"):
            in_traceback = True
            continue

        if line.startswith("Папка:"):
            result.append(f"  📁 {line}")
        elif line.startswith("Источник:"):
            result.append(f"  🗒 {line}")
        elif line.startswith("Название программы:"):
            result.append(f"  ✨ {line}")
        elif line.startswith("Треков:"):
            result.append(f"  🎵 {line}")
        elif re.match(r"^\[\d+\]\s+ok", line):
            clean = re.sub(r"^\[(\d+)\]\s+ok(?: \(pick\))?:\s*", r"\1. ", line)
            clean = re.sub(r",\s*score=\d+", "", clean)
            clean = re.sub(r"\s*\(score=\d+\)", "", clean)
            tracks.append(f"  ✓ {clean}")
        elif re.match(r"^\[\d+\]\s+ambiguous", line):
            clean = re.sub(r"^\[(\d+)\]\s+ambiguous:\s*", r"\1. ", line)
            tracks.append(f"  ? {clean} — найдено несколько вариантов")
        elif re.match(r"^\[\d+\]\s+not_found", line):
            clean = re.sub(r"^\[(\d+)\]\s+not_found:\s*", r"\1. ", line)
            tracks.append(f"  ✗ {clean} — не найден")
        elif line.startswith("-> автоматически выбран") or line.startswith("-> выбран"):
            tracks.append(f"     {line}")
        elif line.startswith("Ошибки чтения заметок:"):
            warnings.append("Некоторые заметки имеют неправильную разметку:")
        elif line.startswith("-") and warnings:
            warnings.append(f"  {line}")
        elif line.startswith("Заметка создана:"):
            created = line
        elif line.startswith("Ошибка:"):
            error_messages.append(line)
        elif line.startswith("RuntimeError:") or line.startswith("ValueError:"):
            error_messages.append(line.split(":", 1)[1].strip())
        elif "execution error:" in line and not error_messages:
            reason = line.split("execution error:", 1)[1].strip()
            reason = re.sub(r"\s*\(-?\d+\)$", "", reason)
            error_messages.append(reason)
        elif in_traceback:
            # Строки стека и сериализованный AppleScript пользователю не нужны.
            continue

    if tracks:
        result.extend(["", "ТРЕКИ", *tracks])
    if warnings:
        result.extend(["", "ПРЕДУПРЕЖДЕНИЯ", *[f"  ⚠ {w}" for w in warnings]])

    result.extend(["", "РЕЗУЛЬТАТ"])
    if returncode == 0 and created:
        result.append(f"  ✅ {created}")
        result.append("  Заметка находится в папке Sandbox и готова к синхронизации.")
    elif returncode == 0:
        result.append("  ✅ Операция завершена успешно.")
    else:
        result.append("  ❌ Заметка не создана.")
        if error_messages:
            for message in dict.fromkeys(error_messages):
                result.append(f"  Причина: {message}")
        else:
            result.append("  Причина не распознана. Проверьте окно Notes и разрешения macOS.")

    return "\n".join(result) + "\n"


class SetlistApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Apple Notes — программа выступления")
        self.geometry("820x760")
        self.minsize(680, 620)

        self.title_var = tk.StringVar()
        self.folder_var = tk.StringVar(value="Форма")
        self.source_var = tk.StringVar()
        self.font_var = tk.StringVar(value="24")
        self.title_font_var = tk.StringVar(value="34")
        self.status_var = tk.StringVar(value="Готово")

        self._build_ui()
        if DEFAULT_INPUT.exists():
            self.load_file(DEFAULT_INPUT, quiet=True)

    def _build_ui(self) -> None:
        root = ttk.Frame(self, padding=16)
        root.pack(fill="both", expand=True)
        root.columnconfigure(1, weight=1)
        root.rowconfigure(7, weight=1)
        root.rowconfigure(10, weight=1)

        ttk.Label(root, text="Название новой заметки").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(root, textvariable=self.title_var).grid(row=0, column=1, columnspan=3, sticky="ew", pady=4)

        ttk.Label(root, text="Папка-источник").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(root, textvariable=self.folder_var).grid(row=1, column=1, sticky="ew", pady=4)

        ttk.Label(root, text="Предпочтительная заметка").grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(root, textvariable=self.source_var).grid(row=2, column=1, sticky="ew", pady=4)
        ttk.Label(root, text="необязательно").grid(row=2, column=2, sticky="w", padx=8)

        ttk.Label(root, text="Размер текста").grid(row=3, column=0, sticky="w", pady=4)
        ttk.Spinbox(root, from_=8, to=96, textvariable=self.font_var, width=8).grid(row=3, column=1, sticky="w")
        ttk.Label(root, text="Размер заголовка").grid(row=3, column=2, sticky="e", padx=(12, 6))
        ttk.Spinbox(root, from_=8, to=96, textvariable=self.title_font_var, width=8).grid(row=3, column=3, sticky="w")

        buttons = ttk.Frame(root)
        buttons.grid(row=4, column=0, columnspan=4, sticky="ew", pady=(10, 8))
        ttk.Button(buttons, text="Открыть список…", command=self.choose_file).pack(side="left")
        ttk.Button(buttons, text="Сохранить список…", command=self.save_file).pack(side="left", padx=8)
        ttk.Button(buttons, text="Очистить", command=self.clear_form).pack(side="left")

        ttk.Label(
            root,
            text="Треки — по одному на строку. Для точного источника: Песня @Название заметки",
        ).grid(row=6, column=0, columnspan=4, sticky="w", pady=(6, 4))

        tracks_frame = ttk.Frame(root)
        tracks_frame.grid(row=7, column=0, columnspan=4, sticky="nsew")
        tracks_frame.rowconfigure(0, weight=1)
        tracks_frame.columnconfigure(0, weight=1)
        self.tracks = tk.Text(tracks_frame, wrap="word", undo=True, font=("Menlo", 14))
        self.tracks.grid(row=0, column=0, sticky="nsew")
        tracks_scroll = ttk.Scrollbar(tracks_frame, orient="vertical", command=self.tracks.yview)
        tracks_scroll.grid(row=0, column=1, sticky="ns")
        self.tracks.configure(yscrollcommand=tracks_scroll.set)

        action = ttk.Frame(root)
        action.grid(row=8, column=0, columnspan=4, sticky="ew", pady=12)
        self.create_button = ttk.Button(
            action,
            text="Создать заметку в Sandbox",
            command=self.create_note,
        )
        self.create_button.pack(side="left")
        self.progress = ttk.Progressbar(action, mode="indeterminate", length=180)
        self.progress.pack(side="left", padx=12)
        ttk.Label(action, textvariable=self.status_var).pack(side="left")

        ttk.Label(root, text="Журнал").grid(row=9, column=0, columnspan=4, sticky="w")
        self.log = tk.Text(root, height=9, wrap="word", state="disabled", font=("Menlo", 11))
        self.log.grid(row=10, column=0, columnspan=4, sticky="nsew")

    def current_input(self) -> str:
        return compose_input(
            self.title_var.get(),
            self.folder_var.get(),
            self.source_var.get(),
            self.font_var.get(),
            self.title_font_var.get(),
            self.tracks.get("1.0", "end"),
        )

    def choose_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Открыть список треков",
            initialdir=PROJECT_DIR,
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*")],
        )
        if path:
            self.load_file(Path(path))

    def load_file(self, path: Path, quiet: bool = False) -> None:
        try:
            text = path.read_text(encoding="utf-8")
            parsed = parse_input(text)
        except Exception as exc:
            if not quiet:
                messagebox.showerror("Ошибка чтения", str(exc))
            return

        self.title_var.set(parsed.title or "")
        self.folder_var.set(parsed.folder or "Форма")
        self.source_var.set(parsed.source_note or "")
        self.font_var.set(str(parsed.font_size or 24))
        self.title_font_var.set(str(parsed.title_font_size or 34))
        track_lines = []
        for query, hint in zip(parsed.queries, parsed.note_hints):
            track_lines.append(f"{query} @{hint}" if hint else query)
        self.tracks.delete("1.0", "end")
        self.tracks.insert("1.0", "\n".join(track_lines))
        self.status_var.set(f"Открыт: {path.name}")

    def save_file(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Сохранить список треков",
            initialdir=PROJECT_DIR,
            defaultextension=".txt",
            filetypes=[("Текстовые файлы", "*.txt")],
        )
        if not path:
            return
        try:
            Path(path).write_text(self.current_input(), encoding="utf-8")
            self.status_var.set(f"Сохранён: {Path(path).name}")
        except Exception as exc:
            messagebox.showerror("Ошибка сохранения", str(exc))

    def clear_form(self) -> None:
        self.title_var.set("")
        self.folder_var.set("Форма")
        self.source_var.set("")
        self.font_var.set("24")
        self.title_font_var.set("34")
        self.tracks.delete("1.0", "end")

    def _append_log(self, text: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.configure(state="disabled")

    def create_note(self) -> None:
        if not self.title_var.get().strip():
            messagebox.showwarning("Нет названия", "Укажите название новой заметки.")
            return
        if not self.folder_var.get().strip():
            messagebox.showwarning("Нет папки", "Укажите папку-источник Notes.")
            return
        if not self.tracks.get("1.0", "end").strip():
            messagebox.showwarning("Нет треков", "Добавьте хотя бы один трек.")
            return
        try:
            font_size = int(self.font_var.get())
            title_size = int(self.title_font_var.get())
            if not 8 <= font_size <= 96 or not 8 <= title_size <= 96:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Размер шрифта", "Размер должен быть целым числом от 8 до 96.")
            return

        self.create_button.configure(state="disabled")
        self.progress.start(10)
        self.status_var.set("Создание заметки…")
        self.log.configure(state="normal")
        self.log.delete("1.0", "end")
        self.log.configure(state="disabled")
        payload = self.current_input()
        threading.Thread(target=self._run_build, args=(payload,), daemon=True).start()

    def _run_build(self, payload: str) -> None:
        try:
            result = subprocess.run(
                [sys.executable, str(PROJECT_DIR / "build.py"), "--stdin", "--write"],
                input=payload,
                text=True,
                capture_output=True,
                cwd=PROJECT_DIR,
            )
            output = result.stdout
            if result.stderr:
                output += ("\n" if output else "") + result.stderr
            self.after(0, self._finish_build, result.returncode, output)
        except Exception as exc:
            self.after(0, self._finish_build, 1, str(exc))

    def _finish_build(self, returncode: int, output: str) -> None:
        self.progress.stop()
        self.create_button.configure(state="normal")
        self._append_log(format_build_log(output, returncode))
        if returncode == 0:
            self.status_var.set("Заметка создана")
            messagebox.showinfo("Готово", "Новая заметка создана в папке Sandbox.")
        else:
            self.status_var.set("Ошибка")
            messagebox.showerror("Не удалось создать заметку", "Подробности находятся в журнале окна.")


def main() -> None:
    app = SetlistApp()
    app.mainloop()


if __name__ == "__main__":
    main()

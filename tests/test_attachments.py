"""Тесты для подсчёта вложений и обнаружения потери."""

import subprocess

import pytest
from notes_client import count_attachments


class _FakeSubprocess:
    """Заглушка subprocess.run для тестирования count_attachments."""

    def __init__(self, returncode=0, stdout="0", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


@pytest.fixture
def fake_subprocess(monkeypatch):
    calls = []

    class FakeRun:
        def __call__(self, *args, **kwargs):
            calls.append((args, kwargs))
            return _FakeSubprocess()

    monkeypatch.setattr("notes_client.subprocess.run", FakeRun())
    return calls


def test_count_attachments_returns_int(fake_subprocess):
    import subprocess

    monkeypatch = fake_subprocess  # noqa: F841
    # Переопределяем возврат для конкретного теста
    import notes_client

    original_run = subprocess.run

    def fake_run(*args, **kwargs):
        class R:
            returncode = 0
            stdout = "3"
            stderr = ""

        return R()

    notes_client.subprocess.run = fake_run
    try:
        n = count_attachments("some-id")
        assert n == 3
    finally:
        notes_client.subprocess.run = original_run


def test_count_attachments_error(fake_subprocess):
    import notes_client

    original_run = subprocess.run

    def fake_run(*args, **kwargs):
        class R:
            returncode = 1
            stdout = ""
            stderr = "Notes error"

        return R()

    notes_client.subprocess.run = fake_run
    try:
        with pytest.raises(RuntimeError, match="osascript error"):
            count_attachments("some-id")
    finally:
        notes_client.subprocess.run = original_run


def test_count_attachments_osasc_script(monkeypatch):
    """Проверяем, что вызывается правильный AppleScript с note_id."""
    calls = []

    class FakeRun:
        def __call__(self, cmd, *args, **kwargs):
            calls.append(cmd)
            class R:
                returncode = 0
                stdout = "2"
                stderr = ""
            return R()

    monkeypatch.setattr("notes_client.subprocess.run", FakeRun())
    n = count_attachments("note-123")
    assert n == 2
    assert any("note-123" in str(arg) for call in calls for arg in call)
    assert any("count of attachments" in str(arg) for call in calls for arg in call)

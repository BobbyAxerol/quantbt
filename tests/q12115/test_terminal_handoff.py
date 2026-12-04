"""Terminal publication must hold a real owner invocation after cleanup."""

from contextlib import contextmanager
import sys

from tools.q121_runtime import public15_handoff as handoff


def test_terminal_cli_passes_nonempty_command_to_owner(monkeypatch):
    captured = []

    @contextmanager
    def owner(path, *, phase, command):
        assert command and all(isinstance(value, str) for value in command)
        captured.append((path, phase, command))
        yield

    monkeypatch.setattr(handoff, "runtime_owner", owner)
    monkeypatch.setattr(handoff, "terminal", lambda *args: captured.append("terminal"))
    monkeypatch.setattr(sys, "argv", ["public15_handoff.py", "--terminal"])
    handoff.main()
    assert captured[-1] == "terminal"

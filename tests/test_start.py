"""The start script: a version check, and a plain message when no port is free."""
import socket
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import start  # noqa: E402


def test_old_python_is_refused_and_new_accepted():
    assert not start.python_ok((3, 6, 0))
    assert start.python_ok((3, 9, 0)) and start.python_ok((3, 13, 1))


def test_main_says_so_when_every_port_is_taken(monkeypatch, capsys):
    held = []
    ports = []
    for _ in range(2):
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        s.listen()
        held.append(s)
        ports.append(s.getsockname()[1])
    monkeypatch.setattr(start, "PORTS", tuple(ports))
    try:
        assert start.main() == 1
    finally:
        for s in held:
            s.close()
    assert "free" in capsys.readouterr().out


def test_main_refuses_an_old_python_with_a_message(monkeypatch, capsys):
    monkeypatch.setattr(start, "python_ok", lambda version=None: False)
    assert start.main() == 1
    assert "python.org" in capsys.readouterr().out

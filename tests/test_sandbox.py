"""Tests of VeriGate itself: each bad snippet must be stopped by the sandbox."""

import sys

import pytest

from verigate.sandbox import run_code


def test_good_code_runs() -> None:
    r = run_code("print('hello')")
    assert r.status == "ok" and r.stdout.strip() == "hello"


def test_crash_is_reported_not_raised() -> None:
    r = run_code("raise ValueError('boom')")
    assert r.status == "error" and "boom" in r.stderr


def test_infinite_loop_is_killed() -> None:
    r = run_code("while True:\n    pass", timeout=1)
    assert r.status == "timeout" and r.seconds < 5


def test_network_connect_is_blocked() -> None:
    r = run_code("import socket\nsocket.socket().connect(('127.0.0.1', 9))")
    assert r.status == "blocked"


def test_dns_lookup_is_blocked() -> None:
    r = run_code("import socket\nsocket.create_connection(('example.com', 80))")
    assert r.status == "blocked"


def test_subprocess_is_blocked() -> None:
    r = run_code("import os\nos.system('echo escaped')")
    assert r.status == "blocked" and "escaped" not in r.stdout


def test_api_keys_do_not_leak(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "sk-secret")
    r = run_code("import os\nprint(os.environ.get('OPENAI_API_KEY'))")
    assert r.stdout.strip() == "None"


def test_print_bomb_output_is_truncated() -> None:
    r = run_code("while True:\n    print('x' * 1000)", timeout=1)
    assert len(r.stdout) <= 20_000


@pytest.mark.skipif(sys.platform == "darwin", reason="macOS does not enforce memory rlimits")
def test_memory_bomb_is_stopped() -> None:
    r = run_code("x = bytearray(2 * 1024**3)", memory_mb=256)
    assert r.status == "memory"

"""Tests for LLM generation metadata, provider request formatting, and the CLI."""

import json
from pathlib import Path
from typing import Any

import pytest

from verigate import generate
from verigate.cli import main
from verigate.generate import extract_code, generate_samples
from verigate.report import load_report


def test_extract_code_unwraps_markdown_fences() -> None:
    assert extract_code("```python\nx = 1\n```\n") == "x = 1\n"
    assert extract_code("```\nx = 2\n```") == "x = 2\n"
    assert extract_code("  x = 3  ") == "x = 3\n"


def test_providers_build_expected_requests_and_parse_versions(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(generate, "_load_dotenv", lambda: None)
    monkeypatch.setenv("OPENAI_API_KEY", "dummy-openai")
    monkeypatch.setenv("GEMINI_API_KEY", "dummy-gemini")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "dummy-anthropic")

    calls: list[tuple[str, dict[str, Any], dict[str, str]]] = []

    def fake_post(
        url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float = 120.0
    ) -> dict[str, Any]:
        del timeout
        calls.append((url, payload, headers))
        if "openai.com" in url:
            return {
                "model": "gpt-4o-mini-2024-07-18",
                "choices": [{"message": {"content": "```python\nX = 1\n```"}}],
            }
        if "googleapis.com" in url:
            return {
                "modelVersion": "gemini-2.5-flash-001",
                "candidates": [{"content": {"parts": [{"text": "Y = 2"}]}}],
            }
        return {
            "model": "claude-3-5-haiku-20241022",
            "content": [{"type": "text", "text": "Z = 3"}],
        }

    monkeypatch.setattr(generate, "_post_json", fake_post)

    samples = generate_samples(
        "token_bucket",
        ["gpt-4o-mini", "gemini-2.5-flash", "claude-3-5-haiku-latest"],
        samples=1,
        temperature=0.3,
        seed=7,
        out_dir=tmp_path,
    )
    assert [s.model_version for s in samples] == [
        "gpt-4o-mini-2024-07-18",
        "gemini-2.5-flash-001",
        "claude-3-5-haiku-20241022",
    ]
    assert [s.code_path.read_text() for s in samples] == ["X = 1\n", "Y = 2\n", "Z = 3\n"]

    _openai_url, openai_payload, openai_hdr = calls[0]
    assert openai_hdr["Authorization"] == "Bearer dummy-openai"
    assert openai_payload["temperature"] == 0.3 and openai_payload["seed"] == 7

    gemini_url, gemini_payload, gemini_hdr = calls[1]
    assert "dummy-gemini" not in gemini_url
    assert gemini_hdr["x-goog-api-key"] == "dummy-gemini"
    assert gemini_payload["generationConfig"] == {"temperature": 0.3, "seed": 7}

    _, anth_payload, anth_hdr = calls[2]
    assert anth_hdr["x-api-key"] == "dummy-anthropic"
    assert "seed" not in anth_payload

    meta = json.loads(samples[0].meta_path.read_text())
    assert meta["prompt_sha256"] and "TokenBucket" in meta["prompt"]
    assert meta["model_version"] == "gpt-4o-mini-2024-07-18"
    assert meta["temperature"] == 0.3 and meta["seed"] == 7 and meta["timestamp"]


def test_missing_api_key_raises_clear_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(generate, "_load_dotenv", lambda: None)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="OPENAI_API_KEY"):
        generate_samples("token_bucket", ["gpt-4o-mini"], out_dir=tmp_path)


def test_cli_run_end_to_end_offline(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    out_json = tmp_path / "out.json"
    rc = main([
        "run",
        "--task", "token_bucket",
        "--models", "reference,file:tests/buggy/token_bucket/l5_rounds_balance.py",
        "--samples", "1",
        "--raw-dir", str(tmp_path / "raw"),
        "--out", str(out_json),
    ])
    assert rc == 0
    stdout = capsys.readouterr().out
    assert "Pass Unit (L3)" in stdout
    assert "L5:1" in stdout

    reloaded = load_report(out_json)
    assert len(reloaded) == 2
    by_model = {r.model: r for r in reloaded}
    assert by_model["reference"].passed_all
    buggy = by_model["file:tests/buggy/token_bucket/l5_rounds_balance.py"]
    assert buggy.passed_unit and buggy.caught_beyond_unit == 5

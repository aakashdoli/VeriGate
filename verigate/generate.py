"""LLM provider layer: generate N samples per model and record full reproducibility metadata."""

from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from verigate.layers.base import ROOT, TASKS

PROMPT_HEADER = (
    "Solve the following Python 3.11 programming specification.\n"
    "Return ONLY valid Python 3.11 source code implementing the module "
    "(no prose, no explanations, no tests, standard library only).\n\n"
)


@dataclass
class GeneratedSample:
    """One saved candidate implementation and its generation metadata."""

    task: str
    provider: str
    model: str
    model_version: str
    sample_id: int
    code_path: Path
    meta_path: Path
    temperature: float
    seed: int
    timestamp: str
    prompt_sha256: str


def build_prompt(task: str) -> str:
    """Wrap tasks/<task>/spec.md with output-format instructions."""
    spec_path = TASKS / task / "spec.md"
    if not spec_path.exists():
        raise FileNotFoundError(f"missing spec.md for task {task!r}")
    return f"{PROMPT_HEADER}{spec_path.read_text().strip()}\n"


def extract_code(raw: str) -> str:
    """Unwrap ```python ... ``` markdown fences if an LLM includes them."""
    m = re.search(r"```(?:python)?\s*\n(.*?)```", raw, re.DOTALL | re.IGNORECASE)
    body = m.group(1) if m else raw
    return body.strip() + "\n"


def _load_dotenv(dotenv_path: Path = ROOT / ".env") -> None:
    """Load KEY=VALUE pairs from a local .env file without overriding existing env vars."""
    if not dotenv_path.exists():
        return
    for raw_line in dotenv_path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'\"")
        if key:
            os.environ.setdefault(key, value)


def _require_key(var: str, fallback: str | None = None) -> str:
    _load_dotenv()
    key = os.environ.get(var, "").strip()
    if not key and fallback:
        key = os.environ.get(fallback, "").strip()
    if not key:
        raise RuntimeError(f"missing environment variable {var}")
    return key


def _post_json(
    url: str, payload: dict[str, Any], headers: dict[str, str], timeout: float = 120.0
) -> dict[str, Any]:
    if not url.startswith("https://"):
        raise ValueError(f"refusing non-HTTPS URL: {url}")
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return dict(json.loads(resp.read().decode("utf-8")))
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")[:400]
        raise RuntimeError(f"HTTP {exc.code} from {url}: {err_body}") from None


def _resolve_provider(model_spec: str) -> tuple[str, str]:
    if model_spec == "reference":
        return "local", "reference"
    if model_spec.startswith("file:"):
        return "local", model_spec
    if ":" in model_spec:
        prefix, name = model_spec.split(":", 1)
        return prefix.lower(), name
    low = model_spec.lower()
    if low.startswith(("gpt-", "o1-", "o3-", "o4-")):
        return "openai", model_spec
    if low.startswith("gemini-"):
        return "gemini", model_spec
    if low.startswith("claude-"):
        return "anthropic", model_spec
    raise ValueError(f"unknown model or provider: {model_spec!r}")


def _call_provider(
    model_spec: str, task: str, prompt: str, temperature: float, seed: int
) -> tuple[str, str, str]:
    provider, name = _resolve_provider(model_spec)
    if provider == "local":
        if name == "reference":
            return "local", (TASKS / task / "reference.py").read_text(), "local-reference"
        rel = Path(name.removeprefix("file:"))
        path = rel if rel.is_absolute() else ROOT / rel
        return "local", path.read_text(), f"file:{path.name}"

    if provider == "openai":
        key = _require_key("OPENAI_API_KEY")
        payload: dict[str, Any] = {
            "model": name,
            "messages": [{"role": "user", "content": prompt}],
            "seed": seed,
        }
        if not name.lower().startswith(("o1", "o3", "o4")):
            payload["temperature"] = temperature
        resp = _post_json(
            "https://api.openai.com/v1/chat/completions",
            payload,
            {"Authorization": f"Bearer {key}"},
        )
        raw = str(resp["choices"][0]["message"]["content"])
        return "openai", raw, str(resp.get("model", name))

    if provider == "gemini":
        key = _require_key("GEMINI_API_KEY", fallback="GOOGLE_API_KEY")
        resp = _post_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{name}:generateContent",
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": temperature, "seed": seed},
            },
            {"x-goog-api-key": key},
        )
        parts = resp["candidates"][0]["content"]["parts"]
        raw = "".join(str(p.get("text", "")) for p in parts)
        return "gemini", raw, str(resp.get("modelVersion", name))

    if provider == "anthropic":
        key = _require_key("ANTHROPIC_API_KEY")
        # Anthropic's Messages API rejects a `seed` parameter; record our requested seed locally.
        resp = _post_json(
            "https://api.anthropic.com/v1/messages",
            {
                "model": name,
                "max_tokens": 4096,
                "temperature": temperature,
                "messages": [{"role": "user", "content": prompt}],
            },
            {"x-api-key": key, "anthropic-version": "2023-06-01"},
        )
        blocks = [str(b["text"]) for b in resp["content"] if b.get("type") == "text"]
        return "anthropic", "".join(blocks), str(resp.get("model", name))

    raise ValueError(f"unknown model or provider: {model_spec!r}")


def generate_samples(
    task: str,
    models: list[str],
    samples: int = 1,
    *,
    temperature: float = 0.2,
    seed: int = 0,
    out_dir: Path = ROOT / "results" / "raw",
) -> list[GeneratedSample]:
    """Send `task`'s spec to each model `samples` times and write .py + .meta.json files."""
    if samples < 1:
        raise ValueError("samples must be >= 1")
    prompt = build_prompt(task)
    prompt_sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    results: list[GeneratedSample] = []

    for model in models:
        safe_model = re.sub(r"[^A-Za-z0-9._-]+", "_", model)
        model_dir = out_dir / task / safe_model
        model_dir.mkdir(parents=True, exist_ok=True)
        for i in range(samples):
            sample_seed = seed + i
            provider, raw_text, model_version = _call_provider(
                model, task, prompt, temperature, sample_seed
            )
            ts = datetime.now(UTC).isoformat()
            code_path = model_dir / f"sample_{i:02d}.py"
            meta_path = model_dir / f"sample_{i:02d}.meta.json"
            code_path.write_text(extract_code(raw_text))
            meta = {
                "task": task,
                "provider": provider,
                "model": model,
                "model_version": model_version,
                "sample_id": i,
                "temperature": temperature,
                "seed": sample_seed,
                "timestamp": ts,
                "prompt_sha256": prompt_sha,
                "prompt": prompt,
                "raw_response": raw_text,
            }
            meta_path.write_text(json.dumps(meta, indent=2) + "\n")
            results.append(
                GeneratedSample(
                    task=task,
                    provider=provider,
                    model=model,
                    model_version=model_version,
                    sample_id=i,
                    code_path=code_path,
                    meta_path=meta_path,
                    temperature=temperature,
                    seed=sample_seed,
                    timestamp=ts,
                    prompt_sha256=prompt_sha,
                )
            )
    return results

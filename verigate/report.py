"""Verification runner, JSON serialization, and summary reporting for VeriGate."""

from __future__ import annotations

import json
import platform
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from verigate.layers import verify
from verigate.layers.base import ROOT, LayerResult

_NON_FAIL = ("pass", "skipped")


@dataclass
class SampleReport:
    """Verification outcome and reproducibility metadata for one candidate solution."""

    task: str
    model: str
    sample_id: int
    impl_path: str
    layers: list[LayerResult]
    model_version: str = ""
    temperature: float = 0.0
    seed: int = 0
    timestamp: str = ""
    prompt_sha256: str = ""

    @property
    def passed_unit(self) -> bool:
        return any(r.layer == 3 and r.status == "pass" for r in self.layers)

    @property
    def passed_all(self) -> bool:
        return bool(self.layers) and all(r.status in _NON_FAIL for r in self.layers)

    @property
    def failed_layers(self) -> list[int]:
        return [r.layer for r in self.layers if r.status not in _NON_FAIL]

    @property
    def first_failing_layer(self) -> int | None:
        failed = self.failed_layers
        return failed[0] if failed else None

    @property
    def caught_beyond_unit(self) -> int | None:
        return self.first_failing_layer if (self.passed_unit and not self.passed_all) else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "task": self.task,
            "model": self.model,
            "sample_id": self.sample_id,
            "impl_path": self.impl_path,
            "model_version": self.model_version,
            "temperature": self.temperature,
            "seed": self.seed,
            "timestamp": self.timestamp,
            "prompt_sha256": self.prompt_sha256,
            "passed_unit": self.passed_unit,
            "passed_all": self.passed_all,
            "first_failing_layer": self.first_failing_layer,
            "caught_beyond_unit": self.caught_beyond_unit,
            "layers": [asdict(r) for r in self.layers],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SampleReport:
        return cls(
            task=str(data["task"]),
            model=str(data["model"]),
            sample_id=int(data["sample_id"]),
            impl_path=str(data["impl_path"]),
            layers=[
                LayerResult(
                    layer=int(r["layer"]),
                    name=str(r["name"]),
                    status=str(r["status"]),
                    details=str(r["details"]),
                )
                for r in data["layers"]
            ],
            model_version=str(data.get("model_version", "")),
            temperature=float(data.get("temperature", 0.0)),
            seed=int(data.get("seed", 0)),
            timestamp=str(data.get("timestamp", "")),
            prompt_sha256=str(data.get("prompt_sha256", "")),
        )


def evaluate_file(
    task: str,
    impl: Path,
    *,
    model: str = "local",
    sample_id: int = 0,
    model_version: str = "",
    temperature: float = 0.0,
    seed: int = 0,
    timestamp: str = "",
    prompt_sha256: str = "",
) -> SampleReport:
    """Run all 9 layers on `impl` and return a populated SampleReport."""
    resolved = impl.resolve()
    rel = str(resolved.relative_to(ROOT)) if resolved.is_relative_to(ROOT) else str(impl)
    return SampleReport(
        task=task,
        model=model,
        sample_id=sample_id,
        impl_path=rel,
        layers=verify(task, impl),
        model_version=model_version,
        temperature=temperature,
        seed=seed,
        timestamp=timestamp or datetime.now(UTC).isoformat(),
        prompt_sha256=prompt_sha256,
    )


def _group_stats(task: str, model: str, group: list[SampleReport]) -> dict[str, Any]:
    n = len(group)
    unit_pass = sum(1 for s in group if s.passed_unit)
    all_pass = sum(1 for s in group if s.passed_all)
    deeper = sum(1 for s in group if s.caught_beyond_unit is not None)
    first_counts = Counter(s.first_failing_layer for s in group if s.first_failing_layer is not None)
    all_counts = Counter(layer for s in group for layer in s.failed_layers)
    return {
        "task": task,
        "model": model,
        "samples": n,
        "unit_pass": unit_pass,
        "unit_pass_pct": round(100.0 * unit_pass / n, 1) if n else 0.0,
        "all_pass": all_pass,
        "all_pass_pct": round(100.0 * all_pass / n, 1) if n else 0.0,
        "unit_ok_deeper_fail": deeper,
        "unit_ok_deeper_fail_pct": round(100.0 * deeper / n, 1) if n else 0.0,
        "first_caught_by": {f"L{k}": first_counts[k] for k in range(1, 10) if first_counts[k]},
        "failures_by_layer": {f"L{k}": all_counts[k] for k in range(1, 10) if all_counts[k]},
    }


def summarize(samples: list[SampleReport]) -> list[dict[str, Any]]:
    """Aggregate pass rates and failure breakdown per (task, model)."""
    groups: dict[tuple[str, str], list[SampleReport]] = {}
    for s in samples:
        groups.setdefault((s.task, s.model), []).append(s)
    return [_group_stats(task, model, groups[(task, model)]) for task, model in sorted(groups)]


def _format_row(row: dict[str, Any]) -> str:
    n = row["samples"]
    unit_s = f"{row['unit_pass']}/{n} ({row['unit_pass_pct']:.0f}%)"
    all_s = f"{row['all_pass']}/{n} ({row['all_pass_pct']:.0f}%)"
    deep_s = f"{row['unit_ok_deeper_fail']}/{n} ({row['unit_ok_deeper_fail_pct']:.0f}%)"
    caught = ", ".join(f"{k}:{v}" for k, v in row["first_caught_by"].items()) or "-"
    return (
        f"| {row['task']} | {row['model']} | {n} | "
        f"{unit_s} | {all_s} | {deep_s} | {caught} |"
    )


def format_summary_table(samples: list[SampleReport]) -> str:
    """Format a GitHub-Markdown summary table comparing unit tests vs all 9 layers."""
    rows = summarize(samples)
    lines = [
        "| Task | Model | N | Pass Unit (L3) | Pass All (L1-L9) | Unit OK, Deeper Fail | First Caught By |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    lines.extend(_format_row(r) for r in rows)
    if len(rows) >= 2:
        lines.append(_format_row(_group_stats("**TOTAL**", "all", samples)))
    return "\n".join(lines)


def save_report(samples: list[SampleReport], path: Path) -> None:
    """Persist per-sample verification results, summary stats, and reproducibility metadata."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "python_version": platform.python_version(),
        "hypothesis_seed": 0,
        "summary": summarize(samples),
        "samples": [s.to_dict() for s in samples],
    }
    path.write_text(json.dumps(payload, indent=2) + "\n")


def load_report(path: Path) -> list[SampleReport]:
    """Load SampleReport records back from a saved JSON report."""
    payload = json.loads(path.read_text())
    return [SampleReport.from_dict(item) for item in payload["samples"]]

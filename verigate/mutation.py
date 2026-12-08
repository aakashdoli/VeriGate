"""Mutation testing of each task's reference test suite via mutmut.

Before trusting our tests to judge LLMs, we inject small synthetic faults
("mutants") into `tasks/<task>/reference.py` inside a temporary copy of the task
directory and measure what percentage of mutants the spec tests kill.
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from verigate.layers.base import ROOT

TASKS = ROOT / "tasks"
# Differential tests compare against `reference.py` as an oracle, so mutating
# `reference.py` in place would compare the mutant against itself; exclude them.
SPEC_TESTS = ("test_unit.py", "test_scenarios.py", "test_properties.py")


@dataclass
class MutationResult:
    """Summary of mutmut results for one task's reference solution and test suite."""

    task: str
    killed: int
    survived: int
    timeout: int
    suspicious: int
    total: int
    survivor_diffs: list[str]

    @property
    def score(self) -> float:
        return self.killed / self.total if self.total else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            **asdict(self),
            "score": round(self.score, 4),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> MutationResult:
        return cls(
            task=str(data["task"]),
            killed=int(data["killed"]),
            survived=int(data["survived"]),
            timeout=int(data["timeout"]),
            suspicious=int(data["suspicious"]),
            total=int(data["total"]),
            survivor_diffs=[str(d) for d in data.get("survivor_diffs", [])],
        )


def save_mutation(result: MutationResult, path: Path) -> None:
    """Save a MutationResult as formatted JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result.to_dict(), indent=2) + "\n")


def load_mutation(path: Path) -> MutationResult:
    """Load a MutationResult from a JSON file."""
    return MutationResult.from_dict(json.loads(path.read_text()))


def run_mutation(
    task: str,
    *,
    save_path: Path | None = None,
    timeout: float = 300,
) -> MutationResult:
    """Run mutmut on an isolated copy of `tasks/<task>` so live files stay untouched."""
    task_dir = TASKS / task
    if not (task_dir / "reference.py").exists():
        raise FileNotFoundError(f"missing reference.py for task {task!r}")

    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        (work / "tasks").mkdir()
        (work / "tasks" / "__init__.py").write_text("")
        shutil.copytree(
            task_dir,
            work / "tasks" / task,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )

        test_files = [
            f"tasks/{task}/{name}"
            for name in SPEC_TESTS
            if (work / "tasks" / task / name).exists()
        ]
        if not test_files:
            raise FileNotFoundError(f"no spec test files found for task {task!r}")

        runner = (
            f"{sys.executable} -m pytest -x -q -p no:cacheprovider "
            f"--hypothesis-seed=0 {' '.join(test_files)}"
        )
        env = {
            **os.environ,
            "PATH": f"{Path(sys.executable).parent}{os.pathsep}{os.environ.get('PATH', '')}",
            "PYTHONPATH": str(work),
        }
        p = subprocess.run(
            [
                sys.executable, "-m", "mutmut", "run", "--CI", "--no-progress",
                "--paths-to-mutate", f"tasks/{task}/reference.py",
                "--tests-dir", f"tasks/{task}",
                "--runner", runner,
            ],
            cwd=work, env=env, capture_output=True, text=True, timeout=timeout, check=False,
        )
        cache = work / ".mutmut-cache"
        if not cache.exists() or p.returncode != 0:
            raise RuntimeError(p.stderr or p.stdout or f"mutmut exited {p.returncode}")

        with sqlite3.connect(cache) as db:
            counts: dict[str, int] = dict(
                db.execute("SELECT status, COUNT(*) FROM Mutant GROUP BY status")
            )
            survivor_ids: list[int] = [
                row[0]
                for row in db.execute(
                    "SELECT id FROM Mutant WHERE status='bad_survived' ORDER BY id"
                )
            ]

        diffs = [
            subprocess.run(
                [sys.executable, "-m", "mutmut", "show", str(mid)],
                cwd=work, env=env, capture_output=True, text=True, check=False,
            ).stdout.strip()
            for mid in survivor_ids
        ]

    res = MutationResult(
        task=task,
        killed=counts.get("ok_killed", 0),
        survived=counts.get("bad_survived", 0),
        timeout=counts.get("bad_timeout", 0),
        suspicious=counts.get("ok_suspicious", 0),
        total=sum(counts.values()),
        survivor_diffs=diffs,
    )
    if save_path is not None:
        save_mutation(res, save_path)
    return res

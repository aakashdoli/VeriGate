"""Command-line interface for running VeriGate verification and mutation suites."""

from __future__ import annotations

import argparse
from pathlib import Path

from verigate.generate import generate_samples
from verigate.layers.base import ROOT, TASKS
from verigate.mutation import run_mutation
from verigate.report import SampleReport, evaluate_file, format_summary_table, save_report


def available_tasks() -> list[str]:
    """Return all task names under tasks/ that define spec.md."""
    return sorted(p.name for p in TASKS.iterdir() if p.is_dir() and (p / "spec.md").exists())


def _resolve_tasks(spec: str) -> list[str]:
    valid = available_tasks()
    if spec == "all":
        return valid
    chosen = [t.strip() for t in spec.split(",") if t.strip()]
    if not chosen:
        raise SystemExit("error: --task must name at least one task")
    for t in chosen:
        if t not in valid:
            raise SystemExit(f"error: unknown task {t!r} (available: {', '.join(valid)})")
    return chosen


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="verigate")
    sub = parser.add_subparsers(dest="command", required=True)

    run = sub.add_parser("run", help="generate and verify solutions across all 9 layers")
    run.add_argument("--task", required=True, help="task name, comma-separated list, or 'all'")
    run.add_argument("--models", required=True, help="comma-separated model specs")
    run.add_argument("--samples", type=int, default=1, help="answers per model (default: 1)")
    run.add_argument("--temperature", type=float, default=0.2, help="sampling temperature")
    run.add_argument("--seed", type=int, default=0, help="base random seed")
    run.add_argument("--raw-dir", type=Path, default=ROOT / "results" / "raw")
    run.add_argument("--out", type=Path, default=None, help="JSON report output path")

    mut = sub.add_parser("mutate", help="measure reference test suite mutation score")
    mut.add_argument("--task", required=True, help="task name, e.g. token_bucket")
    mut.add_argument("--out", type=Path, default=None, help="optional JSON output path")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "mutate":
        res = run_mutation(args.task, save_path=args.out)
        print(
            f"{res.task}: {res.killed}/{res.total} killed ({res.score:.1%}), "
            f"{res.survived} survived"
        )
        return 0

    tasks = _resolve_tasks(args.task)
    models = [m.strip() for m in args.models.split(",") if m.strip()]
    if not models:
        raise SystemExit("error: --models must name at least one model")

    reports: list[SampleReport] = []
    for task in tasks:
        generated = generate_samples(
            task,
            models,
            args.samples,
            temperature=args.temperature,
            seed=args.seed,
            out_dir=args.raw_dir,
        )
        for sample in generated:
            reports.append(
                evaluate_file(
                    task,
                    sample.code_path,
                    model=sample.model,
                    sample_id=sample.sample_id,
                    model_version=sample.model_version,
                    temperature=sample.temperature,
                    seed=sample.seed,
                    timestamp=sample.timestamp,
                    prompt_sha256=sample.prompt_sha256,
                )
            )

    default_name = f"{tasks[0]}_report.json" if len(tasks) == 1 else "experiment_report.json"
    out_path = args.out or (ROOT / "results" / default_name)
    save_report(reports, out_path)
    print(format_summary_table(reports))
    print(f"\nSaved JSON report to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

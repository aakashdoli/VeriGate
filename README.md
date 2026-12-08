# VeriGate

Research prototype: asks LLMs to solve small networking tasks, runs each answer
through 9 verification layers, and reports which layer caught which bug.

**Research question:** how often does AI code pass ordinary unit tests but fail deeper checks?

## Layout
- `tasks/<name>/` – spec, trusted reference solution, properties, BDD scenarios
- `verigate/` – the checker (generation, sandbox, layers, reporting, CLI)
- `tests/` – tests of VeriGate itself (each layer must catch a known-buggy example)
- `dashboard/` – Streamlit results viewer
- `results/` – experiment outputs

## Setup
    python3.11 -m venv .venv && source .venv/bin/activate
    pip install -e .

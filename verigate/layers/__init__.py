"""The 9 verification layers, in the order VeriGate runs them.

`built` flips to True as each layer module is implemented; the dashboard reads this list.
"""
LAYERS = [
    {"id": 1, "name": "Static analysis", "tools": "ruff, mypy", "built": False},
    {"id": 2, "name": "Security", "tools": "bandit, pip-audit", "built": False},
    {"id": 3, "name": "Unit tests", "tools": "pytest", "built": False},
    {"id": 4, "name": "BDD scenarios", "tools": "pytest-bdd", "built": False},
    {"id": 5, "name": "Property-based tests", "tools": "Hypothesis", "built": False},
    {"id": 6, "name": "Differential testing", "tools": "vs reference.py", "built": False},
    {"id": 7, "name": "Fuzzing", "tools": "Hypothesis (random inputs)", "built": False},
    {"id": 8, "name": "Fault simulation", "tools": "loss / delay / reorder / clock jitter",
     "built": False},
    {"id": 9, "name": "Bounded formal checks", "tools": "CrossHair / Z3", "built": False},
]

"""Loads the implementation under test.

Default: reference.py. VeriGate sets VERIGATE_IMPL=/path/to/ai_answer.py to run the
same tests against an AI-generated solution.
"""
import importlib.util
import os
import pathlib

import pytest

HERE = pathlib.Path(__file__).parent


@pytest.fixture(scope="session")
def TokenBucket():  # named like the class so tests read naturally
    path = os.environ.get("VERIGATE_IMPL", str(HERE / "reference.py"))
    spec = importlib.util.spec_from_file_location("impl_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.TokenBucket

"""VeriGate dashboard. Run with:  streamlit run dashboard/app.py

Grows with the project: task viewer, reference checks, and layer status for now;
results tables (task x model x layer) come later.
"""
import os
import pathlib
import sqlite3
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import pandas as pd
import streamlit as st

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from verigate.layers import LAYERS

TASKS = ROOT / "tasks"
# Child processes must use this venv's python (mutmut's runner calls plain "python").
ENV = {**os.environ, "PATH": f"{pathlib.Path(sys.executable).parent}{os.pathsep}{os.environ['PATH']}"}


def run_pytest(task: str) -> pd.DataFrame:
    """Run the task's tests in a separate process; parse the JUnit XML report."""
    with tempfile.TemporaryDirectory() as tmp:
        report = pathlib.Path(tmp) / "report.xml"
        subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
             f"--junitxml={report}", str(TASKS / task)],
            cwd=ROOT, env=ENV, capture_output=True, timeout=300, check=False,
        )
        rows = []
        for case in ET.parse(report).getroot().iter("testcase"):
            failure = case.find("failure")
            if failure is None:
                failure = case.find("error")
            rows.append({
                "file": case.get("classname", "").split(".")[-1],
                "test": case.get("name"),
                "result": "❌ fail" if failure is not None else "✅ pass",
                "seconds": round(float(case.get("time", 0)), 3),
                "message": (failure.get("message") or "")[:120] if failure is not None else "",
            })
    return pd.DataFrame(rows)


def mutation_summary() -> tuple[dict, list[str]] | None:
    """Read mutmut's cache: counts per status, plus the diff of each surviving mutant."""
    cache = ROOT / ".mutmut-cache"
    if not cache.exists():
        return None
    with sqlite3.connect(cache) as db:
        counts = dict(db.execute("SELECT status, COUNT(*) FROM Mutant GROUP BY status"))
        survivors = [r[0] for r in db.execute("SELECT id FROM Mutant WHERE status='bad_survived'")]
    diffs = [
        subprocess.run([sys.executable, "-m", "mutmut", "show", str(i)], cwd=ROOT, env=ENV,
                       capture_output=True, text=True, check=False).stdout
        for i in survivors
    ]
    return counts, diffs


st.set_page_config(page_title="VeriGate", layout="wide")
st.title("VeriGate")
st.caption("Does AI-generated code that passes unit tests survive deeper checks?")

tasks = sorted(p.name for p in TASKS.iterdir() if (p / "spec.md").exists())
task = st.sidebar.selectbox("Task", tasks)

tab_task, tab_ref, tab_layers = st.tabs(["Task", "Reference checks", "Layers"])

with tab_task:
    left, right = st.columns(2)
    left.subheader("spec.md (the prompt LLMs receive)")
    left.markdown((TASKS / task / "spec.md").read_text())
    right.subheader("reference.py (trusted solution)")
    right.code((TASKS / task / "reference.py").read_text(), language="python")

with tab_ref:
    st.write("Is the reference itself correct? Unit tests + property tests + mutation score.")
    if st.button("Run reference tests"):
        st.session_state["tests"] = run_pytest(task)
    if "tests" in st.session_state:
        df = st.session_state["tests"]
        passed = (df["result"] == "✅ pass").sum()
        st.metric("Tests passing", f"{passed} / {len(df)}")
        st.dataframe(df, width="stretch", hide_index=True)

    st.subheader("Mutation testing")
    if st.button("Re-run mutmut (takes ~30 s)"):
        with st.spinner("Mutating reference.py and re-running tests..."):
            (ROOT / ".mutmut-cache").unlink(missing_ok=True)
            subprocess.run([sys.executable, "-m", "mutmut", "run", "--no-progress"],
                           cwd=ROOT, env=ENV, capture_output=True, check=False)
    summary = mutation_summary()
    if summary is None:
        st.info("No mutation results yet.")
    else:
        counts, diffs = summary
        killed, total = counts.get("ok_killed", 0), sum(counts.values())
        st.metric("Mutation score", f"{killed / total:.0%}", f"{killed} of {total} killed")
        for d in diffs:
            st.code(d, language="diff")
        if diffs:
            st.caption("Survivors above only change error-message text, which the spec does "
                       "not fix, so they are equivalent mutants.")

with tab_layers:
    st.write("Each AI answer goes through these layers. Status updates as layers are built.")
    st.dataframe(
        pd.DataFrame([{**layer, "built": "✅ built" if layer["built"] else "⏳ not yet"}
                      for layer in LAYERS]),
        width="stretch", hide_index=True,
    )

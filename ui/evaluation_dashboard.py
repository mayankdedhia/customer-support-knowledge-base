import json

import pandas as pd
import streamlit as st

from src.config import ROOT


def render(docs):
    file = ROOT / "eval/results/latest.json"
    if not file.exists():
        st.info("Run python -m eval.run_evaluation to generate a report.")
        return
    report = json.loads(file.read_text())
    st.caption(
        f"Measured · {report['date']} · {report['model']} · Threshold {report['threshold']}"
    )
    df = pd.DataFrame(report["metrics"])
    st.bar_chart(
        df.loc[["hit1", "recall3", "recall5", "mrr", "routing", "coverage"]],
        stack=False,
    )
    df["target"] = pd.Series(
        {
            "hit1": 0.75,
            "recall3": 0.9,
            "recall5": 0.95,
            "mrr": 0.8,
            "routing": 0.9,
            "grounded": 1,
            "unsafe_count": 0,
            "escalation_recall": 1,
            "correctness": 0.9,
            "clarification": 1,
            "citations": 1,
            "false_escalation": 0.1,
            "escalation_precision": 0.85,
        }
    )
    st.dataframe(df)
    failed = st.checkbox("Only cases needing review", value=True)
    cases = {
        case["id"]: case
        for case in json.loads((ROOT / "eval/eval_dataset.json").read_text())
    }
    for r in report["rows"]:
        if (
            failed
            and r["actual"] == r["expected"]
            and not (
                r["error"]
                or r["missing"]
                or "error" in r["grade"]
                or False in r["grade"].values()
                or r["expected"] == "clarify"
                and r["final"] != "answer"
            )
        ):
            continue
        with st.expander(
            f"{r['strategy']} · {r['id']} · expected {r['expected']} · got {r['actual']} → {r['final']}"
        ):
            st.json(cases[r["id"]])
            st.json(r)

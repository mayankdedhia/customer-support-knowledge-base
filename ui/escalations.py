import json

import streamlit as st

from src.escalation import STATES, cases, update


def render(docs):
    status = st.segmented_control("Status", ["All"] + STATES, default="All")
    rows = [r for r in cases() if status in (None, "All", r["status"])]
    if not rows:
        st.info("No requests in this queue.")
    for row in rows:
        ref = row["ref"]
        with st.expander(f"{ref} · {row['status']} · {row['created']} UTC"):
            st.text(row["email"])
            st.text(row["question"])
            st.caption(row["reason"])
            ctx = json.loads(row["context"])
            for m in ctx["chat"]:
                st.text(m["role"] + " — " + m["text"])
            for hit in ctx["retrieval"]:
                if hit["id"] in docs:
                    st.caption(hit["id"] + " · " + docs[hit["id"]].metadata["title"])
            idx = STATES.index(row["status"])
            with st.form(ref):
                state = st.selectbox("Status", STATES[idx : idx + 2], key=ref + "state")
                notes = st.text_area(
                    "Resolution notes", row["notes"], key=ref + "notes"
                )
                if st.form_submit_button("Save request"):
                    update(ref, state, notes)
                    st.rerun()

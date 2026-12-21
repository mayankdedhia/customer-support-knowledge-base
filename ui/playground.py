import streamlit as st

from src.rag_pipeline import respond
from src.retriever import MODES


def render(docs):
    mode = st.radio(
        "Retrieval strategy", MODES, index=2, horizontal=True, format_func=str.title
    )
    with st.form("try"):
        q = st.text_input("Customer question", max_chars=1000)
        if st.form_submit_button("Run query", type="primary") and q.strip():
            with st.spinner("Retrieving and verifying…"):
                st.session_state.run = (mode, q, respond(q, mode))
    if "run" not in st.session_state:
        return
    used, query, r = st.session_state.run
    st.caption(f"Last run · {used} · {query}")
    for col, (name, value) in zip(
        st.columns(3),
        [
            ("Decision", r.action.title()),
            ("Evidence", r.assessment.get("evidence_status", "Skipped")),
            ("Latency", f"{r.elapsed_ms} ms"),
        ],
        strict=False,
    ):
        col.metric(name, value)
    st.text(r.message)
    st.caption(r.reason)
    if r.hits:
        st.dataframe(
            [
                {"rank": i, **hit, "source": docs[hit["id"]].metadata["source"]}
                for i, hit in enumerate(r.hits, 1)
            ],
            hide_index=True,
        )
        with st.expander("Retrieved context"):
            for hit in r.hits:
                st.text(docs[hit["id"]].page_content)
    with st.expander("Confidence assessment and verification"):
        st.json(
            dict(
                routing=r.routing,
                assessment=r.assessment,
                verification=r.verification,
                citations=r.citations,
            )
        )

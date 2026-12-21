import streamlit as st

from src.rag_pipeline import respond
from src.retriever import MODES, document_id


def render(docs):
    mode = st.radio(
        "Retrieval strategy", MODES, index=2, horizontal=True, format_func=str.title
    )
    with st.form("try"):
        q = st.text_input(
            "Customer question or document ID",
            max_chars=1000,
            placeholder="Enter a question or an ID such as ticket-1230",
        )
        if st.form_submit_button("Run query", type="primary") and q.strip():
            if document_id(q):
                st.session_state.run = ("exact", q, None)
            else:
                with st.spinner("Retrieving and verifying…"):
                    st.session_state.run = (mode, q, respond(q, mode))
    if "run" not in st.session_state:
        return
    used, query, r = st.session_state.run
    if used == "exact":
        doc = docs.get(document_id(query))
        if doc is None:
            st.info("No document matches that ID. Check the reference and try again.")
        else:
            st.caption(f"Exact ID match · {doc.metadata['source']} · {doc.id}")
            st.subheader(doc.metadata["title"])
            st.text(doc.page_content.split("\n\n", 1)[1])
        return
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

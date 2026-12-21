import streamlit as st

from src.data_loader import FILES, ROOT, load_docs
from ui import (
    auth,
    customer_chat,
    escalations,
    evaluation_dashboard,
    knowledge_base,
    playground,
    styles,
)

st.set_page_config(
    page_title="Customer Support Knowledge Base", page_icon="☁️", layout="wide"
)
styles.style()


@st.cache_data
def cached_docs(stamps):
    return load_docs()


def main():
    try:
        docs = cached_docs([(ROOT / "data" / f).stat().st_mtime_ns for f in FILES])
    except (ValueError, OSError) as e:
        if st.session_state.get("screen") == "staff":
            if auth.staff():
                st.error(str(e))
            return
        docs = {}
        st.warning(
            "Support articles are temporarily unavailable. You can still contact support."
        )
    if st.session_state.get("screen") != "staff":
        customer_chat.render(docs)
    elif auth.staff():
        st.sidebar.button("Sign out", on_click=auth.clear)
        st.title("Customer Support Knowledge Base")
        pages = {
            "Knowledge Base": knowledge_base,
            "RAG Playground": playground,
            "Escalations": escalations,
            "Evaluation": evaluation_dashboard,
        }
        page = st.radio(
            "Staff workspace",
            list(pages),
            horizontal=True,
            label_visibility="collapsed",
        )
        st.divider()
        pages[page].render(docs)


main()

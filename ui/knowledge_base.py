import streamlit as st

from src.data_loader import FILES, search

s = st.session_state


def reset():
    for k in FILES.values():
        s[k] = True


def render(docs):
    with st.sidebar:
        st.subheader("Filter by source")
        sources = [
            k
            for k in FILES.values()
            if st.checkbox(
                f"{k} ({sum(d.metadata['source'] == k for d in docs.values())})",
                key=k,
                value=True,
            )
        ]
        st.button("Reset filters", on_click=reset)
    q = st.text_input(
        "Search documents",
        placeholder="Search titles, text and document IDs",
        key="search",
    )
    results = search(docs, q, sources)
    if not results:
        s.selected = None
        st.info("No matching documents. Clear the search or select another source.")

        def clear():
            reset()
            s.search = ""

        st.button("Clear all", on_click=clear)
        return
    if s.get("selected") not in [d.id for d in results]:
        s.selected = results[0].id
    left, right = st.columns([2, 3], gap="large")
    with left:
        st.caption(f"Showing {len(results)} of {len(docs)} documents")
        with st.container(height=555, border=False):
            for d in results:
                title = d.metadata["title"]
                body = d.page_content.split("\n\n", 1)[1].removeprefix("Resolution: ")
                tag = {"FAQ": "🔵 FAQ", "Manual": "🟣 Manual", "Ticket": "🟠 Ticket"}[
                    d.metadata["source"]
                ]
                key = "result_" + ("selected_" if d.id == s.selected else "") + d.id
                st.button(
                    f"{tag} · {d.id}\n\n**{title}**\n\n{body[:80]}…",
                    key=key,
                    width="stretch",
                    on_click=s.update,
                    args=({"selected": d.id},),
                )
    with right, st.container(key="reader"):
        d = docs[s.selected]
        kind = d.metadata["source"]
        st.badge(
            kind, color={"FAQ": "blue", "Manual": "violet", "Ticket": "orange"}[kind]
        )
        st.caption(d.id)
        st.subheader(d.metadata["title"])
        st.divider()
        st.write(
            {"Ticket": "Resolution", "FAQ": "Answer", "Manual": "Documentation"}[kind]
        )
        st.text(d.page_content.split("\n\n", 1)[1].removeprefix("Resolution: "))

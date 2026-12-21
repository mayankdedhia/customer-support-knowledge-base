from uuid import uuid4

import streamlit as st

from src.escalation import feedback, submit
from src.rag_pipeline import redact, respond
from ui.auth import clear

SUGGESTIONS = {
    "Reset my password": "How do I reset my password?",
    "Fix a sync issue": "My Windows app is stuck preparing to upload. What can I do?",
    "Understand duplicate charge": "How can I check whether I was billed twice?",
    "Check storage limits": "What storage is included with each plan?",
}
s = st.session_state


def handoff(reason, hits):
    s.pending = dict(ref="ESC-" + uuid4().hex[:12].upper(), reason=reason, hits=hits)


def human():
    handoff("Customer requested a person", s.get("last_hits", []))


def request_form():
    p = s.pending
    st.subheader("Request human assistance")
    st.caption(
        "Support staff will receive your question and recent chat for email follow-up. Leave out passwords, recovery codes and payment details."
    )
    with st.form("request"):
        email = st.text_input("Email address", max_chars=254)
        question = st.text_area(
            "Your question", value=s.get("last_question", ""), max_chars=2000
        )
        if st.form_submit_button("Submit support request", type="primary"):
            try:
                context = {
                    "chat": [
                        dict(role=m["role"], text=redact(m["text"]))
                        for m in s.history[-6:]
                    ],
                    "retrieval": p["hits"],
                }
                s.receipt = submit(p["ref"], email, question, p["reason"], context)
                del s.pending
                st.rerun()
            except ValueError as e:
                st.error(str(e))
            except Exception:
                st.error("The request could not be saved. Please try again.")
    if st.button("Return to chat"):
        del s.pending
        st.rerun()


def vote(key, ids):
    value = s.get(key)
    if value is not None:
        feedback(key, value, ids)


def queue_question():
    s.submitted_question = s.chat_prompt


def render(docs):
    s.setdefault("history", [])
    with st.container(key="chat"):
        left, right = st.columns([4, 1])
        left.markdown("**☁️  CloudSync Pro support**")
        if right.button("Staff login", type="tertiary"):
            s.screen = "staff"
            st.rerun()
        st.title("Customer Support Knowledge Base")
        q = s.get("submitted_question")
        if not s.history and "pending" not in s and "receipt" not in s:
            st.subheader("How can we help you today?")
            st.caption(
                "Ask about CloudSync Pro. Please keep passwords and personal details out of chat."
            )
            cols = st.columns(2)
            for i, (label, prompt) in enumerate(SUGGESTIONS.items()):
                if cols[i % 2].button(label, width="stretch"):
                    q = prompt
        for m in s.history:
            with st.chat_message(m["role"]):
                st.text(m["text"])
                if m.get("ids"):
                    titles = list(
                        dict.fromkeys(
                            "Support troubleshooting guide"
                            if docs[k].metadata["source"] == "Ticket"
                            else docs[k].metadata["title"]
                            for k in m["ids"]
                            if k in docs
                        )
                    )
                    st.caption("Sources · " + " · ".join(titles))
                    st.feedback(
                        "thumbs",
                        key=m["key"],
                        on_change=vote,
                        args=(m["key"], m["ids"]),
                    )
        if "receipt" in s:
            st.success(
                "Request saved. Your reference is "
                + s.receipt
                + ". Staff will follow up by email."
            )
        elif "pending" in s:
            request_form()
        else:
            if q:
                with st.chat_message("user"):
                    st.text(q)
            # Keep the in-flight turn above the composer throughout retrieval.
            progress = st.empty()
            st.chat_input(
                "Ask about CloudSync Pro…",
                max_chars=1000,
                key="chat_prompt",
                on_submit=queue_question,
                disabled=bool(q),
            )
            if q:
                prev = s.get("previous", "")
                with (
                    progress.container(),
                    st.spinner(
                        "Searching support documents and checking the evidence…"
                    ),
                ):
                    result = respond(
                        q,
                        previous=prev,
                        clarification=s.history[-1]["text"] if prev else "",
                    )
                s.pop("submitted_question", None)
                s.pop("previous", None)
                s.last_question = prev + " — " + q if prev else q
                s.last_hits = result.hits
                s.history.extend(
                    [
                        dict(role="user", text=q),
                        dict(
                            role="assistant",
                            text=result.message,
                            ids=result.citations,
                            key=uuid4().hex,
                        ),
                    ]
                )
                if result.action == "clarify":
                    s.previous = q
                if result.action == "escalate":
                    handoff(result.reason, result.hits)
                st.rerun()
            st.button(
                "Talk to a human", icon=":material/support_agent:", on_click=human
            )
        if s.history or "pending" in s or "receipt" in s:
            st.button("Back to support homepage", on_click=clear, type="tertiary")

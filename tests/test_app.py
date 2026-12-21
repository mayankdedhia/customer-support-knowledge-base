from argon2 import PasswordHasher
from streamlit.testing.v1 import AppTest

from src.config import ROOT
from src.escalation import cases, submit
from src.schemas import Result
from ui import customer_chat


def start():
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()


def button(app, label):
    return next(b for b in app.button if b.label == label).click().run()


def test_staff(monkeypatch):
    monkeypatch.setattr(
        "src.config._STAFF_OVERRIDE", PasswordHasher().hash("test only")
    )
    a = start()
    assert not a.exception and not a.radio
    button(a, "Staff login")
    a.text_input[0].set_value("test only")
    button(a, "Sign in")
    assert not a.exception and a.radio
    a.text_input[0].set_value("ticket-1042").run()
    assert a.session_state["selected"] == "ticket-1042"
    for page in ["RAG Playground", "Escalations", "Evaluation"]:
        a.radio[0].set_value(page).run()
        assert not a.exception
    button(a, "Sign out")
    assert not a.radio and not a.exception


def test_customer(monkeypatch, tmp_path):
    db = tmp_path / "test.db"
    monkeypatch.setattr(customer_chat, "submit", lambda *args: submit(*args, path=db))
    a = start()
    a.chat_input[0].set_value("Please refund my payment").run()
    assert not a.exception
    a.text_input[0].set_value("customer@example.com")
    button(a, "Submit support request")
    assert a.success and len(cases(db)) == 1
    button(a, "Back to support homepage")
    monkeypatch.setattr(
        customer_chat,
        "respond",
        lambda *args, **kwargs: Result(
            action="answer", message="Example", citations=["faq-001"]
        ),
    )
    button(a, "Reset my password")
    assert len(a.chat_message) == 2 and not a.exception


def test_password_setup_and_rotation(monkeypatch, tmp_path):
    import pytest

    from src import config, setup_staff
    from ui.auth import verify

    monkeypatch.setattr(config, "ROOT", tmp_path)
    monkeypatch.setattr(config, "_STAFF_OVERRIDE", None)
    monkeypatch.setattr(setup_staff, "ROOT", tmp_path)
    (tmp_path / ".env").write_text("ANOTHER_SETTING=retained\n")
    monkeypatch.setattr(setup_staff, "getpass", lambda prompt: "short")
    with pytest.raises(SystemExit, match="too short"):
        setup_staff.main()
    assert (tmp_path / ".env").read_text() == "ANOTHER_SETTING=retained\n"
    for password in ["sixchr", "example after"]:
        monkeypatch.setattr(setup_staff, "getpass", lambda prompt, p=password: p)
        setup_staff.main()
        assert verify(password)
        data = (tmp_path / ".env").read_text()
        assert password not in data and "ANOTHER_SETTING=retained" in data
    assert not verify("sixchr")


def classify_login(system, data, schema, result):
    from src.schemas import Rewrite, Route

    if schema is Rewrite:
        return Rewrite(status="unresolved", query="")
    assert schema is Route
    if data["question"] == "login":
        return Route(
            customer_context="unspecified",
            intent="missing_customer_detail",
            clarification_question="Which method, SSO or CLI?",
            reason="Missing method",
        )
    return Route(
        customer_context="specific",
        intent="clear_question",
        clarification_question="",
        reason="Specific method",
    )


def test_login_clarifies_before_handoff(monkeypatch):
    from src import rag_pipeline

    monkeypatch.setattr(rag_pipeline, "ask", classify_login)

    def unexpected_retrieval(*args, **kwargs):
        raise AssertionError("Clarification should skip retrieval")

    monkeypatch.setattr(rag_pipeline.Retriever, "run", unexpected_retrieval)
    a = start()
    a.chat_input[0].set_value("login").run()
    assert not a.exception and a.chat_input and not a.text_input
    assert a.session_state["previous"] == "login"
    assert "SSO" in a.session_state["history"][-1]["text"]
    a.chat_input[0].set_value("login").run()
    assert not a.exception and a.text_input[0].label == "Email address"
    assert a.session_state["pending"]["reason"] == "Unresolved ambiguity"


def test_followup_stays_above_input_while_waiting(monkeypatch):
    import streamlit as st

    monkeypatch.setattr("src.rag_pipeline.ask", classify_login)

    a = start()
    a.chat_input[0].set_value("login").run()

    def pause(question, previous, clarification):
        assert "SSO" in clarification
        assert (question, previous) == ("CLI", "login")
        st.stop()

    monkeypatch.setattr(customer_chat, "respond", pause)
    a.chat_input[0].set_value("CLI").run()
    assert not a.exception and a.chat_input[0].disabled
    assert a.chat_message[-1].text[0].value == "CLI"
    elements = [e.type for e in a if e.type in ("chat_message", "chat_input")]
    assert elements == ["chat_message"] * 3 + ["chat_input"]

    monkeypatch.setattr(
        customer_chat,
        "respond",
        lambda *args, **kw: Result(action="answer", message="Use cloudsync login."),
    )
    a.run()
    assert not a.exception and not a.chat_input[0].disabled
    assert len(a.chat_message) == 4
    assert a.chat_message[-1].text[0].value == "Use cloudsync login."


def test_login_then_sso_uses_standalone_evidence(monkeypatch):
    from src import rag_pipeline as pipeline
    from src.schemas import Check, Draft

    queries = []

    def search(self, query, mode):
        queries.append(query)
        return [{"id": "manual-admin-sso", "similarity": 0.61}], 1

    def ask(system, data, schema, result):
        if schema is pipeline.Route:
            return classify_login(system, data, schema, result)
        if schema is pipeline.Rewrite:
            assert data["original"] == "login" and data["reply"] == "SSO"
            assert "SSO" in data["clarification"]
            return schema(status="resolved", query="SSO")
        assert data["question"] == "SSO"
        if schema is Draft:
            return Draft(
                intent="SSO",
                evidence_status="sufficient",
                requires_human_action=False,
                supporting_document_ids=["manual-admin-sso"],
                clarification_question="",
                reason="Documented",
                answer="SSO is available on Business.",
            )
        return Check(
            all_claims_supported=True,
            fully_answers_question=True,
            citations_correct=True,
            customer_safe=True,
        )

    monkeypatch.setattr(pipeline.Retriever, "run", search)
    monkeypatch.setattr(pipeline, "ask", ask)
    direct = pipeline.respond("SSO")
    assert direct.action == "answer"
    a = start()
    a.chat_input[0].set_value("login").run()
    a.chat_input[0].set_value("SSO").run()
    assert not a.exception and a.chat_input and not a.text_input
    assert queries == ["SSO", "SSO"]
    assert a.session_state["history"][-1]["ids"] == direct.citations
    assert a.chat_message[-1].text[0].value == direct.message

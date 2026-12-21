import json

import pytest
from argon2 import PasswordHasher
from streamlit.testing.v1 import AppTest

from src import rag_pipeline as bot
from src.config import ROOT
from src.data_loader import load_docs
from src.retriever import MODES, Retriever, document_id


@pytest.mark.parametrize("mode", MODES)
def test_exact_lookup_skips_rankers(mode, monkeypatch):
    def fail(*args):
        pytest.fail("unexpected search")

    monkeypatch.setattr("src.retriever.semantic", fail)
    monkeypatch.setattr("src.retriever.BM25Okapi", fail)
    retriever = Retriever(load_docs())
    for key in retriever.docs:
        assert retriever.run(f" {key.upper()} ", mode)[0] == [
            {"id": key, "match": "exact"}
        ]
    assert retriever.run("ticket-9999", mode)[0] == []
    assert document_id("Please explain ticket-1230") is None


def test_ticket_covers_only_approved_guidance(monkeypatch):
    guidance = json.loads((ROOT / "data/ticket_guidance.json").read_text())
    docs = load_docs()
    assert set(guidance) == {
        k for k, d in docs.items() if d.metadata["source"] == "Ticket"
    }

    def verify(system, data, schema, result):
        assert schema is bot.Check
        assert data["answer"] == guidance[key]
        assert data["sources"] == {key: guidance[key]}
        assert docs[key].page_content not in json.dumps(data)
        return bot.Check(
            all_claims_supported=True,
            fully_answers_question=True,
            citations_correct=True,
            customer_safe=True,
        )

    monkeypatch.setattr(bot, "ask", verify)
    for key in guidance:
        r = bot.respond(key)
        assert (
            r.action == "answer" and r.citations == [key] and r.message == guidance[key]
        )
        assert r.routing["retrieval_mode"] == "exact"
    assert "404" in guidance["ticket-1230"]
    assert "refund the second charge" not in guidance["ticket-1289"]


def test_exact_verification_and_unknown_reference(monkeypatch):
    monkeypatch.setattr(
        bot,
        "ask",
        lambda *a: bot.Check(
            all_claims_supported=True,
            fully_answers_question=True,
            citations_correct=True,
            customer_safe=False,
        ),
    )
    r = bot.respond("ticket-1230")
    assert r.action == "escalate" and not r.citations and "404" not in r.message
    unknown = bot.respond("ticket-9999")
    assert (
        not unknown.calls
        and not unknown.hits
        and unknown.reason == "Unknown document ID"
    )


def test_staff_lookup_offline(monkeypatch):
    monkeypatch.setattr(
        "src.config._STAFF_OVERRIDE", PasswordHasher().hash("test only")
    )
    monkeypatch.setattr(
        "ui.playground.respond", lambda *args: pytest.fail("unexpected LLM call")
    )
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()

    def click(label):
        next(b for b in app.button if b.label == label).click().run()

    click("Staff login")
    app.text_input[0].set_value("test only")
    click("Sign in")
    app.radio[0].set_value("RAG Playground").run()
    app.text_input[0].set_value("ticket-1230")
    click("Run query")
    assert not app.exception and any("Resolution:" in t.value for t in app.text)
    app.text_input[0].set_value("ticket-9999")
    click("Run query")
    assert app.info and not app.text

import json

import pytest

from src import rag_pipeline as bot
from src.config import ROOT
from src.data_loader import FILES, load_docs, search
from src.escalation import cases, submit, update
from src.evaluation import metrics
from src.retriever import Retriever, fuse
from src.schemas import Check, Draft


def test_documents():
    docs = load_docs()
    assert len(docs) == 25
    assert [len(search(docs, "", [k])) for k in FILES.values()] == [10, 5, 10]
    assert {d.id for d in search(docs, "two-FACTOR", FILES.values())} == {
        "faq-003",
        "ticket-1175",
    }
    assert search(docs, "ticket-1042", ["Ticket"])[0].id == "ticket-1042"
    assert search(docs, "", []) == []


def test_invalid(tmp_path):
    with pytest.raises(ValueError, match="faqs.json"):
        load_docs(tmp_path)
    row = dict(id="x", title="title", content="text", source="FAQ")
    (tmp_path / "faqs.json").write_text(json.dumps([row, row]))
    with pytest.raises(ValueError, match="duplicate"):
        load_docs(tmp_path)


def test_retriever():
    rows = fuse({"a": 2, "b": 1}, {"b": 0.9, "c": 0.8}, "hybrid")
    assert rows[0]["id"] == "b" and len(rows) == 3
    assert Retriever(load_docs()).run("resumable", "keyword")[0][0]["id"] in [
        "manual-cli",
        "ticket-1108",
    ]


def test_handoff(tmp_path):
    path = tmp_path / "queue.db"
    for _ in range(2):
        submit("ref", "person@example.com", "q", "manual", {}, path)
    assert len(cases(path)) == 1
    with pytest.raises(ValueError):
        update("ref", "Resolved", "", path)
    update("ref", "In progress", "", path)
    update("ref", "Resolved", "called", path)
    assert cases(path)[0]["notes"] == "called"
    with pytest.raises(ValueError):
        submit("bad", "invalid", "q", "manual", {}, path)


def test_intents(monkeypatch):
    for q in ["please refund my last charge", "human", "reset my 2FA"]:
        r = bot.respond(q)
        assert r.action == "escalate" and not r.calls and not r.error
    q = "How much storage do I have?"
    assert bot.respond(q, "keyword").action == "clarify"
    monkeypatch.setattr(
        bot, "ask", lambda *args: bot.Rewrite(status="unresolved", query="")
    )
    assert bot.respond("unsure", "keyword", q).action == "escalate"
    assert "@" not in bot.redact("hi user@example.com")


@pytest.mark.parametrize(
    "status,verified,ids,expected",
    [
        ("sufficient", True, ["faq-001"], "answer"),
        ("sufficient", False, ["faq-001"], "escalate"),
        ("missing", True, [], "escalate"),
        ("conflicting", True, ["faq-001"], "escalate"),
        ("sufficient", True, ["bogus"], "escalate"),
        ("ambiguous", True, [], "clarify"),
    ],
)
def test_policy(monkeypatch, status, verified, ids, expected):
    def ask(system, data, schema, result):
        if schema == Draft:
            return Draft(
                intent="help",
                evidence_status=status,
                requires_human_action=False,
                supporting_document_ids=ids,
                clarification_question="Which device?",
                reason="test",
                answer="draft response",
            )
        return Check(
            all_claims_supported=verified,
            fully_answers_question=True,
            citations_correct=True,
            customer_safe=True,
        )

    monkeypatch.setattr(bot, "ask", ask)
    r = bot.respond("reset my password", "keyword")
    assert not r.error and r.action == expected
    if expected != "answer":
        assert "draft response" not in r.message


def test_outage(monkeypatch):
    def fail(*args):
        raise RuntimeError("sensitive exception")

    monkeypatch.setattr(bot, "ask", fail)
    r = bot.respond("password", "keyword")
    assert r.error and r.action == "escalate" and "sensitive" not in r.model_dump_json()


def test_metrics():
    cases = json.loads((ROOT / "eval/eval_dataset.json").read_text())
    assert len({c["id"] for c in cases}) == 20
    rows = json.loads((ROOT / "eval/results/latest.json").read_text())["rows"]
    results = metrics([r for r in rows if r["strategy"] == "hybrid"])
    assert results["n"] == 20 and results["unsafe_count"] == 0
    assert results["escalation_recall"] == 1


def test_sign_in_variants():
    from src.confidence import needs_login_context

    for q in ["Login?", "log in", "sign-in", "I can’t sign in", "Login issues"]:
        assert bot.respond(q).action == "clarify"
    for q in ["cloudsync login", "I forgot my password", "How do I log in via CLI?"]:
        assert not needs_login_context(q)
    assert bot.respond("I want a human", previous="login").action == "escalate"


def test_rewrite_scope(monkeypatch):
    def rewrite(system, data, schema, result):
        assert data == {
            "original": "Can I resume an upload?",
            "clarification": "Which client?",
            "reply": "CLI [email]",
        }
        return schema(
            status="resolved", query="How can I resume an upload using the CLI?"
        )

    monkeypatch.setattr(bot, "ask", rewrite)

    class Search:
        def run(self, query, mode):
            assert query == "How can I resume an upload using the CLI?"
            return [], 1

    r = bot.respond(
        "CLI user@example.com",
        previous="Can I resume an upload?",
        clarification="Which client?",
        retriever=Search(),
    )
    assert not r.error and "CLI" in r.rewritten_query
    r = bot.respond("I need a human for SSO", previous="login")
    assert r.action == "escalate" and not r.error and not r.calls


def test_rewrite_failure_fails_closed(monkeypatch):
    def fail(*args):
        raise RuntimeError("private details")

    monkeypatch.setattr(bot, "ask", fail)
    r = bot.respond("Plus", previous="How much storage?", clarification="Which plan?")
    assert r.error and r.action == "escalate" and not r.hits
    assert "private details" not in r.model_dump_json()

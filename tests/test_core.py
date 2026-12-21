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
    monkeypatch.setattr(
        bot,
        "ask",
        lambda *args: Draft(
            request_type="specific",
            customer_context="unspecified",
            evidence_status="ambiguous",
            requires_human_action=False,
            supporting_document_ids=[],
            answer="",
            intent="missing_customer_detail",
            clarification_question="Which tier?",
            reason="Missing tier",
        ),
    )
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
                request_type="specific",
                customer_context="",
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


@pytest.mark.parametrize(
    "decision,question,expected",
    [
        ("clarify", "Which platform do you use?", "clarify"),
        ("clarify", "What is your password?", "escalate"),
        ("clarify", "", "escalate"),
        ("clarify", "Which platform? Which version?", "clarify"),
        ("escalate", "", "escalate"),
    ],
)
def test_generic_routing(monkeypatch, decision, question, expected):
    def route(system, data, schema, result):
        if schema is bot.Rephrase:
            return schema(question=question)
        assert schema is Draft
        assert data["question"] == "file upload"
        assert data["sources"] and "ticket-1108" in data["eligible_for_answer"]
        return Draft(
            request_type="specific",
            customer_context="",
            intent="upload",
            evidence_status="ambiguous",
            requires_human_action=decision == "escalate",
            supporting_document_ids=[],
            clarification_question=question,
            reason="classification",
            answer="",
        )

    monkeypatch.setattr(bot, "ask", route)
    r = bot.respond("file upload", "keyword")
    assert not r.error and r.hits and r.action == expected
    assert r.routing["decision"] == expected
    if expected == "clarify":
        assert r.message == question.split("?")[0] + "?"


def test_no_second_clarification(monkeypatch):
    def ask(system, data, schema, result):
        if schema is bot.Rewrite:
            return schema(status="resolved", query="file upload")
        assert schema is Draft
        return Draft(
            request_type="specific",
            customer_context="",
            intent="upload",
            evidence_status="ambiguous",
            requires_human_action=False,
            supporting_document_ids=[],
            clarification_question="Which platform?",
            reason="Missing detail",
            answer="",
        )

    monkeypatch.setattr(bot, "ask", ask)
    r = bot.respond(
        "files",
        "keyword",
        previous="Upload issue",
        clarification="What are you uploading?",
    )
    assert r.action == "escalate" and not r.error and r.hits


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


def test_rephrase_before_display(monkeypatch):
    def ask(system, data, schema, result):
        if schema is Draft:
            return schema(
                request_type="specific",
                customer_context="unspecified",
                evidence_status="ambiguous",
                requires_human_action=False,
                supporting_document_ids=[],
                answer="",
                intent="missing_customer_detail",
                reason="Unclear sign in method",
                clarification_question="What is your password?",
            )
        assert schema is bot.Rephrase
        assert data == {"reason": "Unclear sign in method"}
        return schema(question="Which sign-in method are you using?")

    monkeypatch.setattr(bot, "ask", ask)
    r = bot.respond("login", "keyword")
    assert r.action == "clarify" and r.message == "Which sign-in method are you using?"


@pytest.mark.parametrize(
    "status,action",
    [("sufficient", "answer"), ("ambiguous", "clarify"), ("missing", "escalate")],
)
def test_hybrid_evidence_precedes_decision(monkeypatch, status, action):
    from src import retriever

    def semantic(query, docs):
        assert query == "storage"
        return {"faq-002": 0.63, "faq-008": 0.25}

    def ask(system, data, schema, result):
        if schema is Check:
            return Check(
                all_claims_supported=True,
                fully_answers_question=True,
                citations_correct=True,
                customer_safe=True,
            )
        assert schema is Draft
        assert "faq-002" in data["sources"] and data["eligible_for_answer"] == [
            "faq-002"
        ]
        return Draft(
            intent="storage",
            request_type="specific",
            customer_context="",
            reason="assessed passages",
            evidence_status=status,
            requires_human_action=False,
            supporting_document_ids=["faq-002"],
            clarification_question="Which plan?",
            answer="Plus includes 2 TB.",
        )

    monkeypatch.setattr(retriever, "semantic", semantic)
    monkeypatch.setattr(bot, "ask", ask)
    result = bot.respond("storage")
    assert not result.error and result.action == action
    assert result.hits[0]["bm25_rank"] == result.hits[0]["vector_rank"] == 1
    assert result.routing["retrieval_mode"] == "hybrid"
    if action != "answer":
        assert "2 TB" not in result.message


@pytest.mark.parametrize(
    "excerpt,expected",
    [("SAML 2.0", "clarify"), ("", "escalate"), ("unsupported assertion", "escalate")],
)
def test_weak_hybrid_match_requires_documented_context(monkeypatch, excerpt, expected):
    monkeypatch.setattr(
        "src.retriever.semantic", lambda q, docs: {"manual-admin-sso": 0.22}
    )

    def ask(system, data, schema, result):
        assert schema is bot.WeakMatch
        return schema(
            decision="clarify",
            reason="method",
            relevant_excerpt=excerpt,
            clarification_question="Which sign-in method?",
        )

    monkeypatch.setattr(bot, "ask", ask)
    r = bot.respond("login")
    assert not r.error and r.hits and r.action == expected and not r.citations

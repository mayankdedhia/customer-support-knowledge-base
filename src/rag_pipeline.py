import json
import re
from functools import lru_cache
from time import perf_counter

from src import config as c
from src.confidence import human_request, needs_login_context, needs_plan, supported
from src.data_loader import load_docs
from src.prompts import DRAFT, VERIFY
from src.retriever import Retriever
from src.schemas import Check, Draft, Result


@lru_cache
def llm():
    from langchain_openai import ChatOpenAI

    return ChatOpenAI(model=c.MODEL, temperature=0, **c.router()).bind(
        response_format={"type": "json_object"}
    )


def ask(system, data, schema, result):
    result.calls += 1
    response = llm().invoke(
        [
            (
                "system",
                system
                + " Return JSON matching this schema: "
                + json.dumps(schema.model_json_schema()),
            ),
            ("human", json.dumps(data)),
        ]
    )
    usage = response.usage_metadata or {}
    result.input_tokens += usage.get("input_tokens", 0)
    result.output_tokens += usage.get("output_tokens", 0)
    return schema.model_validate_json(response.content, strict=True)


def redact(q):
    return re.sub(r"[\w.+-]+@[\w.-]+", "[email]", q)


def resolve_question(question, previous):
    """A named sign-in method resolves the generic login prompt."""
    reply = question.strip()
    if needs_login_context(previous) and re.fullmatch(
        r"(?:sso|single[ -]sign[ -]on|company sign[ -]in(?: \(sso\))?)[.!?]*",
        reply,
        re.I,
    ):
        return "SSO"
    return redact(
        (previous + "\nClarification: " + reply if previous else reply).strip()
    )


def respond(question, mode="hybrid", previous="", retriever=None, threshold=None):
    start = perf_counter()
    out = Result()
    q = resolve_question(question, previous)
    try:
        if not q or human_request(q):
            out.reason = "Human assistance or account action"
            out.message = "A support specialist can help with this request."
            return out
        if needs_login_context(question):
            if previous:
                out.reason = "Unresolved sign-in issue"
            else:
                out.action = "clarify"
                out.reason = "Sign-in method or issue needed"
                out.message = (
                    "What do you need help with — resetting your password, "
                    "two-factor authentication, company sign-in (SSO), "
                    "or logging in from the command line? Please don’t share passwords or codes."
                )
            return out
        retriever = retriever or Retriever(load_docs())
        out.hits, out.retrieval_ms = retriever.run(q, mode)
        if not out.hits:
            return out
        if needs_plan(previous or q):
            if not previous:
                out.action = "clarify"
                out.message = "Which plan do you use — Free, Plus, or Business?"
                out.reason = "Plan needed for a personal limit"
                return out
            if (
                len(set(re.findall(r"\b(free|plus|business)\b", question.casefold())))
                != 1
            ):
                out.reason = "Unresolved plan"
                return out
        docs = {r["id"]: retriever.docs[r["id"]].page_content for r in out.hits}
        draft = ask(DRAFT, dict(question=q, sources=docs), Draft, out)
        out.assessment = draft.model_dump(exclude={"answer"})
        out.reason = draft.reason
        if draft.requires_human_action:
            return out
        if draft.evidence_status == "ambiguous":
            if (
                not previous
                and draft.clarification_question.strip()
                and not re.search(
                    "password|code|token|email|card|secret|https?://",
                    draft.clarification_question,
                    re.IGNORECASE,
                )
            ):
                out.action = "clarify"
                out.message = draft.clarification_question
            else:
                out.reason = "Unresolved ambiguity"
            return out
        if not supported(draft, out.hits, mode, threshold):
            out.reason = "Evidence gate — " + draft.evidence_status
            return out
        ids = list(dict.fromkeys(draft.supporting_document_ids))
        check = ask(
            VERIFY,
            dict(question=q, answer=draft.answer, sources={i: docs[i] for i in ids}),
            Check,
            out,
        )
        out.verification = check.model_dump()
        if all(out.verification.values()):
            out.action = "answer"
            out.message = draft.answer
            out.citations = ids
        else:
            out.reason = "Verification failed"
    except Exception as e:
        out.error = True
        out.reason = "Provider or configuration failure — " + type(e).__name__
        out.message = "Automated support is temporarily unavailable. You can request human assistance."
    finally:
        out.elapsed_ms = round((perf_counter() - start) * 1000)
    return out

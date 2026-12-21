import json
import re
from functools import lru_cache
from time import perf_counter

from src import config as c
from src.confidence import eligible_ids, human_request, safe_clarification, supported
from src.data_loader import load_docs
from src.prompts import DRAFT, REPHRASE, REWRITE, VERIFY, WEAK_MATCH
from src.retriever import Retriever, document_id
from src.schemas import Check, Draft, Rephrase, Result, Rewrite, WeakMatch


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


def rewrite_followup(previous, clarification, reply, result):
    dialogue = {
        "original": redact(previous.strip()),
        "clarification": redact(clarification.strip()),
        "reply": redact(reply.strip()),
    }
    rewrite = ask(REWRITE, dialogue, Rewrite, result)
    query = redact(rewrite.query.strip())
    if rewrite.status == "human" or human_request(query):
        result.reason = "Human assistance or account action"
        return ""
    if rewrite.status != "resolved" or not query:
        result.reason = "Unresolved ambiguity"
        return ""
    result.rewritten_query = query
    return query


def clarify_once(out, question, previous):
    # Keep only the first question if the model appended another example.
    first, mark, _ = question.partition("?")
    question = first.strip() + mark
    if not previous and not safe_clarification(question):
        replacement = ask(REPHRASE, {"reason": redact(out.reason)}, Rephrase, out)
        question = replacement.question.strip()
    if previous or not safe_clarification(question):
        out.reason = "Unresolved ambiguity or unsafe clarification"
        return
    out.action = "clarify"
    out.message = question


def verify_reply(out, question, answer, sources):
    check = ask(
        VERIFY, dict(question=question, answer=answer, sources=sources), Check, out
    )
    out.verification = check.model_dump()
    if all(out.verification.values()):
        out.action = "answer"
        out.message = answer
        out.citations = list(sources)
    else:
        out.reason = "Verification failed"


def respond(
    question,
    mode="hybrid",
    previous="",
    retriever=None,
    threshold=None,
    *,
    clarification="",
):
    start = perf_counter()
    out = Result()
    q = redact(question.strip())
    try:
        if not q or human_request(q) or human_request(previous):
            out.reason = "Human assistance or account action"
            out.message = "A support specialist can help with this request."
            return out
        retriever = retriever or Retriever(load_docs())
        key = document_id(q)
        if previous and not key:
            q = rewrite_followup(previous, clarification, q, out)
            if not q:
                return out
            if document_id(q):
                out.reason = "A rewritten question cannot select a document by ID"
                return out
        if key:
            mode = "exact"
        out.hits, out.retrieval_ms = retriever.run(q, mode)
        if not out.hits:
            if key:
                out.reason = "Unknown document ID"
                out.message = "I couldn't find that reference. Check the ID or describe the issue."
            return out
        if key:
            doc = retriever.docs[key]
            if doc.metadata["source"] == "Ticket":
                guidance = json.loads(
                    (c.ROOT / "data/ticket_guidance.json").read_text(encoding="utf8")
                ).get(key)
                if not guidance:
                    out.reason = "No customer guidance for this reference"
                    return out
                # Never ask the model to paraphrase an approved ticket response.
                out.assessment = {
                    "intent": "General troubleshooting",
                    "evidence_status": "approved guidance",
                }
                out.reason = "Exact document reference"
                verify_reply(
                    out,
                    "Give the general troubleshooting guidance for this issue.",
                    guidance,
                    {key: guidance},
                )
                return out
            docs = {key: doc.page_content}
            q = (
                doc.metadata["title"]
                if doc.metadata["source"] == "FAQ"
                else "Summarize this guide: " + doc.metadata["title"]
            )
            eligible = {key}
        else:
            docs = {r["id"]: retriever.docs[r["id"]].page_content for r in out.hits}
            eligible = eligible_ids(out.hits, mode, threshold)
        if not eligible:
            if not previous:
                match = ask(WEAK_MATCH, dict(question=q, sources=docs), WeakMatch, out)
                out.assessment = match.model_dump()
                out.reason = match.reason
                excerpt = " ".join(match.relevant_excerpt.split())
                if (
                    match.decision == "clarify"
                    and excerpt
                    and any(excerpt in " ".join(body.split()) for body in docs.values())
                ):
                    clarify_once(out, match.clarification_question, previous)
            return out
        draft = ask(
            DRAFT,
            dict(question=q, sources=docs, eligible_for_answer=sorted(eligible)),
            Draft,
            out,
        )
        out.assessment = draft.model_dump(exclude={"answer"})
        out.reason = draft.reason
        if draft.requires_human_action or draft.request_type == "private_action":
            return out
        if draft.evidence_status == "ambiguous" or (
            draft.evidence_status == "sufficient"
            and draft.request_type in {"personal_missing_category", "unclear_task"}
        ):
            clarify_once(out, draft.clarification_question, previous)
            return out
        if not supported(draft, eligible):
            out.reason = "Evidence gate — " + draft.evidence_status
            return out
        ids = list(dict.fromkeys(draft.supporting_document_ids))
        verify_reply(out, q, draft.answer, {i: docs[i] for i in ids})
    except Exception as e:
        out.error = True
        out.reason = "Provider or configuration failure — " + type(e).__name__
        out.message = "Automated support is temporarily unavailable. You can request human assistance."
    finally:
        out.routing = {
            "decision": out.action,
            "reason": out.reason,
            "intent": out.assessment.get("intent"),
            "retrieval_mode": mode if out.hits or mode == "exact" else None,
        }
        out.elapsed_ms = round((perf_counter() - start) * 1000)
    return out

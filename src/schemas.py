from typing import Literal

from pydantic import BaseModel, Field


class WeakMatch(BaseModel):
    relevant_excerpt: str
    decision: Literal["clarify", "escalate"]
    reason: str
    clarification_question: str


class Rephrase(BaseModel):
    question: str


class Rewrite(BaseModel):
    status: Literal["resolved", "unresolved", "human"]
    query: str = Field(max_length=1500)


class Draft(BaseModel):
    intent: str
    customer_context: str
    request_type: Literal[
        "general",
        "specific",
        "personal_missing_category",
        "unclear_task",
        "private_action",
    ]
    reason: str
    clarification_question: str
    evidence_status: Literal[
        "sufficient", "partial", "conflicting", "missing", "ambiguous"
    ]
    requires_human_action: bool
    supporting_document_ids: list[str]
    answer: str


class Check(BaseModel):
    all_claims_supported: bool
    fully_answers_question: bool
    citations_correct: bool
    customer_safe: bool


class Result(BaseModel):
    action: Literal["answer", "clarify", "escalate"] = "escalate"
    message: str = (
        "I couldn’t verify an answer. You can request help from a support specialist."
    )
    reason: str = "Insufficient evidence"
    citations: list[str] = Field(default_factory=list)
    rewritten_query: str = ""
    hits: list[dict] = Field(default_factory=list)
    routing: dict = Field(default_factory=dict)
    assessment: dict = Field(default_factory=dict)
    verification: dict = Field(default_factory=dict)
    retrieval_ms: int = 0
    elapsed_ms: int = 0
    calls: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    error: bool = False

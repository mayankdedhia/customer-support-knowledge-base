# Answer and handoff policy

Confidence is a set of gates. Reciprocal rank fusion orders candidates.
Neither a rank nor a cosine score is a probability of correctness.

| Evidence or request | Customer experience |
|---|---|
| Explicit human contact, refund processing or identity recovery | Offer the support form |
| Missing customer context that could select a documented answer | Ask one safe clarifying question |
| General overview, comparison or clear request | Retrieve and verify the evidence |
| Still ambiguous after the follow-up | Offer the support form |
| Missing, conflicting or partial evidence | Withhold the draft and offer the form |
| Provider exception, invalid output or failed verification | Withhold the draft and offer the form |
| All checks pass | Show a concise answer with source labels |

After explicit handoff and account-action checks, the assistant searches
the knowledge base. The model assesses ranked passages and which IDs qualify
as evidence. For a useful overview or a documented answer, it can respond
without asking for optional details. If competing answers depend on a
customer detail, it can ask one question. A low score alone cannot justify
clarification. When no candidate meets the threshold, the model can only clarify or
escalate. A clarification requires a supporting excerpt found verbatim in
the retrieved text. If the question is already clear or the subject is
absent, offer a handoff. The confidence and verification checks still apply
to every answer.

A safety check screens the question. If rejected, the model can rephrase it
once before display. A second rejection triggers handoff. The customer gets
at most one clarification, and the reply is rewritten before a fresh search.

The contact email is entered separately and never sent through retrieval or
generation. Email-like strings are masked in chat prompts. This limited redaction
does not detect all sensitive data. Ticket citations use a public troubleshooting
label. Staff see the underlying IDs and rankings. The form creates a case only
on successful submission.

## Evidence threshold

Four development prompts were run separately from the benchmark. Browser
spreadsheet preview and Android support had best relevant similarities of
0.427 and 0.769. Retail cases reached 0.284. Lifetime subscription pricing
reached 0.410 on a related cancellation FAQ with no supporting price.
We chose 0.42 as a provisional cut between these observations.

Every cited ID must occur in the final retrieval set. Semantic mode requires
each citation to meet the threshold. Hybrid mode also accepts 90% of that
threshold (0.378) when both retrievers independently rank the same record
first. Keyword-only mode requires a positive BM25 match. The draft must still
report sufficient evidence and no account action. A separate call checks all
claims, completeness, citation support and customer safety against the cited
text. Any failed check blocks the answer.

This small calibration sample and same-model verification cannot guarantee
correctness. Expand the development set with difficult near matches and
independently review disagreements. Track unsafe answers alongside over-
escalation and coverage. Recalibrate after changing the embedding model.

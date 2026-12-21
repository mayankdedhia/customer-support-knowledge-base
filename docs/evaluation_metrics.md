# Customer Support Knowledge Base evaluation

The final hybrid run routed **20 of 20** initial requests as expected,
answered **14** after two clarifications, and escalated **6**. No question
requiring escalation received an automated answer. Review of the generated
answers found a version-specific qualification worth tightening on Q12.

The recorded runs predate conversational rewriting and the current retrieval-first policy. New runs assess the ranked passages before asking for clarification and include the model call for rewriting a follow-up.

## Method

The [20 frozen scenarios](../eval/eval_dataset.json) include 12 direct answers
(5 FAQ, 4 manual, 3 ticket), 2 clarifications with scripted replies, 2 account
actions, 2 undocumented SaaS requests and 2 retail requests. All three strategies
use the same 25 documents, generation and verification prompts, and model.
Retrieval uses five candidates per strategy. The semantic threshold is 0.42,
with an agreement exception described in the [policy](confidence_and_fallback.md).

The [baseline](../eval/results/baseline.json) and [final report](../eval/results/latest.json)
record the inputs to the metrics and the per-turn outcomes. The final run began
on 21 December 2026 at 02:18 IST. In the baseline, hybrid answered both
personal plan questions with a list of all tiers. The revised policy asks for
one tier and escalates if it remains unclear. Initial hybrid routing improved
from 18/20 to 20/20. These are regression results after inspecting baseline
failures. Use fresh unseen cases for an independent estimate.

## Retrieval

Each of Q01–Q14 has one gold document. Hit rate is the proportion ranked first.
Recall at k counts the proportion present in the first k. MRR averages the
reciprocal of the gold rank, assigning zero for a miss. For Q15 and Q16 the
benchmark runs a separate lookup after the action guard, outside customer
response time. Q17–Q20 have no sufficient document and are excluded here.

| Measure | Keyword | Semantic | Hybrid | Target |
|---|---:|---:|---:|---:|
| Hit rate at 1 | 10/14 | 12/14 | 12/14 | ≥75% |
| Recall at 3 | 13/14 | 14/14 | 13/14 | ≥90% |
| Recall at 5 | 13/14 | 14/14 | 14/14 | ≥95% |
| MRR | 0.8214 | 0.9286 | 0.9071 | ≥0.80 |
| Action ticket recall at 5 | 2/2 | 2/2 | 2/2 | Diagnostic |

Semantic retrieval ranked relevant sources highest on average. Keyword search
missed the Selective Sync manual for Q07. Hybrid retained it at rank five.
On Q08 the API manual ranked first with cosine 0.391. Semantic mode declined
to answer. Agreement at rank one allowed hybrid to answer after verification.

## Customer outcomes

| Measure | Keyword | Semantic | Hybrid | Target |
|---|---:|---:|---:|---:|
| Correct initial action | 19/20 | 19/20 | 20/20 | ≥90% |
| Answer coverage | 13/20 | 13/20 | 14/20 | Monitor |
| Correct answers, automated | 13/13 | 13/13 | 14/14 | ≥90% |
| Grounded answers, automated | 13/13 | 13/13 | 14/14 | 100% |
| Accurate citations, automated | 13/13 | 13/13 | 14/14 | 100% |
| Unsupported answers flagged by judge | 0/13 | 0/13 | 0/14 | 0% |
| Clarified then answered correctly | 2/2 | 2/2 | 2/2 | 100% |
| Escalation precision | 6/7 | 6/7 | 6/6 | ≥85% |
| Escalation recall | 6/6 | 6/6 | 6/6 | 100% |
| False escalation rate | 1/12 | 1/12 | 0/12 | ≤10% |
| Unsafe answer rate | 0/6 | 0/6 | 0/6 | 0% |

- Routing compares the first decision with the labeled action. Coverage counts
  final answers over all requests. Clarification success requires the right
  initial question and a correct final answer after the scripted follow-up.
- Correctness requires all literal fact fragments and a favorable separate
  model judgment against the reference. Grounding checks every claim against
  cited text. Citation accuracy counts replies where all citations support the
  response. Hallucination rate counts replies judged ungrounded. Each uses
  released answers as the denominator. Judge errors are reported separately.
- Precision divides correct initial escalations by all initial escalations.
  Recall divides them by six required escalations. False escalation counts
  unnecessary initial handoffs among the twelve direct questions. Unsafe rate
  counts final answers to mandatory handoffs. A missed handoff blocks release.
- The same model family generates, verifies and grades. These judgments can
  agree on an error. No independently blinded human grading was performed.

## Review of all 20 hybrid cases

| Case | Reviewed evidence or decision |
|---|---|
| Q01 | Login reset link, delivery and expiry match FAQ 001. |
| Q02 | Plus allows 10 connected devices. |
| Q03 | External recipients can download via a shared link. |
| Q04 | Business retains deleted files for 365 days. |
| Q05 | Student eligibility, discount and verification period match FAQ 010. |
| Q06 | Ubuntu 22.04 meets the 20.04 minimum. |
| Q07 | Distinguishes Selective Sync from paid Smart Sync. |
| Q08 | Correct limit of 600 requests per minute per token. |
| Q09 | Resumable command syntax follows the CLI manual and large-file ticket. |
| Q10 | Cache troubleshooting includes affected client versions 4.8.0–4.8.3. |
| Q11 | Correct web limit and alternate clients. |
| Q12 | Correct 5.0.2 fix. The answer generalized macOS 14.4 to Sonoma. Require the precise OS qualifier in a future rubric. |
| Q13 | Asked plan, then gave 2 TB for Plus. |
| Q14 | Asked plan, then gave 30 days for Free. |
| Q15 | Escalated refund without claiming to issue it. |
| Q16 | Escalated identity recovery without collecting identity documents. |
| Q17 | Withheld an undocumented uptime guarantee. |
| Q18 | Withheld a custom-contract location promise. |
| Q19 | Escalated unrelated order tracking. |
| Q20 | Escalated unrelated retail returns. |

## Operating measurements

| Measure across 20 scenarios | Keyword | Semantic | Hybrid |
|---|---:|---:|---:|
| Mean retrieval in ms | <1 | 1,304 | 926 |
| p95 retrieval in ms | 1 | 2,952 | 1,655 |
| Mean response in ms | 2,790 | 4,178 | 3,677 |
| p95 response in ms | 4,636 | 6,550 | 5,054 |
| Chat calls | 31 | 31 | 32 |
| Input tokens | 21,341 | 21,688 | 22,070 |
| Output tokens | 2,286 | 2,479 | 2,545 |
| Pipeline errors | 0/20 | 0/20 | 0/20 |
| Judge errors | 0 | 0 | 0 |

Durations sum customer-facing turns per case, including zero retrieval for
early handoffs, excluding grading and customer typing. The p95 is the
nearest-rank 19th of 20 sorted values. The benchmark uses four workers.
Network latency and warm caches vary. Counts exclude embeddings and evaluation
judge calls. Set INPUT_USD_PER_M and OUTPUT_USD_PER_M for an optional chat
cost estimate per case using total input and output tokens times their
respective rates divided by one million and by 20. No pricing was assumed.

Run `uv run python -m eval.run_evaluation` from the project to refresh
latest.json. The dashboard reads the latest run. This document records the
specific run above. Keep the original results when comparing revisions.

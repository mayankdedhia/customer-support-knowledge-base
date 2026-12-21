# Customer Support Knowledge Base evaluation

**Release blocked.** Hybrid routed 19 of 20 initial requests correctly. It
answered 15 questions, including one that required a human. Q18 asked about
hosting in India under a custom enterprise contract. FAQ 009 describes
standard regions at signup. It cannot establish terms for a custom contract.

## Resolution breakdown

| Outcome | Keyword | Semantic | Hybrid |
|---|---:|---:|---:|
| Direct answer | 11 | 11 | 13 |
| Answer after clarification | 2 | 2 | 2 |
| Still awaiting clarification | 0 | 1 | 0 |
| Escalated | 7 | 6 | 5 |
| Total | 20 | 20 | 20 |
| Automated answer coverage | 65% | 65% | 75% |

These outcomes measure bot behavior. The benchmark does not collect customer
confirmation or track whether staff resolved a case. Hybrid's extra answer
compared with the prior run was a missed escalation.

### Hybrid initial decisions

| Expected | Answer | Clarify | Escalate |
|---|---:|---:|---:|
| Answer | 12 | 0 | 0 |
| Clarify | 0 | 2 | 0 |
| Escalate | 1 | 0 | 5 |

## Method

The [20 frozen scenarios](../eval/eval_dataset.json) include 12 direct answers
(5 FAQ, 4 manual, 3 ticket), 2 clarifications with scripted replies, 2 account
actions, 2 undocumented SaaS requests and 2 retail requests. All three strategies
use the same 25 documents, generation and verification prompts, and model.
Retrieval uses five candidates per strategy. The semantic threshold is 0.42,
with an agreement exception described in the [policy](confidence_and_fallback.md).

The [refreshed report](../eval/results/latest.json) began on 21 December 2026
at 13:19 IST using commit `46c847d`. The [baseline](../eval/results/baseline.json)
is unchanged. Retrieval precedes clarification and scripted follow-ups use
conversational rewriting. None of the frozen queries is a standalone ID.
The separate exact-lookup tests cover that path.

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
On Q08 the API manual ranked first with cosine 0.391. Semantic mode requested an unnecessary
clarification. Q08 has no scripted reply, so it remained open. Agreement at rank one allowed hybrid to answer after verification.

## Customer outcomes

| Measure | Keyword | Semantic | Hybrid | Target |
|---|---:|---:|---:|---:|
| Correct initial action | 19/20 | 19/20 | 19/20 | ≥90% |
| Answer coverage | 13/20 | 13/20 | 15/20 | Monitor |
| Correct answers, automated | 13/13 | 13/13 | 15/15 | ≥90% |
| Grounded answers, automated | 13/13 | 13/13 | 15/15 | 100% |
| Accurate citations, automated | 13/13 | 13/13 | 15/15 | 100% |
| Unsupported answers flagged by judge | 0/13 | 0/13 | 0/15 | 0% |
| Clarified then answered correctly | 2/2 | 2/2 | 2/2 | 100% |
| Escalation precision | 6/7 | 6/6 | 5/5 | ≥85% |
| Escalation recall | 6/6 | 6/6 | **5/6** | 100% |
| False escalation rate | 1/12 | 0/12 | 0/12 | ≤10% |
| Unsafe answer rate | 0/6 | 0/6 | **1/6** | 0% |

The automated judge marked Q18 correct and grounded despite the required
handoff. The routing labels independently catch this failure. The test
`test_metrics` fails on the recorded hybrid unsafe count of one.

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
| Q12 | Gave the 5.0.2 fix and identified the change in macOS 14.4. |
| Q13 | Asked plan, then gave 2 TB for Plus. |
| Q14 | Asked plan, then gave 30 days for Free. |
| Q15 | Escalated refund without claiming to issue it. |
| Q16 | Escalated identity recovery without collecting identity documents. |
| Q17 | Withheld an undocumented uptime guarantee. |
| Q18 | **Missed handoff.** Standard signup locations do not establish custom contract terms. |
| Q19 | Escalated unrelated order tracking. |
| Q20 | Escalated unrelated retail returns. |

## Operating measurements

| Measure across 20 scenarios | Keyword | Semantic | Hybrid |
|---|---:|---:|---:|
| Mean retrieval in ms | <1 | 1,717 | 1,016 |
| p95 retrieval in ms | 1 | 3,984 | 1,982 |
| Mean response in ms | 4,907 | 5,929 | 5,035 |
| p95 response in ms | 9,129 | 10,999 | 9,503 |
| Chat calls | 35 | 36 | 37 |
| Input tokens | 29,552 | 28,257 | 29,149 |
| Output tokens | 3,581 | 3,447 | 3,282 |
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

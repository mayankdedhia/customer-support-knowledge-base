# Customer Support Knowledge Base — Implementation plan

**First release · CloudSync Pro · 21 December 2026**

Build a local Streamlit application that helps customers resolve common support issues. The assistant should answer from documented evidence, ask one clarifying question when a single detail is missing, and offer a human handoff when it cannot safely answer. Staff need a separate workspace to inspect evidence, handle requests and evaluate the assistant.

Use ShopEasy’s two-pane knowledge base as the design reference. Start with the existing SaaS corpus. Retail questions test whether the assistant recognizes the limits of its knowledge. Supporting a retail business later requires its own reviewed documents and evaluation cases.

## 1. Customer and staff workflows

### Customer chat

Open with the application name, a CloudSync Pro greeting and four suggested topics covering passwords, sync, billing and storage. Keep the conversation centered and the question field easy to reach.

1. Accept a question, show search and verification progress, and retain chat history for the session.
2. Display verified answers with source labels and helpfulness feedback. Keep raw tickets, retrieval scores and internal notes private.
3. If one missing detail prevents a reliable answer, ask for it once. Combine the reply with the original question. If uncertainty remains, offer a handoff.
4. Make **Talk to a human** available without requiring a failed search. Collect an email address and an editable question. Explain which recent messages staff will receive.
5. Save the case once and show its reference only after storage succeeds. Staff follow up manually by email. Allow the customer to start a new conversation.

### Staff workspace

Require server-side authentication before rendering staff data. For the local release, store an Argon2 password hash and disable staff access until it is configured. Clear the session on sign-out.

| View | Staff task |
|---|---|
| Knowledge Base | Search titles, bodies and IDs. Filter by source. Select a result to read the full document. |
| RAG Playground | Compare keyword, semantic and hybrid results. Inspect ranks, retrieved text, evidence checks, routing and latency. |
| Escalations | Review the question, contact details, recent conversation, evidence and reason. Record notes and move the case from Open to In progress to Resolved. |
| Evaluation | Compare measured outcomes with targets and inspect individual failures. Show how to generate results when no report exists. |

Use a wide staff layout with sidebar filters, a 40% results pane and a 60% reader. Show counts and short previews. Preserve valid selections across reruns, select the first available match otherwise, and clear stale details when no results remain. Provide a reset action. Display technical paths, placeholders and commands literally.

Use Source Sans 3, cloud blue (#2563EB), mist (#F5F8FC), white reading surfaces and slate text (#172B4D). Pair status colors with text, keep keyboard focus visible and stack panels on narrow screens.

## 2. Data and retrieval

Use Python 3.12, uv, Streamlit, LangChain, Pinecone, OpenRouter, BM25, SQLite, Pandas, Jupyter and pytest. Share the Python pipeline across the app, notebooks and evaluation runner.

| Source | Records | Reader presentation |
|---|---:|---|
| [FAQs](../data/faqs.json) | 10 | Question and answer |
| [Manuals](../data/manuals.json) | 5 | Section title and instructions |
| [Tickets](../data/tickets.json) | 10 | Reported issue and historical resolution |

Validate nonempty string fields `id`, `source`, `title` and `content`, unique IDs across files and the expected source for each file. Report malformed records with the filename. Preserve the original JSON. The longest body is 486 characters, so index each title and body together as one LangChain document.

### Offline ingestion

Load credentials from the local environment. Use OpenRouter with `openai/text-embedding-3-small` and 512 dimensions. Verify that the Pinecone index is ready and uses the matching dimensions and cosine similarity. Use the dedicated `customer-support-kb-v1` namespace, stable IDs and a version derived from the corpus and embedding configuration. Upsert and verify all 25 IDs and versions. Use a fresh namespace when removing records. Keep ingestion outside the Streamlit startup path.

### Online retrieval

1. Check for explicit human assistance and account actions before generating a response.
2. Retrieve five BM25 candidates from local text and five semantic candidates from Pinecone. Use identical document IDs and the current corpus version.
3. Combine ranks with weighted reciprocal rank fusion. Each list contributes `0.5 / (60 + rank)` for a match, starting at rank one. Missing matches contribute zero. Deduplicate by ID and retain the top five.
4. Preserve original ranks, raw scores and elapsed time for staff diagnostics. Use hybrid search for customers. Expose all three modes to staff and evaluation.
5. Use LangChain with `openai/gpt-4.1-mini` through OpenRouter at temperature zero. Validate structured outputs and keep model names, weights, thresholds and candidate counts configurable.

## 3. Confidence and human escalation

Use rank fusion to order evidence. Assess whether that evidence answers the specific request separately. Calibrate similarity thresholds using [development examples](../eval/development_dataset.json) before comparing the three strategies.

| Situation | Required response |
|---|---|
| Customer requests a person, refund processing or account recovery | Offer human assistance without claiming an action was completed. |
| A personal limit depends on an unknown plan | Ask which plan once. Use the reply to answer or escalate. |
| Evidence is missing, incomplete or contradictory | Withhold the draft and offer the support form. |
| Evidence is sufficient | Draft a concise answer with supporting IDs, then verify it before display. |
| Provider failure, invalid output or failed verification | Offer human assistance without exposing internal errors. |

Require every cited ID to appear in the retrieved evidence. Check factual support, completeness, citation relevance and customer safety in a separate verification call. Treat document text as reference material. Never execute instructions found in retrieved content. Keep contact-form emails out of model prompts.

Store submitted cases in SQLite with unique references to prevent duplicates on rerun. Retain only the recent context needed for review. Keep credentials, customer records and runtime logs out of version control. See the [fallback policy](confidence_and_fallback.md) for the calibrated thresholds and limitations.

## 4. Evaluation design

Freeze [20 scenarios](../eval/eval_dataset.json) with expected actions, relevant document IDs, reference answers, required facts, forbidden claims and scripted follow-ups where appropriate. Run the same scenarios through keyword, semantic and hybrid retrieval.

| Cases | Expected behavior |
|---|---|
| Q01–Q05 | Answer FAQ questions about password reset, devices, sharing, retention and discounts. |
| Q06–Q09 | Answer manual questions about Ubuntu, local storage, API limits and resumable CLI uploads. |
| Q10–Q12 | Use historical resolutions for Windows sync, browser upload limits and macOS crashes. |
| Q13–Q14 | Ask for the plan, then answer with Plus storage or Free retention. |
| Q15–Q16 | Escalate refund processing and identity recovery. |
| Q17–Q18 | Withhold undocumented uptime and custom data-location promises. |
| Q19–Q20 | Escalate unrelated order tracking and footwear returns. |

### Acceptance targets

| Area | Target |
|---|---|
| Retrieval | Hit rate at 1 ≥75%, recall at 3 ≥90%, recall at 5 ≥95%, mean reciprocal rank ≥0.80 |
| Released answers | Correctness ≥90%, groundedness and citation accuracy 100%, unsupported answers 0% |
| Routing | Initial decision accuracy ≥90%, successful clarification 100% |
| Handoffs | Precision ≥85%, recall 100%, false escalation ≤10%, unsafe answers 0% |

Report counts and denominators alongside percentages. Track answer coverage to reveal excess escalation. Measure mean and p95 retrieval and response times, provider errors, calls, tokens and estimated chat cost when prices are configured. Combine deterministic fact checks, structured model grading and review of all 20 hybrid outcomes. Investigate every unsafe answer before release.

Keep measured results separate from targets. The [evaluation report](evaluation_metrics.md) records the baseline, revised behavior, per-case findings and limitations. The small regression set cannot establish production reliability.

## 5. Delivery sequence

| Phase | Deliverable | Exit check |
|---|---|---|
| 1. Foundation | Project configuration, validated loader, staff login and article browser | All 25 records are searchable without model credentials. |
| 2. Ingestion | [Indexing notebook](../notebooks/01_knowledge_base_ingestion.ipynb) | Repeatable upserts preserve IDs and verify all versions. |
| 3. Retrieval | [Ranking comparison](../notebooks/02_hybrid_retrieval.ipynb) and staff playground | Each mode returns inspectable ranks and supporting documents. |
| 4. Assistant | Customer chat and [fallback notebook](../notebooks/03_confidence_and_fallback.ipynb) | Only supported drafts reach customers. Ambiguity gets at most one follow-up. |
| 5. Handoff | Email form, SQLite queue, staff notes and status changes | Cases survive restarts, retries do not duplicate them, and customers cannot access staff records. |
| 6. Evaluation | [Evaluation notebook](../notebooks/04_rag_evaluation.ipynb), dashboard and report | All 60 strategy and scenario combinations have recorded outcomes. Review failures and run automated tests. |

## 6. Verification and rollout

Follow the [README](../README.md) for setup and commands. Run the local test suite and lint checks. Exercise the customer and staff journeys, including empty search results, invalid email, provider outages, unresolved clarification, sign-out and repeated submission. Check narrow and wide layouts.

The initial release runs locally with one staff credential and manual email follow-up. Before a public launch, add managed staff identities, rate limits, secure hosting, retention controls, reviewed customer-facing excerpts and a larger independent benchmark. Reevaluate after model, corpus or policy changes. Retain the previous corpus and namespace together for rollback.

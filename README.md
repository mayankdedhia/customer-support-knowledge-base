# Customer Support Knowledge Base

A local Streamlit application for CloudSync Pro. Customers get answers grounded in
25 support documents, a clarifying question when needed, or an email handoff.
Staff can search source records, compare retrieval strategies, work the queue
and inspect evaluation results.

See the [implementation plan](docs/implementation_plan.md) for the release scope, workflows and acceptance targets.

## Run locally

From the week2 directory, use Python 3.12 and uv.

```sh
uv sync --locked
uv run python -m src.setup_staff
uv run streamlit run app.py --server.address 127.0.0.1 --server.port 8502
```

For this local proof of concept, staff passwords must be at least 6 characters.
The setup command prompts privately for a staff password, saves its Argon2 hash
in the local .env and leaves other entries intact. Run it once or to rotate
the password. Refresh Staff login after setup. Restart Streamlit after changing provider configuration. Staff access is
disabled without a hash. Customer chat can run without setting a password.

This workspace already has a populated cloudsync-pro index. For another
installation, copy .env.example to .env only if no .env exists, supply the
OpenRouter and Pinecone keys and the name of a ready 512-dimensional cosine
index. Choose a dedicated namespace starting with customer-support-kb-.
Then run the ingestion command.

```sh
uv run python -m src.vector_store
```

Reindex after changing documents, embedding model or dimension. Use a fresh
namespace if removing IDs. Ingestion checks dimensions and verifies all records.
The app never performs ingestion itself. Without provider access, the local
browser, saved reports and manual support queue remain available.

## Try the workflow

- Enter `ticket-1230` alone for shared-link troubleshooting, `faq-001` for
  password help, or `manual-cli` for a guide summary. Enter the same ID in
  the staff playground to read the full source locally.
- Ask about uploading a 7 GB file through the browser. Check the cited source.
- Ask how much storage your plan includes, then reply Plus.
- Ask for a refund. Enter an email only if you intend to create a local case.
- Sign in through Staff login. Open Escalations, contact the customer manually,
  move the case to In progress and then Resolved, and save notes.
- Compare the same question across modes in RAG Playground. Evaluation shows
  the last saved benchmark, with targets expressed as fractions.

## Reproduce the experiments

Open notebooks 01–04 in sequence with the .venv Python kernel in your IDE.
Writing vectors and refreshing evaluation results require changing the
respective RUN_INGESTION and REFRESH switches. Other live notebook cells also
consume API credits. The CLI equivalent for the full benchmark is below.

```sh
uv run python -m eval.run_evaluation
uv run pytest -q
uv run ruff check
```

The benchmark replaces eval/results/latest.json after all strategies finish.
Keep the baseline for comparison. Tests use local fixtures and saved results.
See [architecture](docs/architecture.md), [fallback policy](docs/confidence_and_fallback.md)
and [measured results](docs/evaluation_metrics.md).

## Deployment boundary

Use this demo on localhost. There is one shared staff credential, no individual
audit trail and no automatic outbound mail. The SQLite file in storage contains
email addresses, submitted questions, recent chat and staff notes in plaintext.
Restrict file access and manage retention before collecting real customer data.
The feedback table stores a random message key, rating and cited IDs.

Queries and source excerpts go to external model providers. Do not enter secrets
or use unreviewed customer records. Before a public rollout, add managed staff
identity, rate limiting, retention and access policies, secure hosting, reviewed
public excerpts and a larger independent evaluation. Review any unsupported
answer or missed mandatory escalation before release.

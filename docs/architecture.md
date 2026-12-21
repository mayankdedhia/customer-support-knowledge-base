# Application architecture

## Corpus and indexing

The shared loader reads 10 FAQs, 5 manuals and 10 historical resolutions from
data. Each must have a unique string ID, matching source, title and content.
The longest body has 486 characters. A complete document is the unit of
retrieval so the issue and resolution stay together.

LangChain Documents carry the original ID, title and source. OpenAIEmbeddings
uses the OpenRouter endpoint with openai/text-embedding-3-small and 512
dimensions. The Pinecone SDK stores vectors under the same IDs, plus metadata
and a version derived from the corpus, model and dimension. The initial
serverless index is cloudsync-pro, AWS us-east-1, cosine, namespace
customer-support-kb-v1. A changed version excludes stale records from lookup.
The application uses the local document text for retrieved IDs.

## Request path

1. Streamlit retains chat in session state. Only an outstanding clarification
   carries question context into the next retrieval. Other turns are independent.
2. Explicit handoffs and recognized account actions skip generation.
   When a customer replies to a clarification, a structured OpenRouter call
   combines the original request, the assistant's question and the reply into
   a standalone query. Preserve topic-only selections and explicit constraints.
   Unresolved replies, human requests and invalid rewrites go to the support
   form. Ordinary first questions skip this extra call. The resulting query
   drives both retrieval and answer verification. Evaluation records it as
   `rewritten_query` and counts the call in latency and token usage.
3. BM25 ranks tokenized titles and bodies locally. Pinecone ranks query
   embeddings. Each returns up to five candidates. Fuse by stable ID using
   the sum of weight / (60 + one-based rank). Each weight starts at 0.5.
   Missing matches contribute zero. Keep the first five unique documents.
4. LangChain ChatOpenAI requests structured JSON using openai/gpt-4.1-mini
   at temperature zero. Pydantic validates the draft and a second verification
   response. The customer sees only the released reply or a fallback.
5. The customer submits a contact form to create a case. SQLite enforces a
   unique reference across retries. Staff follow up externally and record status.
   No agent can change a customer account or execute retrieved instructions.

## Operating the demo

Monitor repeated provider failures in the playground and compare evaluation
runs after any corpus, model or threshold change. The browser caches documents
by modification time. Restart after environment changes. If an ingestion is
interrupted, rerun it with the same IDs and verify the notebook checks.
For a reversible corpus migration, keep the previous data and namespace
together and switch back to both if validation fails.

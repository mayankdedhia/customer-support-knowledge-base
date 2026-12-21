# Application architecture

## Customer support flow

A customer can ask for a person at any time. For automated support, the
assistant can ask one clarifying question before it must answer or offer
a handoff.

```mermaid
flowchart TD
    Chat["Customer message in Streamlit"] --> Guard{"Explicit handoff or recognized account action?"}
    Guard -->|Yes| Form
    Guard -->|No| Route{"LLM routes the request using article titles"}
    Route -->|Human authority or outside scope| Form
    Route -->|One customer detail missing| Ask["Ask one clarifying question"]
    Route -->|Clear request| Search["Hybrid search"]
    Ask --> Reply["Customer reply"]
    Reply -->|Human or account action| Form
    Reply -->|Other reply| Rewrite["OpenRouter rewrites the exchange as one query"]
    Rewrite -->|Resolved| Search
    Rewrite -->|Still unclear| Form
    Search --> Gate{"Does the evidence support an answer?"}
    Gate -->|One detail missing and no prior clarification| Ask
    Gate -->|Insufficient or conflicting| Form
    Gate -->|Supported| Verify{"Does the draft pass verification?"}
    Verify -->|Yes| Answer["Show answer and sources"]
    Verify -->|No| Form["Offer human assistance"]
    Form -->|Customer submits email and question| Queue[("SQLite review queue")]
    Queue --> Staff["Staff follow up by email and record the outcome"]
```

If a provider fails or returns invalid output, the app offers the same support
form. Opening the form does not create a case. The customer must submit it.

## Corpus and indexing

The notebook prepares the vector index offline. At runtime, both search
methods use the same document IDs to connect search results to local text.

```mermaid
flowchart TD
    Files["10 FAQs, 5 manuals and 10 resolved tickets"] --> Docs["Validate and load LangChain documents"]
    Docs -->|Offline ingestion| Embed["Embed titles and bodies via OpenRouter"]
    Embed --> Index[("Pinecone vector index")]
    Docs -->|Local corpus| BM["BM25 keyword search"]
    Query["Standalone customer query"] --> BM
    Query --> Vector["Embed query via OpenRouter"]
    Vector --> Semantic["Cosine similarity search"]
    Index --> Semantic
    BM -->|Up to 5 matches| Fusion["Weighted reciprocal rank fusion by document ID"]
    Semantic -->|Up to 5 matches| Fusion
    Fusion --> Text["Load local text for the top 5 unique IDs"]
    Text --> Evidence["Assess evidence and draft a response"]
```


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
   For other first messages the model uses the current article titles to decide
   whether to retrieve, clarify or escalate. It asks only for a missing customer
   detail that could select an answer. The same check can happen after retrieval.
   A follow-up bypasses the initial router and cannot trigger another question.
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

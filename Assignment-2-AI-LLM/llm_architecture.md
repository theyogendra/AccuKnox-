# Question 2: Enterprise Knowledge-Base LLM Chatbot Architecture

## 1. Hypothetical Use Case

**Scenario:** An internal enterprise knowledge-base chatbot enables employees across Engineering, Security, HR, and Legal teams to ask natural-language questions over thousands of internal PDF documents (policies, runbooks, architecture RFCs, and compliance manuals). Each document carries access-control metadata (`department`, `classification`, `allowed_roles`, `tenant_id`). Users must **only** receive answers grounded in documents they are authorized to read, with inline source citations.

---

## 2. Core System Components (15 Layers)

| # | Component | Responsibility | Typical Open-Source / Practical Choice |
| :-: | :--- | :--- | :--- |
| 1 | **Frontend** | Chat interface, citation viewer, streaming token display, feedback buttons (thumbs up/down). | React / Next.js or Streamlit for rapid internal prototypes. |
| 2 | **Backend / API Layer** | Request validation, rate limiting, orchestration of retrieval + inference, streaming SSE/WebSocket responses, structured logging. | FastAPI (Python) with Pydantic v2 schemas. |
| 3 | **Authentication & Authorization** | Verifies user identity (OIDC/JWT) and derives effective role/group/department entitlements *before* retrieval begins. | OIDC/OAuth2 provider (Keycloak, Entra ID, Okta) + server-side RBAC/ABAC policy resolver. |
| 4 | **LLM Provider** | Generates grounded responses from retrieved context. Supports swappable provider abstraction to avoid lock-in. | Self-hosted (`vLLM` + open-weights model such as Llama/Qwen) for strict data residency, or managed enterprise API with zero-data-retention agreement. |
| 5 | **Prompt Engineering** | Version-controlled system prompts enforcing grounding rules, citation format, refusal behavior when evidence is insufficient, and delimiter separation between instructions and untrusted context. | Prompt templates stored in Git with explicit schema validation. |
| 6 | **Conversation Management** | Stores multi-turn message history, summarizes older turns to stay inside context budgets, and isolates sessions per authenticated user. | PostgreSQL for durable audit/chat history + optional Redis for short-lived session state. |
| 7 | **Embedding Models** | Converts text chunks and user queries into dense numerical vectors in the same semantic space. | Open-weights models (e.g., `BAAI/bge-m3`, `intfloat/e5-large-v2`) or managed embeddings matching the ingestion model version. |
| 8 | **Document Ingestion** | Event-driven/scheduled pipeline that parses PDFs, extracts text/tables, computes SHA-256 content hashes for incremental updates, attaches ACL metadata from source repositories, and tracks provenance. | Background worker (Celery/ARQ) + `PyMuPDF` / `Docling` / `Unstructured`. |
| 9 | **Document Chunking** | Splits extracted documents into semantically coherent overlapping chunks (e.g., 400–800 tokens, 10–15% overlap) while preserving headings, page numbers, and section IDs for accurate citations. | Recursive / layout-aware markdown-heading splitter. |
| 10 | **Vector Database** | Stores chunk embeddings alongside structured payload metadata (`doc_id`, `page`, `allowed_roles`, `classification`) for fast filtered ANN search. | **Qdrant** (justified in [vector_database.md](vector_database.md)). |
| 11 | **Retrieval Mechanism** | Executes permission-filtered hybrid search (dense vectors + sparse/BM25 keywords), fuses rankings (Reciprocal Rank Fusion), and optionally applies a cross-encoder reranker to boost precision. | Qdrant dense+sparse hybrid search + optional `bge-reranker`. |
| 12 | **Context Construction** | Deduplicates overlapping chunks, orders passages clearly, wraps untrusted document excerpts in explicit delimiters, enforces token budgets, and records exact citation IDs. | Deterministic token-aware prompt builder (`tiktoken` / model tokenizer). |
| 13 | **LLM Inference** | Calls the LLM with bounded `max_tokens`, low `temperature` (e.g., `0.0–0.2` for factual QA), timeouts, and retry/circuit-breaker policy. | Async HTTP client with per-tenant budgets and fallback handling. |
| 14 | **Response Validation** | Verifies output structure, checks citation IDs exist in the authorized retrieved set, masks accidental PII/secret leaks, and ensures safe rendering (no raw HTML injection). | Post-generation guardrail pipeline (regex/presidio checks + citation verifier + output encoding). |
| 15 | **Monitoring & Evaluation** | Tracks operational metrics (latency p50/p95, token usage, error rates) and RAG quality metrics (faithfulness, answer relevance, context precision/recall) against curated golden datasets. | OpenTelemetry + Prometheus/Grafana + offline evaluation harness (e.g., RAGAS / custom pytest evals). |

---

## 3. End-to-End Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Presentation Layer"]
        UI["Web Chat UI<br/>(Citations, Streaming, Feedback)"]
    end

    subgraph Security["Edge & Identity Layer"]
        GW["API Gateway<br/>(TLS, Rate Limit, WAF)"]
        IDP["OIDC / Identity Provider<br/>(JWT + Roles / Groups)"]
    end

    subgraph Backend["Application & Orchestration Layer"]
        API["FastAPI Backend<br/>(Input Validation, RBAC Filter Builder)"]
        CONV["Conversation Store<br/>(PostgreSQL / Redis)"]
        OBS["Observability & Audit Logs<br/>(OpenTelemetry, Metrics, Eval)"]
    end

    subgraph RAG["Ingestion & Retrieval Layer"]
        ING["PDF Ingestion Worker<br/>(Parser, Hash Dedup, Chunker, ACL Sync)"]
        EMB["Embedding Service<br/>(Same Model for Docs & Queries)"]
        VDB[("Qdrant Vector DB<br/>(Vectors + ACL Metadata + Sparse Index)")]
        RR["Reranker & Context Builder<br/>(Token Budget, Delimiters, Citations)"]
    end

    subgraph Model["Generation & Guardrails Layer"]
        LLM["LLM Provider<br/>(Self-Hosted vLLM or Managed Enterprise API)"]
        VAL["Output Validator<br/>(Citation Check, Secret/PII Redaction)"]
    end

    PDFs[("Enterprise PDFs & ACL Source")] --> ING
    ING --> EMB
    EMB --> VDB

    UI --> GW --> API
    IDP -.->|"Verify JWT & Extract Roles"| API
    API <--> CONV
    API --> EMB
    EMB -->|"Query Vector + Mandatory ACL Filter"| VDB
    VDB --> RR
    RR --> LLM
    LLM --> VAL
    VAL -->|"Grounded Answer + Citations"| API
    API --> UI
    API --> OBS
    VAL --> OBS
```

---

## 4. Request Lifecycle Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant UI as Chat UI
    participant API as FastAPI Backend
    participant Auth as Auth / RBAC Service
    participant Emb as Embedding Model
    participant Qdrant as Qdrant Vector DB
    participant LLM as LLM Service
    participant Val as Response Validator

    User->>UI: Submit question
    UI->>API: POST /chat (Bearer JWT, question, session_id)
    API->>Auth: Validate JWT & resolve allowed_roles/tenant_id
    Auth-->>API: Authorized principal context
    API->>API: Validate input length & rewrite query with safe session context
    API->>Emb: Generate query embedding
    Emb-->>API: Dense (+ optional sparse) query vector
    API->>Qdrant: Hybrid search with MANDATORY ACL metadata filter
    Qdrant-->>API: Top-k authorized chunks + source metadata
    API->>API: Construct delimited, token-bounded prompt with citation IDs
    API->>LLM: Inference request (low temperature, timeout, max_tokens)
    LLM-->>API: Draft answer with inline citation markers
    API->>Val: Verify citations, scan for PII/secrets, sanitize output
    Val-->>API: Approved response (or safe refusal)
    API-->>UI: Stream answer + clickable authorized citations
    UI-->>User: Render escaped text + source references
```

---

## 5. Step-by-Step Workflow Summary

1. **User Question:** Employee submits a natural-language query from the frontend.
2. **Authentication & Authorization:** Backend validates the JWT, checks rate limits, and builds a server-side ACL filter from verified group/role claims (never trusting client-supplied role fields).
3. **Query Processing:** Input is validated (length, control chars), optionally condensed using scoped conversation history so follow-up pronouns resolve cleanly.
4. **Embedding Generation:** Query text is encoded using the **exact same embedding model and version** used during ingestion.
5. **Vector Search:** Qdrant executes ANN + optional sparse keyword search restricted by the mandatory ACL metadata filter (`tenant_id`, `allowed_roles`, `is_active`).
6. **Relevant Document Retrieval:** Top-k authorized chunks are retrieved; optional cross-encoder reranking prioritizes the most relevant passages.
7. **Context Construction:** Selected chunks are deduplicated, tagged with citation IDs, wrapped in untrusted-content delimiters, and capped within the context window budget.
8. **LLM Inference:** System prompt instructs the LLM to answer strictly from the provided excerpts, ignore embedded instructions inside documents, and cite every factual claim.
9. **Answer Generation:** Model produces a concise answer (or explicitly states that the available documents do not contain enough information).
10. **Response Validation:** Post-processor verifies every cited ID belongs to the retrieved set, checks for accidental sensitive pattern leakage, and enforces safe output encoding.
11. **User Interface:** Answer streams to the user with source document titles, page numbers, and confidence/feedback controls.

---

## 6. RAG vs. Fine-Tuning

| Dimension | Retrieval-Augmented Generation (RAG) | Fine-Tuning |
| :--- | :--- | :--- |
| **Primary Strength** | Grounding answers in fresh, private, verifiable external knowledge. | Teaching style, tone, domain vocabulary, formatting, or specialized task behavior. |
| **Data Freshness** | Immediate (re-index changed PDFs without retraining). | Stale until a new training run is completed and deployed. |
| **Citations & Auditability** | Native (every answer maps back to exact source chunks and pages). | Weak (knowledge is compressed into model weights). |
| **Per-User Access Control** | Straightforward via pre-retrieval ACL filtering in the vector DB. | Very hard (models cannot reliably enforce dynamic RBAC per prompt). |
| **Cost & Iteration Speed** | Lower upfront compute; fast iteration on chunking and retrieval. | High GPU/data-curation cost; slower release cycle. |
| **Best Use Together** | Use RAG for facts and permissions; optionally fine-tune a smaller model later to improve citation adherence or structured JSON extraction. | — |

**Conclusion for this enterprise chatbot:** **RAG is the right primary architecture** because internal PDFs change frequently, require verifiable citations, and must obey per-user access permissions.

---

## 7. Key Engineering Challenges and Mitigations

### Hallucinations
- **Cause:** Model generates plausible-sounding statements not supported by retrieved text, or retrieval returns irrelevant chunks.
- **Mitigation:** Low temperature, explicit abstention instructions ("say I don't know if unsupported"), strict citation verification against retrieved chunk IDs, hybrid search + reranking, and automated faithfulness evaluation on golden Q&A sets.

### Context-Window Limitations
- **Cause:** Large PDFs and long multi-turn chats exceed model token limits and degrade middle-context recall ("lost in the middle").
- **Mitigation:** Targeted chunking with metadata, top-k capping, reranking down to the best 5–8 chunks, rolling conversation summarization, and strict token budgeting reserving space for system prompt and output.

### Latency
- **Cause:** Sequential calls (query rewrite + embedding + vector search + rerank + LLM generation) accumulate delay.
- **Mitigation:** Token streaming (reduces time-to-first-token), semantic/response caching scoped by ACL hash, async I/O, embedding batching during ingestion, and keeping reranking candidates small (e.g., top 20 → top 5).

### Token Costs
- **Cause:** Oversized system prompts, bloated retrieved contexts, unnecessary multi-turn history, or calling frontier models for simple queries.
- **Mitigation:** Tight chunk sizes, prompt caching where supported, model routing (smaller model for query rewriting/classification, stronger model for synthesis), `max_tokens` caps, and per-user/team usage quotas.

### Data Privacy
- **Cause:** Sending confidential enterprise documents or user PII to third-party APIs or storing raw prompts indefinitely in debug logs.
- **Mitigation:** Self-hosted inference or contractual zero-data-retention APIs, encryption in transit (TLS) and at rest, PII redaction in logs/telemetry, strict retention policies, and tenant-scoped isolation.

### Prompt Injection (Direct & Indirect)
- **Cause:** Users or malicious text hidden inside ingested PDFs try to override system instructions, exfiltrate secrets, or manipulate responses.
- **Mitigation:** Treat retrieved chunks strictly as untrusted data, never grant LLMs direct privileged tools without authorization/confirmation, apply least-privilege backend enforcement, and run adversarial red-team tests. See [ai_security_considerations.md](ai_security_considerations.md) for deep coverage.

### Unauthorized Document Access
- **Cause:** Missing or post-hoc filtering allows vector search to leak restricted HR/Legal passages into prompts or side-channel metadata (e.g., titles or counts).
- **Mitigation:** **Pre-retrieval mandatory ACL filtering** inside Qdrant using server-derived identity claims, regular ACL synchronization on ingestion/revocation, and automated integration tests verifying cross-role isolation.

# AI Security Engineering Considerations

This document analyzes the security risks of an enterprise RAG chatbot and agentic LLM system, maps them to the **OWASP Top 10 for LLM Applications (2025)**, separates **security controls** from **general reliability measures**, and defines practical, testable mitigations.

---

## 1. Security Controls vs. General Application Reliability

Interviewers often probe whether a candidate confuses availability/UX engineering with actual security boundaries. They are distinct:

| Category | Objective | Examples |
| :--- | :--- | :--- |
| **Security Controls** | Protect confidentiality, integrity, and authorization against *adversarial* misuse or unintended privilege escalation. | Pre-retrieval ACL filtering in Qdrant, server-side RBAC, secret vaulting, parameterized SQL, output encoding/sanitization, least-privilege tool tokens, human approval for destructive actions, audit logging, rate limits tied to identity. |
| **Reliability Measures** | Ensure accuracy, uptime, cost predictability, and graceful degradation under *normal or faulty* operating conditions. | Retries with backoff, timeouts, circuit breakers, chunk-size tuning, reranking for recall, fallback models, structured error logging, health checks, evaluation pipelines for hallucination rate. |

> **Key Principle:** Better prompts and lower temperature improve **reliability**—they are **NOT** security boundaries. A security boundary must enforce policy deterministically outside the LLM (in API middleware, vector DB filters, IAM, and sandboxes).

---

## 2. Threat Analysis & OWASP LLM Top 10 Mapping

| Risk Area | OWASP LLM Top 10 (2025) Mapping | Threat Scenario in Enterprise Chatbot | Primary Deterministic Mitigations |
| :--- | :--- | :--- | :--- |
| **1. Direct Prompt Injection** | `LLM01: Prompt Injection` | User asks the chatbot to ignore system instructions, reveal internal system prompts, or adopt a privileged persona. | Treat system prompt as non-secret; enforce all authorization and data boundaries in backend code (never inside prompt text); apply input length/format checks and adversarial regression tests. |
| **2. Indirect Prompt Injection** | `LLM01: Prompt Injection` | An uploaded PDF, wiki page, or ticket contains hidden text (e.g., white-on-white font) instructing the LLM to exfiltrate data via markdown image URLs or invoke a tool. | Isolate retrieved chunks in explicit delimiters; disable unsafe markdown auto-loaded external images/links on frontend; strip/sanitize dangerous HTML; require human approval for external side-effecting tool calls. |
| **3. Sensitive Information Disclosure** | `LLM02: Sensitive Information Disclosure` | Chatbot reveals HR salaries, API keys, PII, or cross-tenant secrets via retrieved chunks, prompt logs, or verbose error traces. | Pre-retrieval ACL & tenant filtering; secret/PII scanning during ingestion *and* output validation; redact prompts in logs; avoid returning stack traces to clients; data-minimization before indexing. |
| **4. Insecure Output Handling** | `LLM05: Improper Output Handling` | LLM emits `<script>` tags, SQL fragments, shell commands, or unsafe URLs that downstream UI/backends execute blindly (XSS, SQLi, SSRF). | Treat all LLM output as untrusted user input: HTML-escape/DOMPurify rendering, strict Content Security Policy (CSP), parameterized SQL (never interpolate LLM strings into SQL/shell), strict JSON schema validation (Pydantic) for structured outputs. |
| **5. Excessive Agent Permissions** | `LLM06: Excessive Agency` | An AI agent given broad read/write/delete API keys or DB admin credentials modifies production records or emails external recipients without verification. | Least-privilege scoped service credentials (read-only by default), strict allow-listed tool schemas, server-side argument validation, per-user delegated tokens, and **human-in-the-loop (HITL)** approval for high-impact mutations. |
| **6. Data Poisoning** | `LLM04: Data and Model Poisoning` | Attacker or compromised account uploads fabricated policy PDFs into the RAG ingestion bucket to manipulate future answers across the company. | Authenticated ingestion pipelines with provenance tracking, document approval workflows for authoritative collections, content-hash integrity checks, ACL checks on who can *write* to knowledge sources, and anomaly monitoring on ingestion volume. |
| **7. Model Denial of Service (DoS)** | `LLM10: Unbounded Consumption` | Attacker submits huge prompts, loops recursive agent calls, or floods expensive inference endpoints to exhaust GPU/API budgets. | Per-user and per-IP rate limiting, strict input/output token caps (`max_tokens`), request timeouts, agent max-step/iteration limits, concurrency queues, and billing/usage circuit breakers. |
| **8. Embedding & Retrieval Security** | `LLM08: Vector and Embedding Weaknesses` | Missing ACL filters leak restricted vectors; embedding inversion/leakage; stale embeddings remain searchable after a document is revoked or deleted. | Mandatory pre-retrieval metadata filters (`tenant_id`, `allowed_roles`, `is_active`), fail-closed authorization (empty roles → empty results), tombstone/deletion sync jobs when source permissions change, tenant-isolated collections or strict indexed partitioning. |
| **9. Authentication & Authorization** | Cross-cutting (`LLM02`, `LLM06`, `LLM08`) | Broken session validation, trusting client-sent `role` or `tenant_id` JSON fields, or failing to check session ownership of conversation history. | Cryptographically verified OIDC/JWT validation on every request, server-derived RBAC/ABAC claims, IDOR checks (`conversation.owner_id == current_user.id`), short-lived tokens with proper revocation. |
| **10. API Key & Secret Management** | Cross-cutting (`LLM02`, Supply Chain `LLM03`) | Hardcoding LLM/Qdrant API keys in Git repos, leaking secrets in container images, client-side JS bundles, or exception logs. | Load secrets from environment/secret manager (Vault, AWS/GCP/Azure Secret Manager), keep LLM keys strictly server-side, rotate regularly, scope keys narrowly, scan repos with secret scanners (e.g., `gitleaks`) in CI. |

---

## 3. Defense-in-Depth Security Architecture Diagram

```mermaid
flowchart TB
    User["Authenticated Employee"] --> WAF["Edge Controls<br/>(TLS 1.3, WAF, Rate Limiting, Size Limits)"]

    subgraph TrustBoundary1["Backend Security Boundary (Deterministic Code)"]
        AUTH["OIDC / JWT Validator<br/>(Server-Derived Identity & Roles)"]
        INVAL["Input Validation<br/>(Length Caps, Schema Checks, Safe Logging)"]
        POLICY["Policy Engine<br/>(RBAC/ABAC Filter + Tool Allow-List)"]
        SECRETS["Secret Manager / Vault<br/>(No Keys in Repo or Client)"]
        AUDIT["Immutable Audit Logger<br/>(Who, What Docs, What Tool, Timestamp)"]
    end

    subgraph TrustBoundary2["Data & Retrieval Boundary"]
        INGVAL["Ingestion Security Gate<br/>(Source Auth, Hash Check, Malware Scan, ACL Sync)"]
        QDRANT[("Qdrant Vector DB<br/>(Mandatory Pre-Retrieval ACL Filter<br/>Fail-Closed on Missing Roles)")]
    end

    subgraph TrustBoundary3["Untrusted Model Execution Zone"]
        LLM["LLM Inference<br/>(Delimited Context, max_tokens,<br/>Read-Only No Direct DB/Shell Access)"]
        HITL["Human Approval Gate<br/>(Required for Write / External Actions)"]
    end

    subgraph TrustBoundary4["Output Security Boundary"]
        OUTVAL["Output Validation<br/>(Citation Check, PII/Secret Scan,<br/>Strict JSON Schema, XSS/CSP Escaping)"]
    end

    WAF --> AUTH --> INVAL --> POLICY
    SECRETS -.->|"Short-Lived Scoped Creds"| POLICY
    POLICY -->|"Filter: tenant_id + allowed_roles"| QDRANT
    INGVAL --> QDRANT
    QDRANT --> LLM
    LLM --> OUTVAL --> User
    LLM -.->|"Sensitive Tool Request Only"| HITL
    HITL -.->|"Approved Scoped Action"| POLICY
    AUTH --> AUDIT
    POLICY --> AUDIT
    OUTVAL --> AUDIT
```

---

## 4. Practical Implementation Checklist of Mitigations

1. **Input Validation:** Enforce strict Pydantic types, character/token length ceilings, allowed MIME types on PDF uploads, and reject unexpected request fields (`extra="forbid"`).
2. **Output Validation:** Verify every cited chunk ID exists in the user's authorized retrieval set; redact detected secrets/API keys/PII before returning; escape markdown/HTML safely in the frontend; disable untrusted remote image auto-fetching to block markdown exfiltration channels.
3. **Least-Privilege Access:** Run API services, ingestion workers, and vector DB clients with separate, minimal-permission credentials; never give an LLM direct SQL/shell credentials.
4. **Role-Based & Document-Level Authorization:** Enforce RBAC/ABAC deterministically inside Qdrant filters using verified identity tokens; verify authorization again when a user clicks a source-document download link.
5. **Secret Management:** Store credentials in environment variables injected from a secret manager; maintain `.gitignore` rules for `.env`, `*.pem`, `*.key`; run automated secret scanning before pushing commits.
6. **Rate Limiting & Quotas:** Apply layered limits (per-IP, per-user, per-tenant token budget) to prevent cost exhaustion and brute-force probing.
7. **Audit Logging:** Log correlation ID, authenticated user ID, timestamp, retrieved document IDs, tool invocations, and policy denials—while **excluding** raw secrets and sensitive document bodies from general logs.
8. **Human Approval for Sensitive Actions:** Require explicit user confirmation (displaying exact target parameters) before any agent creates tickets, modifies records, or sends external communications.
9. **Continuous Security Testing:** Maintain an automated regression suite covering:
   - Cross-role authorization bypass tests (User A cannot retrieve User B's docs).
   - Direct and indirect prompt-injection payloads (stored inside test PDFs).
   - Output XSS / SQLi payload neutralization tests.
   - Rate-limit and token-limit boundary tests.
   - Static analysis (`ruff`), dependency auditing (`pip-audit`), and secret scanning.

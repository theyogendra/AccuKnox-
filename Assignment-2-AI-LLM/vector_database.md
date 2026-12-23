# Question 3: Vector Databases for Enterprise RAG

## 1. Core Concepts

### What Are Embeddings?
Embeddings are fixed-length dense numerical arrays (vectors, e.g., 384, 768, 1024, or 1536 floating-point numbers) that encode the **semantic meaning** of text. Sentences with similar intent—even using different wording (e.g., *"reset my MFA token"* vs. *"rotate two-factor authenticator"*)—map close together in vector space.

### How Text Becomes Numerical Vectors
1. **Tokenization:** Input text is split into subword tokens and mapped to integer token IDs.
2. **Transformer Encoder Forward Pass:** A pretrained embedding model processes the token sequence using self-attention to capture context-dependent representations.
3. **Pooling:** Token hidden states are aggregated (typically mean pooling or `[CLS]` pooling) into a single vector.
4. **Normalization:** Vectors are commonly L2-normalized (`||v|| = 1`) so cosine similarity simplifies to a fast dot product.

### Cosine Similarity
Measures the cosine of the angle between two vectors **A** and **B**, focusing on direction (semantic alignment) rather than magnitude:

$$\text{cosine\_similarity}(A, B) = \frac{A \cdot B}{\|A\| \cdot \|B\|}$$

- Range: `[-1, 1]` (`1` = identical direction, `0` = orthogonal/unrelated, `-1` = opposite).
- Cosine distance is typically `1 - cosine_similarity`.
- Preferred for most text embedding workloads because it is invariant to vector length scaling.

### Euclidean Distance (L2)
Measures the straight-line geometric distance between two vector endpoints:

$$d_{\text{L2}}(A, B) = \sqrt{\sum_{i=1}^{n}(A_i - B_i)^2}$$

- Smaller values indicate closer similarity (`0` = identical vectors).
- For **unit-normalized vectors**, L2 ranking and cosine ranking are mathematically equivalent because $\|A - B\|^2 = 2(1 - A \cdot B)$.

### Approximate Nearest-Neighbor (ANN) Search
Exact k-nearest-neighbor (kNN) scan compares a query against every stored vector ($O(N \cdot d)$), which becomes too slow as corpora grow to millions of chunks. ANN algorithms build specialized index structures to return *very likely* true nearest neighbors in milliseconds with configurable recall-vs-latency trade-offs.

### HNSW Indexing (Hierarchical Navigable Small World)
HNSW organizes vectors into a multi-layered proximity graph:
- **Upper layers:** Sparse long-range links allow fast coarse jumps across vector space.
- **Lower layers:** Dense short-range links refine the search around candidate neighbors.
- Key tuning parameters:
  - `M`: Max bi-directional edges per node (higher → better recall, more RAM).
  - `ef_construct`: Search beam width while building the graph (higher → better index quality, slower ingestion).
  - `ef_search`: Beam width at query time (higher → better recall, higher query latency).

### Metadata Filtering
Attaching structured attributes (e.g., `tenant_id`, `department`, `allowed_roles`, `doc_type`, `updated_at`) to each vector allows constraining search space **during** traversal (pre-filtering / filterable HNSW). This is essential for both **precision** (searching only active policy versions) and **security** (enforcing document-level authorization before chunks ever reach the LLM).

### Hybrid Search
Combines:
- **Dense vector search:** Captures semantic meaning and paraphrases.
- **Sparse / lexical search (BM25 / SPLADE):** Captures exact keywords, error codes, CVEs, RFC numbers, and product IDs that dense embeddings sometimes blur.
- **Score fusion (e.g., Reciprocal Rank Fusion — RRF):** Merges both ranked lists without requiring identical score scales, often improving recall significantly over either method alone.

### Vector Indexing & Compression
To balance RAM cost and latency at scale, vector databases support:
- **Scalar quantization (e.g., FP32 → INT8):** ~4x memory reduction with minimal recall drop.
- **Product / Binary quantization (PQ / BQ):** Stronger compression for tens of millions of vectors, often paired with exact rescoring of top candidates.
- **On-disk / memory-mapped storage:** Offloads cold segments to NVMe while keeping hot index data responsive.

### Retrieval Performance Metrics
- **Recall@k:** Fraction of true relevant items present in top-k results.
- **MRR / NDCG@k:** Measures whether relevant chunks appear near the very top.
- **QPS & p95/p99 latency:** Throughput and tail latency under realistic filtered concurrency (note that highly selective filters can degrade naive post-filtering and require filter-aware indexes).

---

## 2. Database Selection for the Enterprise Permissioned PDF Chatbot

See the full four-way matrix in [comparison_table.md](comparison_table.md).

### Proposed Choice: **Qdrant**

For an enterprise chatbot searching thousands of internal PDF documents with strict **per-user permission filtering**, **Qdrant** is selected as the primary vector database:

1. **First-class Filterable HNSW:** Qdrant natively integrates payload index filters directly into HNSW graph traversal, preventing the "empty result / recall collapse" problem common with naive post-filtering when a user only has access to a small subset of documents.
2. **Rich Payload & Security Metadata Support:** Supports keyword arrays (`allowed_roles`), exact tenant keys (`tenant_id`), booleans (`is_active`), and timestamp ranges—ideal for enforcing RBAC/ABAC and document lifecycle rules.
3. **Native Hybrid Search:** Supports both dense and sparse vectors within the same collection and integrates rank fusion cleanly.
4. **Deployment Flexibility:** Runs effortlessly as a local Docker container for dev/testing, single-node on-prem/air-gapped Kubernetes for sensitive enterprises, or distributed cluster as data grows.
5. **Memory Efficiency & Performance:** Written in Rust with support for INT8 scalar/binary quantization, memory-mapped storage, and predictable tail latency.

### When PostgreSQL with `pgvector` Would Be the Better Choice
Choose **PostgreSQL + `pgvector`** instead when:
- You already operate PostgreSQL as your primary system of record and want **strong ACID joins** between users, ACL tables, audit logs, and embeddings in a single database.
- Your corpus is moderate in size (e.g., tens of thousands to low single-digit millions of chunks) and team operational simplicity outweighs specialized vector features.
- You want Row-Level Security (RLS) policies defined uniformly in SQL across relational and vector records.
- You prefer minimizing infrastructure footprint (one backup, one HA setup, one security boundary).

---

## 3. Vector Retrieval Architecture Diagram

```mermaid
flowchart LR
    subgraph Ingest["Ingestion Pipeline"]
        PDF["Internal PDFs"] --> PARSE["Parser & Chunker"]
        PARSE --> ACL["ACL / Metadata Enricher<br/>(tenant, department, allowed_roles)"]
        ACL --> ENCODE["Embedding Model<br/>(Dense + Optional Sparse)"]
    end

    subgraph Storage["Qdrant Collection: enterprise_docs"]
        HNSW["HNSW Dense Index<br/>(Cosine, INT8 optional)"]
        SPARSE["Sparse / Lexical Index<br/>(BM25-style terms)"]
        PAYLOAD["Indexed Payload Store<br/>(tenant_id, allowed_roles, is_active)"]
    end

    subgraph Query["Permission-Aware Query"]
        REQ["Authenticated Query + Server Roles"] --> QENC["Query Embedding"]
        QENC --> SEARCH["Filterable Hybrid Search<br/>(MUST tenant_id & allowed_roles)"]
        SEARCH --> RRF["Rank Fusion (RRF)"]
        RRF --> TOPK["Top-k Authorized Chunks"]
    end

    ENCODE --> HNSW
    ENCODE --> SPARSE
    ACL --> PAYLOAD
    HNSW --> SEARCH
    SPARSE --> SEARCH
    PAYLOAD --> SEARCH
```

---

## 4. Example Embedding Storage Schema (Qdrant Point Payload)

```json
{
  "id": "8f14e45f-eaab-4c19-9b4a-5e27c6b1a001",
  "vector": {
    "dense": [0.0124, -0.0418, "... 1024 floats total ..."]
  },
  "payload": {
    "tenant_id": "corp-acme",
    "doc_id": "SEC-POL-014",
    "doc_title": "API Key Rotation Standard",
    "source_path": "security/policies/api_key_rotation.pdf",
    "page_number": 4,
    "chunk_index": 7,
    "content_hash": "sha256:9f86d081884c7d659a2feaa0c55ad015...",
    "department": "security",
    "classification": "internal",
    "allowed_roles": ["security-team", "backend-engineering", "sre"],
    "is_active": true,
    "updated_at": "2026-01-15T10:00:00Z",
    "text": "Production API keys must be rotated every 90 days using the automated secrets manager..."
  }
}
```

> **Security Note:** Payload indexes should be explicitly created on `tenant_id`, `allowed_roles`, `classification`, and `is_active` so Qdrant evaluates authorization filters efficiently during graph traversal.

---

## 5. Python Integration Example (Qdrant Client Pattern)

> *Note: This illustrative example shows the integration pattern using `qdrant-client` (not listed in `requirements.txt` because Assignment 1 uses SQLite only; install `qdrant-client` when running against a local Qdrant instance).*

```python
from __future__ import annotations

from qdrant_client import QdrantClient, models

COLLECTION_NAME = "enterprise_docs"


def init_collection(client: QdrantClient, vector_size: int = 1024) -> None:
    """Create the collection with cosine distance and indexed ACL payload fields."""
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=models.VectorParams(
                size=vector_size,
                distance=models.Distance.COSINE,
            ),
        )

    # Index fields used in mandatory authorization and freshness filters.
    for field_name in ("tenant_id", "allowed_roles", "classification"):
        client.create_payload_index(
            collection_name=COLLECTION_NAME,
            field_name=field_name,
            field_schema=models.PayloadSchemaType.KEYWORD,
        )
    client.create_payload_index(
        collection_name=COLLECTION_NAME,
        field_name="is_active",
        field_schema=models.PayloadSchemaType.BOOL,
    )


def search_authorized_chunks(
    client: QdrantClient,
    query_vector: list[float],
    tenant_id: str,
    user_roles: list[str],
    top_k: int = 5,
) -> list[dict]:
    """Perform cosine similarity search constrained by server-verified ACL claims."""
    if not user_roles:
        # Fail closed: users with no verified roles receive zero chunks.
        return []

    acl_filter = models.Filter(
        must=[
            models.FieldCondition(
                key="tenant_id",
                match=models.MatchValue(value=tenant_id),
            ),
            models.FieldCondition(
                key="is_active",
                match=models.MatchValue(value=True),
            ),
            models.FieldCondition(
                key="allowed_roles",
                match=models.MatchAny(any=user_roles),
            ),
        ]
    )

    response = client.query_points(
        collection_name=COLLECTION_NAME,
        query=query_vector,
        query_filter=acl_filter,
        limit=top_k,
        with_payload=True,
    )

    return [
        {
            "doc_id": point.payload.get("doc_id"),
            "title": point.payload.get("doc_title"),
            "page": point.payload.get("page_number"),
            "score": round(point.score, 4),
            "text": point.payload.get("text"),
        }
        for point in response.points
        if point.payload is not None
    ]
```

### Key Takeaway
Notice two deliberate security choices in `search_authorized_chunks`:
1. **Fail closed:** Empty `user_roles` returns `[]` immediately instead of running an unfiltered query.
2. **Server-derived filter:** `tenant_id` and `user_roles` come strictly from the validated backend auth context (JWT/RBAC), **never** from client request JSON or LLM-generated parameters.

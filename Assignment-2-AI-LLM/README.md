# Assignment 2 – AI, LLM, Vector Databases, and AI Security

This directory presents structured technical answers covering AI self-assessment, enterprise LLM chatbot architecture (RAG), vector database selection and engineering, and OWASP-aligned AI security controls.

## Directory Contents

| File | Scope |
| :--- | :--- |
| [README.md](README.md) | Overview and Question 1 self-assessment framework (A/B/C rating scale). |
| [llm_architecture.md](llm_architecture.md) | Question 2: Enterprise knowledge-base chatbot architecture, RAG workflow, Mermaid diagrams, RAG vs. fine-tuning, and operational/security trade-offs. |
| [vector_database.md](vector_database.md) | Question 3: Embeddings, similarity metrics, HNSW, hybrid search, Qdrant justification, pgvector trade-offs, schema, and Python examples. |
| [comparison_table.md](comparison_table.md) | Side-by-side comparison of PostgreSQL (`pgvector`), Qdrant, Chroma, and Milvus. |
| [ai_security_considerations.md](ai_security_considerations.md) | Dedicated AI Security Engineering design referencing OWASP Top 10 for LLM Applications (2025), practical mitigations, and security architecture diagram. |
| [architecture_diagram.png](architecture_diagram.png) | Visual diagram of the enterprise permission-aware RAG chatbot architecture. |
| [rag_workflow.png](rag_workflow.png) | Visual end-to-end RAG ingestion and query workflow diagram. |

---

## Question 1: AI/ML Self-Assessment Framework

### Rating Definitions

| Rating | Meaning | Expected Interview Evidence |
| :--- | :--- | :--- |
| **A** | Can independently code | Can design, implement, debug, and test end-to-end solutions without step-by-step guidance; can explain trade-offs and edge cases. |
| **B** | Can code under supervision | Understands core concepts and can implement guided tasks or modify existing pipelines; may require review for architecture or tuning decisions. |
| **C** | Little or no understanding | Limited conceptual familiarity or no hands-on implementation experience yet. |

### Candidate Self-Assessment (Editable Placeholders)

> **Important:** Ratings below are intentionally left as editable placeholders so no unverified self-assessment claim is submitted on the candidate's behalf. Replace each `[A / B / C]` marker and fill in verifiable project or coursework evidence before publishing.

| Domain | Rating | Verifiable Evidence to Provide | Concrete Benchmark Check |
| :--- | :---: | :--- | :--- |
| **Large Language Models (LLMs)** | `[A / B / C]` | `[e.g., RAG pipeline built, prompt-design experience, API integration using Python, evaluation scripts]` | Can implement chunking, embedding ingestion, vector retrieval, structured prompt assembly, and timeout/rate-limit handling? |
| **Deep Learning (DL)** | `[A / B / C]` | `[e.g., PyTorch/TensorFlow coursework, CNN/RNN/Transformer labs, fine-tuning or inference notebooks]` | Can explain backpropagation, overfitting regularization, attention mechanism, and train/eval loops in PyTorch? |
| **Artificial Intelligence (AI)** | `[A / B / C]` | `[e.g., B.Tech AI coursework, search/planning algorithms, agent tool-calling prototypes]` | Can distinguish symbolic AI, classical ML, generative AI, and agentic workflows with clear failure modes? |
| **Machine Learning (ML)** | `[A / B / C]` | `[e.g., scikit-learn classification/regression projects, feature engineering, cross-validation]` | Can build a leak-free train/validation/test split, choose metrics beyond accuracy, and diagnose bias vs. variance? |

### How to Defend Your Chosen Ratings in an Interview

- **For an A rating:** Bring a concrete repository link or code snippet you wrote yourself, explain the bugs you encountered, and articulate why you picked one design over an alternative.
- **For a B rating:** Be direct about what you implemented with guidance or documentation versus what you would double-check in production (e.g., hyperparameter tuning, evaluation harnesses, distributed training).
- **For a C rating:** State the gap concisely and explain the concrete learning path or small hands-on prototype you plan to build next—engineering interviewers generally prefer calibrated honesty over inflated ratings.

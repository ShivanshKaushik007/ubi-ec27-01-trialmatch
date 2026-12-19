# ADR-002: PostgreSQL + `pgvector` and Local `all-MiniLM-L6-v2` Embeddings for RAG

- **Status:** Accepted
- **Date:** 2026-12-19
- **Context:** TrialMatch needs both relational storage (patients, trials, sites, referrals, users, audit log) and semantic vector search over eligibility criterion bullets, brief summaries, and arms/interventions with strict metadata filtering (`nct_id`, `condition`, `phase`, `age`, `sex`). It must run cleanly in Docker Compose with no paid API keys.

## Options Considered
1. **Separate vector DB (Chroma/Qdrant/Pinecone) + PostgreSQL** — Adds another container or cloud dependency, increases RAM usage, and splits transactional consistency (a trial deleted/updated in Postgres can drift out of sync with the vector store).
2. **Hosted embedding API (OpenAI/Cohere)** — Adds cost, requires API keys, and breaks offline/zero-key reproducibility.
3. **PostgreSQL 16 + `pgvector` + local `sentence-transformers` (`all-MiniLM-L6-v2`, 384-dim)** — Single database engine handles ACID relational tables *and* cosine similarity search with SQL `WHERE` metadata filters in one query.

## Decision
Choose **Option 3**: store chunk text, metadata, and 384-dimensional embeddings directly in PostgreSQL (`criteria_chunks` table) using the `pgvector` extension, generated locally with `sentence-transformers/all-MiniLM-L6-v2`.

## Trade-offs & Consequences
- **Pros:** Fewer containers to operate, atomic consistency between trial records and their vectors, exact SQL metadata pre-filtering before vector ranking, ~100 MB embedding model footprint on CPU.
- **Cons:** Not as fast as dedicated distributed vector indexes at hundreds of millions of vectors; totally sufficient for tens of thousands of clinical trial criterion chunks.

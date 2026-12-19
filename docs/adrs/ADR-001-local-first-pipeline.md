# ADR-001: Local-First Bronze/Silver/Gold Pipeline with Delta Tables (`deltalake`) + Optional Databricks Notebooks

- **Status:** Accepted
- **Date:** 2026-12-19
- **Context:** The assignment recommends Databricks Free Edition for Bronze, Silver, and Gold Delta tables, while requiring mandatory local Docker Compose execution (`AC-07`) and zero paid services. Additionally, Databricks Free Edition restricts outbound internet access to a limited set of domains, which may block direct API calls to `clinicaltrials.gov` from notebooks.

## Options Considered
1. **Databricks-only pipeline** — Fails local Docker Compose execution for reviewers without a Databricks account and risks outbound internet blocks or quota pauses.
2. **CSV/SQLite local scripts only** — Runs locally, but loses real Delta table format (ACID transactions, schema enforcement, partition overwrite/merge) and does not mirror the Databricks architecture.
3. **Local-first Python + `pandas` + `deltalake` (`delta-rs`) + optional Databricks PySpark notebooks** — Uses real Delta Lake format locally with zero JVM/Spark overhead inside Docker Compose, while providing equivalent PySpark notebooks in `pipelines/databricks/` for optional cloud execution.

## Decision
Choose **Option 3**: implement the primary idempotent Bronze → Silver → Gold pipeline in Python using `pandas` and `deltalake` (writing partitioned Delta tables locally and loading Gold views into PostgreSQL), accompanied by matching PySpark notebooks in `pipelines/databricks/`.

## Trade-offs & Consequences
- **Pros:** Fast startup on an 8 GB RAM reviewer laptop (`AC-07`), deterministic tests in CI without cloud credentials, true Delta format without Spark JVM memory overhead.
- **Cons:** Not horizontally distributed for terabyte-scale datasets; migrating to full Databricks clusters requires using the provided PySpark notebooks instead of the `pandas` engine.

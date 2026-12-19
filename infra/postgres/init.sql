-- Runs automatically the first time the PostgreSQL container initializes.
-- Enables the pgvector extension so we can store and search AI embeddings
-- right inside PostgreSQL alongside our normal relational tables.
CREATE EXTENSION IF NOT EXISTS vector;

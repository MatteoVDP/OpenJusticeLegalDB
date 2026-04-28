# OpenJusticeLegalDB

A toy legal retrieval system with a triple-database architecture: PostgreSQL for source of truth, Pinecone for semantic embeddings, and Neo4j for citation graph traversal.

## Components

- `backend/`
  - `app.py`: Flask API for ingestion and search.
  - `models.py`: PostgreSQL schema for statutes, cases, and citations.
  - `ingestion.py`: pipeline for text preprocessing, vector indexing, and graph creation.
  - `retrieval.py`: hybrid search + Neo4j relational expansion + CRAG-style grading.
  - `updates.py`: mock statute versioning and Kafka-based overrule invalidation.
  - `utils.py`: issue-based chunking, coreference replacement, PII scrubbing.

- `frontend/`
  - `pages/index.js`: basic Next.js UI mock-up for query input and audit trail display.

## Getting Started

1. Install Python dependencies:

```bash
python3 -m pip install -r requirements.txt
```

2. Configure environment variables for PostgreSQL, Neo4j, Pinecone, and OpenAI as needed. Example:

```bash
export DATABASE_URL="postgresql+psycopg2://postgres:postgres@localhost:5432/openjustice"
export SQLITE_FALLBACK="sqlite:///./openjustice.db"
export NEO4J_URI="bolt://localhost:7687"
export NEO4J_USER="neo4j"
export NEO4J_PASSWORD="password"
export PINECONE_API_KEY="your_key"
export PINECONE_ENV="us-west1-gcp"
export OPENAI_API_KEY="your_key"
```

> There is no shipped dataset in the repository yet. You can seed sample legal data with the included demo script.
> If Postgres is unavailable, the backend will automatically fall back to SQLite using `SQLITE_FALLBACK`.
> Pinecone and Neo4j are optional for the demo; the seed script will use an in-memory semantic index if Pinecone is not configured.

3. Seed demo data and inspect a query result:

```bash
python3 -m backend.seed_demo
```

4. Start the Flask backend:

```bash
python3 backend/app.py
```

4. Start the frontend mock:

```bash
cd frontend
npm install
npm run dev
```

## Notes

- The backend enforces final validity by checking `is_good_law = TRUE` before returning results.
- Statute updates are versioned by `sha256_hash` changes, with old records preserved and new versions inserted.
- Kafka messages can trigger targeted invalidation of downstream legal nodes through the Neo4j DAG.
- The frontend mock shows the AI answer and an audit trail with explicit `node_id` citations.

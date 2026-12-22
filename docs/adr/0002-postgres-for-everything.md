# 2. PostgreSQL for data, text search and vectors

**Status:** accepted

Rows, full text search and embeddings (pgvector) share one PostgreSQL.

**Why.** Permission and metadata filters run in the same query as the search, so a result from
another workspace is never fetched in the first place. A document and its index change in one
transaction.

**Cost.** A dedicated vector database scales further. The retrieval code sits behind one module, so
this can change if a single server stops being enough.

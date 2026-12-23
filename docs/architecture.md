# Architecture

```mermaid
flowchart LR
  person([Browser]) --> web[web<br/>Next.js]
  web -- "/api, same origin" --> api[api<br/>FastAPI]
  api --> db[(PostgreSQL<br/>pgvector)]
  api --> files[(S3 storage)]
  api --> queue[(Redis)]
  queue --> worker[worker<br/>Dramatiq]
  worker --> db
  worker --> files
  worker --> engine[[engine<br/>Python package]]
  api -. optional .-> model([Language model])
  worker -. optional .-> model
```

| Part | Path | Responsibility |
| --- | --- | --- |
| Engine | `packages/engine` | Extraction, passages, rank fusion, citation checks, metrics. No database, no web |
| API | `apps/api` | Accounts, access, search, answers. Puts long work in the queue |
| Worker | `apps/api`, `worker.py` | Processes documents, reads the graph, runs evaluations |
| Web | `apps/web` | Landing page and application. Talks only to the API |

Only the web container has an open port, and only on `127.0.0.1`.

## Data

```mermaid
erDiagram
  WORKSPACE ||--o{ DOCUMENT : has
  WORKSPACE ||--o{ MEMBER : has
  DOCUMENT ||--o{ VERSION : has
  VERSION ||--o{ BLOCK : "is read into"
  VERSION ||--o{ CHUNK : "is cut into"
  CHUNK }o--|| EMBEDDING : "same text, same vector"
  CONVERSATION ||--o{ ANSWER : has
  ANSWER ||--o{ CITATION : "is supported by"
  CITATION }o--|| VERSION : quotes
  ENTITY ||--o{ RELATION : joins
  RELATION ||--o{ EVIDENCE : "is stated by"
  EVIDENCE }o--|| CHUNK : "is in"
```

A block, a passage and a citation are positions in the text of one version. That is how the reader
can mark the exact words, and why an old citation never points at new text.

## A question

```mermaid
sequenceDiagram
  actor P as Person
  participant A as API
  participant D as PostgreSQL
  participant M as Language model
  P->>A: Question
  A->>D: Nearest by meaning, and best by words
  A->>A: Join the two rankings
  alt Nothing relevant
    A-->>P: Not enough evidence
  else
    A->>M: Question and numbered passages
    M-->>A: Sentences, each with quotations
    A-->>P: Draft, while it is written
    A->>A: Find every quotation in its document
    A-->>P: Checked answer
  end
```

## Work that survives a restart

Each step of a document is a row, so processing continues after the last one that finished. When a
worker starts, it looks for documents, graph readings, comparisons and evaluations that were
interrupted. Steps can run twice without making duplicates.

## Decisions

Each has a page in [`adr`](adr):

1. [The engine is separate](adr/0001-separate-engine.md)
2. [PostgreSQL for everything](adr/0002-postgres-for-everything.md)
3. [Dramatiq for the queue](adr/0003-dramatiq.md)
4. [Object storage](adr/0004-object-storage.md)
5. [Session cookie](adr/0005-session-cookie.md)
6. [Licence](adr/0006-licence.md)
7. [An embedding model inside the image](adr/0007-local-embeddings.md)
8. [Quotations are checked by code](adr/0008-checked-quotations.md)
9. [A relation needs a sentence](adr/0009-relations-need-a-sentence.md)
10. [Evaluations use the real search](adr/0010-evaluate-the-real-search.md)
11. [Reranking is included and off](adr/0011-reranking-is-off.md)

# Search

A search reads the passages of the current version of each document, never of older ones.

## Passages

| Strategy | Where it cuts |
| --- | --- |
| Structural (default) | At headings, slides and sheets. Inside a long section, between paragraphs, then sentences |
| Semantic | Where neighbouring sentences are least alike |
| Recursive | Fills each passage to the limit, preferring natural breaks |
| Fixed | At the limit |

A passage is always an exact slice of the document. A table is never cut if it fits. A long one is
split between rows, and each part keeps the header beside it as context.

## Ranking

1. **By meaning.** The question becomes a vector, and pgvector finds the nearest passages.
2. **By words.** PostgreSQL full-text search finds the forms of each word in the language of each
   document. Rare words weigh more, and repeated words count less each time.
3. **Together.** Reciprocal Rank Fusion adds `1 / (60 + position)` from each ranking. Positions can
   be joined, but the two scores cannot, because their scales are different.

Passages from a list of references lose 40% of their score. **Explain this ranking** on the search
page shows all of this for a real search.

The workspace, the filters and the current version are conditions inside both queries. Nothing is
fetched first and removed later.

## A second reading

Reranking is optional and off. A model reads the question together with each of the first 12 passages
and orders them again. Turn it on with `ARCHIVE_RERANK_PROVIDER=local`, or use a server with the
format of Cohere and Jina. [What we measured](evaluation.md#our-measurements) explains why it is off.

## Exact or approximate

Up to 20,000 vectors, a workspace is compared exactly: every passage is considered. Above that,
search uses an HNSW index, which is much faster and can miss a passage.

## Changing the model

Each combination of provider, model and size is a separate space with its own index, because
vectors from two models cannot be compared. After a change in `.env`, workers make the new vectors
in the background. A workspace starts to use them only when every document has them.

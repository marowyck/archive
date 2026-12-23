# Knowledge graph

A graph of the people, places, things and ideas in your documents, and what joins them. Every line
leads to the sentence that states it.

## From a passage to the graph

1. **Read.** A language model gets one passage at a time and lists entities and relations. For each
   relation it must copy the sentence that states it.
2. **Check.** Code looks for every name and every sentence in the passage. What is not there is
   dropped, and the number of dropped items is stored.
3. **Join.** "The Analytical Engine" and "analytical engine" are one entity. "Babbage" is "Charles
   Babbage" when one passage has both names. For the rest, join two entities by hand with
   **Correct**. Archive remembers it for documents that come later.

Nothing is read until you choose the documents, because a model is asked once for each passage. An
owner can turn on reading every new document. Graph work has its own queue, one passage at a time,
so indexing never waits for a whole book.

| Dropped by the checks | Example |
| --- | --- |
| Names that are not in the passage | A person the model knows from elsewhere |
| Sentences that do not name both sides, or name one and refer to the other | "It was designed by Tobias Merrin" stays |
| Relations between kinds that make no sense | A lighthouse located in 1887 |
| Quantities, headings and ordinary words that no relation needs | "410 kilograms", "Monthly tasks", "boat" |

## Stated and suspected

| | Stated | Suspected |
| --- | --- | --- |
| Drawn as | A solid line, with an arrow when it has a direction | A dashed line, only when you ask |
| Comes from | A sentence in a document | Two entities named together in two or more passages |
| Leads to | The sentence | Those passages |
| Stored | Yes | No, it is computed when asked |

**What this proves.** The sentence is in the document and names what it should. The kind of the
relation is the reading of a model, and a small one is sometimes wrong, so the sentence is always
one click away.

## New versions

Only current versions are in the graph. When a document that was read gets a new version, only the
passages that changed go to the model. Deleting a document removes its evidence, then relations
without evidence and entities that nothing names.

## Large graphs

The page shows the 300 most mentioned entities and says when there are more. Above 80, entities that
are tightly joined open as groups, found with the Louvain method. Click a group to open it. The list
beside the graph has the same entities and works with a keyboard.

## The API

All of these are under `/api/v1/workspaces/{id}`.

| Request | Does |
| --- | --- |
| `GET /graph` | Entities and relations. Filters: `kind`, `relation`, `document`, `collection`, `around`, `suspected`, `limit` |
| `GET /graph/status` | What was read in each document |
| `POST /graph/build` | Reads documents, or every document when the list is empty |
| `POST /graph/stop` | Forgets the passages that are waiting |
| `GET /entities?q=` | Finds entities by any of their names |
| `GET /entities/{id}` | One entity with its relations and mentions |
| `GET /entities/{id}/together/{other}` | The passages behind a suspected relation |
| `PATCH /entities/{id}` and `POST /entities/{id}/merge` | Corrects one, or joins two |
| `GET /relations/{id}` | One relation with its sentences |

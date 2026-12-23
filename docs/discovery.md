# Discovery

What documents have to do with each other. Everything here leads to the passages that show it.

| | How it is found | Needs a language model |
| --- | --- | --- |
| Related documents | Their passages are compared by meaning. The pairs that are most alike are shown side by side | No |
| Topics | Passages are grouped by their vectors, and each group is named by the words that set it apart | No |
| Recurring | Entities that several documents name | A graph that was already read |
| Possible contradictions | A model reads pairs of passages about the same thing | Yes, only when you ask |

## Related documents

Two passages count as alike when their similarity is 0.90 or more with the model in the image. This
limit is high because unrelated passages from old books scored up to 0.89. Text that is almost equal
in three or more other documents, such as a licence, does not count.

## Possible contradictions

The model gets two passages from different documents and must copy a sentence from each. Code checks
that both sentences are there, as it does for answers. A pair that fails is dropped. The result is a
suspicion for you to judge, and you can dismiss it.

One run compares up to 20 pairs. It does not prove that the rest agrees.

**Use a capable model for this.** On our six books, `granite4:micro` compared 18 pairs in three
minutes and pointed at 4. The quotations were real, and none of the 4 was a contradiction.

## Versions

**Changes**, in the reader, compares two versions paragraph by paragraph and marks the words that
are different. It also says how many answers quote the earlier version. A passage that did not
change keeps its vector.

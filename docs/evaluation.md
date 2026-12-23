# Evaluation

The page **Quality** answers one question: does a change make search and answers better with *your*
documents?

## Questions

A set has questions, and for each one the words in a document that answer it. Archive refuses words
that are not in the document. A question without them is one that should be refused.

Write a set on the page, or import it:

```json
[
  {
    "question": "How many cards did the loom use?",
    "answer": "About 24,000",
    "evidence": [{ "document": "Notes on looms", "quote": "twenty-four thousand cards" }]
  },
  { "question": "Who won the 1998 World Cup?", "answer": "", "evidence": [] }
]
```

## What is measured

| Measure | Meaning | Decided by |
| --- | --- | --- |
| Recall | Share of the expected words that are in the first *k* passages | Code |
| Precision | Share of those passages that have expected words | Code |
| MRR | 1 when the right passage is first, 0.5 when it is second | Code |
| NDCG | How close the order is to the best one | Code |
| Right to answer | Answered what can be answered, and refused the rest | Code |
| Citations | Sentences whose quotations exist and support their numbers | Code |
| Right source | Expected words that the answers cite | Code |
| Faithful, relevant, context, correct | Opinion of a language model | **The same model that answers** |

The last row is marked as an opinion on the page too. A small model is a weak judge of itself.

## How a run works

It uses the search of the product, not a copy of its code. To try another way of cutting passages,
Archive makes a hidden copy of the workspace and deletes it at the end. Your workspace does not
change. A run stopped by a restart continues.

## Our measurements

Six books in the public domain, by Lovelace and Menabrea, Lardner, Babbage and Boole. 24 questions
with an answer and 3 without. First 5 passages, on a laptop.

| Configuration | Recall | MRR | NDCG | Search time |
| --- | ---: | ---: | ---: | ---: |
| **Meaning and words (default)** | **0.75** | 0.52 | 0.58 | 118 ms |
| Meaning and words, reranked | 0.71 | **0.58** | **0.62** | 1.8 s |
| Meaning and words, fixed passages of 320 tokens | 0.71 | 0.54 | 0.58 | 187 ms |
| Meaning and words, passages of 160 tokens | 0.67 | 0.46 | 0.51 | 159 ms |
| Meaning only | 0.63 | 0.39 | 0.45 | 53 ms |
| Words only | 0.54 | 0.42 | 0.45 | 85 ms |


### Answers

The same questions, answered by `granite4:micro` (2.1 GB) on a GTX 1050 Ti with 4 GB.

| | Result |
| --- | ---: |
| Questions with an answer in the books | 24 |
| Answered | 15 |
| Right, compared with the expected answers | 13 |
| Wrong, compared with the expected answers | 2 |
| Said there was not enough evidence, or had no real quotation | 9 |
| Questions without an answer in the books | 3 |
| Refused, as they should be | 2 |
| Sentences with a real quotation and no warning | 95% |
| Usual time of an answer | 20 s |

**The model was a poor judge.** Asked to compare its answers with the expected ones, it called all 15
correct. The opinion of a small model is in the app, marked as an opinion, and should not be trusted.

**A real quotation can support a false sentence.** Asked for the salary of Ada Lovelace, the model
gave a real quotation about the salary of someone else. After that we added the
[warning about names](answers.md), which now marks this sentence. The 95% was measured before it.

### Volume

`scripts/measure_volume.py` fills a separate database with 50,000 made-up passages in 1,000
documents, then times the real code. The model that turns a question into a vector is not included.

| | Usual | 19 of 20 |
| --- | ---: | ---: |
| Search, meaning and words | 124 ms | 239 ms |
| Search, meaning only | 152 ms | 194 ms |
| Search, words only | 84 ms | 136 ms |
| Library | 21 ms | 55 ms |
| Analytics | 72 ms | 147 ms |
| Subjects, the first time | 1.5 s | |

The first 10 passages from the approximate index were the same as in an exact comparison. Made-up
vectors are easier to separate than real ones, so expect a little less.

### Questions

The questions are in [`fixtures/evaluation`](../fixtures/evaluation/calculating-engines.json).

**How to read them.** With 24 questions, one more quotation found moves recall by about 0.04, so
small differences mean nothing. We wrote the questions, which favours no method on purpose but is not
independent. The numbers support the defaults on these books only.

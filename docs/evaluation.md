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
| **Meaning and words (default)** | **0.75** | 0.52 | 0.58 | 115 ms |
| Meaning and words, reranked | 0.71 | **0.58** | **0.62** | 2.7 s |
| Meaning and words, fixed passages of 320 tokens | 0.71 | 0.54 | 0.58 | 187 ms |
| Meaning and words, passages of 160 tokens | 0.67 | 0.46 | 0.51 | 159 ms |
| Meaning only | 0.63 | 0.39 | 0.45 | 64 ms |
| Words only | 0.54 | 0.42 | 0.45 | 86 ms |

The time of the reranked run was measured before we made exact comparison faster, so part of it is
not the model.

The questions are in [`fixtures/evaluation`](../fixtures/evaluation/calculating-engines.json).

**How to read them.** With 24 questions, one more quotation found moves recall by about 0.04, so
small differences mean nothing. We wrote the questions, which favours no method on purpose but is not
independent. The numbers support the defaults on these books only.

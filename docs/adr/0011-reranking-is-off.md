# 11. Reranking is included and off

**Status:** accepted

A second model that reads the question together with each passage is often recommended. We measured
it instead of assuming.

| First 5 passages, 27 questions, 6 books | Recall | MRR | NDCG | Search time |
| --- | ---: | ---: | ---: | ---: |
| Without | 0.75 | 0.52 | 0.58 | 115 ms |
| With mmarco-mMiniLMv2, 12 passages | 0.71 | 0.58 | 0.62 | 2.7 s |

The second time was measured before exact comparison became faster, so part of it is not the model.

**Decision.** The model is in the image, and `ARCHIVE_RERANK_PROVIDER=local` turns it on. It is off
by default: it put the right passage higher, but lost some passages, and made each search much
slower on a processor.

**To decide for your documents**, run the same questions with and without it on the page Quality.

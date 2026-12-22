# 1. Keep the engine apart from the API

**Status:** accepted

Extraction, chunking, ranking and citation checks live in `packages/engine`, which knows nothing
about the database, the network or HTTP.

**Why.** These are the parts that must be right. Without services around them, they can be tested
with small inputs and exact expected outputs.

**Cost.** Two Python packages instead of one, and some copying between their types.

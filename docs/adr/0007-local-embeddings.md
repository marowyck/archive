# 7. An embedding model inside the image

**Status:** accepted

Search by meaning should work after `docker compose up`, without a key and without sending
documents anywhere.

**Decision.** The image contains multilingual-e5-small (MIT), quantized to 118 MB and pinned by
hash. It runs on the CPU with onnxruntime. Another server can be used instead.

**Why this model.** It reads 512 tokens. The other small multilingual model we considered,
paraphrase-multilingual-MiniLM-L12-v2, reads 128 and would ignore the end of most passages. On four
test questions, the quantized model ranked passages the same as the full one.

**Cost.** Each process that makes vectors uses about 400 MB more memory, and long books take
minutes on a slow CPU.

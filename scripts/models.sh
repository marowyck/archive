#!/usr/bin/env sh
# Downloads the models for running tests outside Docker. The image does the same.
set -eu
folder="${1:-models}"
embedder="https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78"
reranker="https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1/resolve/1427fd652930e4ba29e8149678df786c240d8825"
mkdir -p "$folder/multilingual-e5-small" "$folder/mmarco-mMiniLMv2-L12-H384-v1"
cd "$folder"
curl -fL --retry 3 -o multilingual-e5-small/model.onnx "$embedder/onnx/model_quantized.onnx"
curl -fL --retry 3 -o multilingual-e5-small/tokenizer.json "$embedder/tokenizer.json"
curl -fL --retry 3 -o mmarco-mMiniLMv2-L12-H384-v1/model.onnx "$reranker/onnx/model_quint8_avx2.onnx"
curl -fL --retry 3 -o mmarco-mMiniLMv2-L12-H384-v1/tokenizer.json "$reranker/tokenizer.json"
sha256sum -c <<SUMS
f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193  multilingual-e5-small/model.onnx
0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39  multilingual-e5-small/tokenizer.json
6c2513767fb63d008a4377bef7a7a3555433d9436342bb53e35a3a72ffc52d4b  mmarco-mMiniLMv2-L12-H384-v1/model.onnx
62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626  mmarco-mMiniLMv2-L12-H384-v1/tokenizer.json
SUMS

#!/usr/bin/env sh
# Downloads the embedding model for running tests outside Docker. The image does the same.
set -eu
folder="${1:-models}/multilingual-e5-small"
base="https://huggingface.co/Xenova/multilingual-e5-small/resolve/761b726dd34fb83930e26aab4e9ac3899aa1fa78"
mkdir -p "$folder"
curl -fL --retry 3 -o "$folder/model.onnx" "$base/onnx/model_quantized.onnx"
curl -fL --retry 3 -o "$folder/tokenizer.json" "$base/tokenizer.json"
sha256sum -c <<SUMS
f80102d3f2a1229f387d3c81909990d8945513e347b0eab049f7de3c6f98c193  $folder/model.onnx
0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39  $folder/tokenizer.json
SUMS

#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LLAMA_DIR="${ROOT_DIR}/external/llama.cpp"

mkdir -p "${ROOT_DIR}/external"

if [[ ! -d "${LLAMA_DIR}" ]]; then
  echo "Missing llama.cpp source directory: ${LLAMA_DIR}"
  echo "Copy llama.cpp into external/llama.cpp before running this script."
  exit 1
fi

if [[ ! -f "${LLAMA_DIR}/CMakeLists.txt" ]]; then
  echo "Invalid llama.cpp source directory: ${LLAMA_DIR}"
  echo "Expected to find ${LLAMA_DIR}/CMakeLists.txt"
  exit 1
fi

cmake -S "${LLAMA_DIR}" -B "${LLAMA_DIR}/build" \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_NATIVE=ON \
  -DGGML_BLAS="${GGML_BLAS:-OFF}" \
  -DGGML_BLAS_VENDOR="${GGML_BLAS_VENDOR:-OpenBLAS}" \
  -DLLAMA_CURL=ON

cmake --build "${LLAMA_DIR}/build" --config Release -j "${BUILD_JOBS:-$(nproc)}"

echo "llama.cpp build finished:"
echo "${LLAMA_DIR}/build/bin/llama-cli"
echo "${LLAMA_DIR}/build/bin/llama-completion"
echo "${LLAMA_DIR}/build/bin/llama-server"

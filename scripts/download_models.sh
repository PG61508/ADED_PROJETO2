#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MODEL_DIR="${ROOT_DIR}/models"

mkdir -p "${MODEL_DIR}"

download() {
  local repo="$1"
  local file="$2"
  local out="${MODEL_DIR}/${file}"

  if [[ -f "${out}" ]]; then
    echo "Already present: ${out}"
    return
  fi

  echo "Downloading ${repo}/${file}"
  if command -v hf >/dev/null 2>&1; then
    hf download "${repo}" "${file}" --local-dir "${MODEL_DIR}"
  else
    huggingface-cli download "${repo}" "${file}" \
      --local-dir "${MODEL_DIR}" \
      --local-dir-use-symlinks False
  fi
}

if ! command -v hf >/dev/null 2>&1 && ! command -v huggingface-cli >/dev/null 2>&1; then
  echo "Neither hf nor huggingface-cli was found."
  echo "Install the Hugging Face CLI with: python3 -m pip install --user huggingface_hub"
  echo "Then login with: hf auth login"
  exit 1
fi

download "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF" "Meta-Llama-3.1-8B-Instruct-Q2_K.gguf"
download "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF" "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf"
download "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF" "Meta-Llama-3.1-8B-Instruct-Q5_K_M.gguf"
download "bartowski/Meta-Llama-3.1-8B-Instruct-GGUF" "Meta-Llama-3.1-8B-Instruct-Q8_0.gguf"
download "TheBloke/TinyLlama-1.1B-Chat-v1.0-GGUF" "tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf"
download "bartowski/SmolLM2-360M-Instruct-GGUF" "SmolLM2-360M-Instruct-Q4_K_M.gguf"

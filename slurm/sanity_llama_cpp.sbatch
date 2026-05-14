#!/usr/bin/env bash
#SBATCH --job-name=llamacpp-sanity
#SBATCH --account=F202500010HPCVLABUMINHOa
#SBATCH --partition=normal-arm
#SBATCH --output=logs/sanity_%j.out
#SBATCH --error=logs/sanity_%j.err
#SBATCH --time=00:20:00
#SBATCH --nodes=1
#SBATCH --exclude=cna[0001-0016]
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=46

set -euo pipefail

ROOT_DIR="${SLURM_SUBMIT_DIR:-$(pwd)}"
CONTAINER_IMAGE="${CONTAINER_IMAGE:-${ROOT_DIR}/containers/container-llama.sif}"
LLAMA_BIN_DIR="${LLAMA_BIN_DIR:-/opt/llama.cpp/build/bin}"
LOCAL_LLAMA_COMPLETION="${ROOT_DIR}/external/llama.cpp/build/bin/llama-completion"

PROMPT="Explain in two sentences what a distributed system is."

models=(
  "${ROOT_DIR}/models/Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf"
  "${ROOT_DIR}/models/tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf"
  "${ROOT_DIR}/models/SmolLM2-360M-Instruct-Q4_K_M.gguf"
)

module list || true

if command -v apptainer >/dev/null 2>&1; then
  CONTAINER_RUNTIME="apptainer"
elif command -v singularity >/dev/null 2>&1; then
  CONTAINER_RUNTIME="singularity"
else
  CONTAINER_RUNTIME=""
fi

THREADS="${SLURM_CPUS_PER_TASK:-$(nproc)}"
export OMP_NUM_THREADS="$THREADS"
export OPENBLAS_NUM_THREADS="$THREADS"

run_llama() {
  local model="$1"

  if [[ -f "${CONTAINER_IMAGE}" ]]; then
    if [[ -z "${CONTAINER_RUNTIME}" ]]; then
      echo "No container runtime found: expected apptainer or singularity"
      exit 1
    fi
    "${CONTAINER_RUNTIME}" exec --bind "${ROOT_DIR}:/workspace" "${CONTAINER_IMAGE}" bash -lc '
      set -euo pipefail
      LLAMA_COMPLETION="$1/llama-completion"
      if [[ ! -x "${LLAMA_COMPLETION}" ]]; then
        echo "llama-completion not found or not executable: ${LLAMA_COMPLETION}"
        exit 1
      fi
      "${LLAMA_COMPLETION}" --version || true
      "${LLAMA_COMPLETION}" \
        --model "$2" \
        --threads "$3" \
        --ctx-size 2048 \
        --n-predict 80 \
        --temp 0.2 \
        --prompt "$4"
    ' _ "${LLAMA_BIN_DIR}" "/workspace/models/$(basename "${model}")" "${THREADS}" "${PROMPT}"
  else
    "${LOCAL_LLAMA_COMPLETION}" --version || true
    "${LOCAL_LLAMA_COMPLETION}" \
      --model "${model}" \
      --threads "${THREADS}" \
      --ctx-size 2048 \
      --n-predict 80 \
      --temp 0.2 \
      --prompt "${PROMPT}"
  fi
}

for model in "${models[@]}"; do
  echo
  echo "===== ${model} ====="
  run_llama "${model}"
done

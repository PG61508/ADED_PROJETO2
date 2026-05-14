#!/usr/bin/env bash
#SBATCH --job-name=llamacpp-build-x86
#SBATCH --account=F202500010HPCVLABUMINHOx
#SBATCH --partition=normal-x86
#SBATCH --output=logs/build_llama_x86_%j.out
#SBATCH --error=logs/build_llama_x86_%j.err
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --time=01:00:00

set -euo pipefail

ROOT_DIR="${SLURM_SUBMIT_DIR:-$(pwd)}"
cd "${ROOT_DIR}"

module load GCC/13.3.0
module load CMake/3.31.8-GCCcore-13.3.0
module load git/2.45.1-GCCcore-13.3.0
module load OpenBLAS/0.3.27-GCC-13.3.0
module list || true

if ! command -v git >/dev/null 2>&1; then
  echo "git not found in PATH"
  exit 1
fi

if ! command -v cmake >/dev/null 2>&1; then
  echo "cmake not found in PATH"
  echo "Load the CMake module available on Deucalion before submitting, or add it to this script."
  exit 1
fi

export BUILD_JOBS="${SLURM_CPUS_PER_TASK:-16}"
export GGML_BLAS=ON
export GGML_BLAS_VENDOR=OpenBLAS

bash scripts/install_llama_cpp.sh

LLAMA_COMPLETION="${ROOT_DIR}/external/llama.cpp/build/bin/llama-completion"
if [[ ! -x "${LLAMA_COMPLETION}" ]]; then
  echo "Build finished, but llama-completion was not found at ${LLAMA_COMPLETION}"
  exit 1
fi

"${LLAMA_COMPLETION}" --version || true
echo "x86 llama.cpp build ready: ${LLAMA_COMPLETION}"

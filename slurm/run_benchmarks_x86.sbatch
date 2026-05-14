#!/usr/bin/env bash
#SBATCH --job-name=llamacpp-bench-x86
#SBATCH --account=F202500010HPCVLABUMINHOx
#SBATCH --partition=normal-x86
#SBATCH --output=logs/bench_x86_%j.out
#SBATCH --error=logs/bench_x86_%j.err
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=46
#SBATCH --time=04:00:00

set -euo pipefail

module load GCC/13.3.0
module load CMake/3.31.8-GCCcore-13.3.0
module load git/2.45.1-GCCcore-13.3.0
module load OpenBLAS/0.3.27-GCC-13.3.0

if ! command -v apptainer >/dev/null 2>&1 && ! command -v singularity >/dev/null 2>&1; then
  module load apptainer || module load singularity || true
fi
module list || true

RESULTS_DIR="${RESULTS_DIR:-results/runs/x86_${SLURM_JOB_ID:-manual}}"
mkdir -p "${RESULTS_DIR}"

X86_CONTAINER="${X86_CONTAINER:-$(pwd)/containers/container-llama-x86.sif}"
LOCAL_LLAMA_COMPLETION="${LOCAL_LLAMA_COMPLETION:-$(pwd)/external/llama.cpp/build/bin/llama-completion}"

if [[ -f "${X86_CONTAINER}" ]]; then
  BENCHMARK_RUNTIME_ARGS=(--container "${X86_CONTAINER}")
elif [[ -x "${LOCAL_LLAMA_COMPLETION}" ]]; then
  BENCHMARK_RUNTIME_ARGS=(--container "${X86_CONTAINER}" --local-bin "${LOCAL_LLAMA_COMPLETION}")
else
  echo "No x86-compatible llama.cpp runtime found."
  echo "Expected either:"
  echo "  ${X86_CONTAINER}"
  echo "or:"
  echo "  ${LOCAL_LLAMA_COMPLETION}"
  echo
  echo "The ARM container at containers/container-llama.sif cannot run on normal-x86."
  exit 1
fi

python3 scripts/benchmark.py --node-label x86 --results-dir "${RESULTS_DIR}" "${BENCHMARK_RUNTIME_ARGS[@]}"
python3 scripts/analyze_results.py --input "${RESULTS_DIR}/raw/benchmark_results.csv" --output-dir "${RESULTS_DIR}"

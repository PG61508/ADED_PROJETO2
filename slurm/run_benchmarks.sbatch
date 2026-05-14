#!/usr/bin/env bash
#SBATCH --job-name=llamacpp-bench
#SBATCH --account=F202500010HPCVLABUMINHOa
#SBATCH --partition=normal-arm
#SBATCH --output=logs/bench_%j.out
#SBATCH --error=logs/bench_%j.err
#SBATCH --nodes=1
#SBATCH --exclude=cna[0001-0016]
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=46
#SBATCH --time=04:00:00

set -euo pipefail

if ! command -v apptainer >/dev/null 2>&1 && ! command -v singularity >/dev/null 2>&1; then
  module load apptainer || module load singularity || true
fi
module list || true

RESULTS_DIR="${RESULTS_DIR:-results/runs/arm_${SLURM_JOB_ID:-manual}}"
mkdir -p "${RESULTS_DIR}"

python3 scripts/benchmark.py --node-label arm --results-dir "${RESULTS_DIR}"
python3 scripts/analyze_results.py --input "${RESULTS_DIR}/raw/benchmark_results.csv" --output-dir "${RESULTS_DIR}"

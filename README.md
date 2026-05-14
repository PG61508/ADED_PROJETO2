# ADED Project 2 - Track A1

This repository contains the code, scripts, prompt dataset, benchmark results
and plots for Track A1 of the ADED Project 2. The selected inference engine is
`llama.cpp`, evaluated on Deucalion using CPU-only inference.

## Track

Track A1: single-engine deep dive.

Engine:

- `llama.cpp`

Main execution modes:

- ARM partition: Singularity container with `llama.cpp`
- x86 partition: native `llama.cpp` build compiled for x86

The same GGUF models, prompt dataset, benchmark script and experimental
parameters are used across both architectures.

## Repository Layout

```text
slurm/       SLURM job scripts for sanity checks, benchmark runs and x86 build
scripts/     setup, benchmark, analysis and post-processing scripts
prompts/     fixed prompt dataset in JSON format
models/      expected model directory; GGUF files are not committed
containers/  container definition and documentation; SIF images are not committed
results/     final raw and aggregated benchmark measurements
plots/       final plots used in the report
logs/        log directory placeholder; SLURM logs are not committed
```

## Deliverables Mapping

### SLURM Job Scripts

```text
slurm/sanity_llama_cpp.sbatch
slurm/run_benchmarks.sbatch
slurm/run_benchmarks_x86.sbatch
slurm/build_llama_x86.sbatch
```

`sanity_llama_cpp.sbatch` validates that the container, models and `llama.cpp`
binary work correctly. `run_benchmarks.sbatch` runs the ARM benchmark campaign.
`run_benchmarks_x86.sbatch` runs the x86 benchmark campaign. `build_llama_x86.sbatch`
builds the native x86 `llama.cpp` binary when the ARM container cannot be used.

### Benchmarking and Measurement Scripts

```text
scripts/benchmark.py
scripts/analyze_results.py
```

`benchmark.py` executes the experiment matrix, records TTFT, TPOT, throughput,
peak memory, generated output and raw measurements. It uses one warm-up run per
configuration and discards that run from the final CSV/JSON results.

`analyze_results.py` reads the raw benchmark CSV and produces aggregated summary
tables with mean and standard deviation per configuration.

### Post-processing Scripts

```text
scripts/plot_results_svg.py
scripts/performance_model.py
```

`plot_results_svg.py` generates the required plots from the final benchmark
summaries and raw measurements.

`performance_model.py` computes a simple memory-bandwidth-based TPOT model and
generates the predicted-vs-observed TPOT data used in the performance model
section.

### Build and Installation Scripts

```text
scripts/download_models.sh
scripts/build_llama_container.sh
scripts/install_llama_cpp.sh
```

`download_models.sh` downloads the expected GGUF models. `build_llama_container.sh`
documents the container build workflow. `install_llama_cpp.sh` builds a native
`llama.cpp` copy, used especially for the x86 execution path.

### Prompt Dataset

```text
prompts/prompts.json
```

The prompt dataset contains the mandatory standard prompts and additional short,
medium and long prompts. It is fixed across all experiments.

### Results and Plots

Final benchmark runs:

```text
results/runs/arm_1268003/
results/runs/x86_1268004/
```

Each run directory contains:

```text
summary_results.csv
raw/benchmark_results.csv
raw/outputs.jsonl
```

The final performance model table is:

```text
results/processed/performance_model.csv
```

Final plots are stored in:

```text
plots/
```

The generated plots include:

- throughput vs. thread count
- throughput vs. concurrency
- throughput vs. quantisation level
- memory vs. quantisation level
- TTFT vs. prompt length
- model throughput comparison
- predicted vs. observed TPOT

## Required Models

The following GGUF files are expected in `models/`:

```text
Meta-Llama-3.1-8B-Instruct-Q2_K.gguf
Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf
Meta-Llama-3.1-8B-Instruct-Q5_K_M.gguf
Meta-Llama-3.1-8B-Instruct-Q8_0.gguf
SmolLM2-360M-Instruct-Q4_K_M.gguf
tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf
```

The model files are not committed because of their size. The expected filenames
are documented in `models/README.md`.

## Reproducing the Experiments

1. Clone the repository on Deucalion.
2. Place the required GGUF files in `models/`.
3. Place the ARM Singularity image in `containers/container-llama.sif`, or use
   the documented container/build instructions.
4. For x86 experiments, build the native `llama.cpp` binary with:

```bash
sbatch slurm/build_llama_x86.sbatch
```

5. Run the ARM benchmark:

```bash
sbatch slurm/run_benchmarks.sbatch
```

6. Run the x86 benchmark:

```bash
sbatch slurm/run_benchmarks_x86.sbatch
```

7. Regenerate summaries and plots if needed:

```bash
python3 scripts/analyze_results.py results/runs/arm_1268003/raw/benchmark_results.csv results/runs/arm_1268003/summary_results.csv
python3 scripts/analyze_results.py results/runs/x86_1268004/raw/benchmark_results.csv results/runs/x86_1268004/summary_results.csv
python3 scripts/plot_results_svg.py
python3 scripts/performance_model.py
```

## Metrics

The benchmark records:

- TTFT approximation: `llama.cpp` prompt evaluation time
- TPOT: time per generated output token
- Throughput: generated tokens per second
- Peak memory
- Generated output for each measured run
- CPU and memory samples through `/proc`-based resource monitoring

For CLI execution with `llama-completion`, TTFT is interpreted as the local
compute-side prefill time. It does not include HTTP, network or streaming
latency.

## Notes on ARM vs x86

The supplied `container-llama.sif` image is ARM-specific and cannot be executed
directly on x86 nodes. Therefore, ARM uses the Singularity container, while x86
uses a native `llama.cpp` build. The comparison keeps the models, prompts,
benchmark script and parameters fixed, but the execution environment is not
identical and should be interpreted accordingly.

## Files Not Included

The following files are intentionally excluded from the repository:

```text
models/*.gguf
containers/*.sif
external/
logs/*.out
logs/*.err
scripts/__pycache__/
```

These files are either too large, generated locally, or specific to one
execution environment.

import subprocess
import json
import re
import csv
import os
import sys
import time
import argparse
import shutil
import socket
import platform
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONTAINER = ROOT / "containers" / "container-llama.sif"
DEFAULT_LOCAL_BIN = ROOT / "external" / "llama.cpp" / "build" / "bin" / "llama-completion"
LLAMA_BIN_IN_CONTAINER = "/opt/llama.cpp/build/bin/llama-completion"

BASELINE_MODEL = "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf"
QUANT_MODELS = [
    "Meta-Llama-3.1-8B-Instruct-Q2_K.gguf",
    BASELINE_MODEL,
    "Meta-Llama-3.1-8B-Instruct-Q5_K_M.gguf",
    "Meta-Llama-3.1-8B-Instruct-Q8_0.gguf",
]
# Modelos para a comparação geral (Baseline)
ADDITIONAL_MODELS = [
    "tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf",
    "SmolLM2-360M-Instruct-Q4_K_M.gguf"
]
REPORT_METRICS = ("ttft_ms", "tpot_ms", "throughput_tokens_s", "peak_mem_mb", "returncode")


def safe_label(value):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value)).strip("_")

def load_prompts(path):
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    prompts = {}
    for group in data.values():
        for item in group:
            prompts[item["id"]] = item
    return prompts


def find_runtime():
    for runtime in ("apptainer", "singularity"):
        found = shutil.which(runtime)
        if found:
            return found
    return None


def build_llama_command(args, model_name, threads, prompt, n_predict, ctx_size):
    model_path = ROOT / "models" / model_name
    if not model_path.exists():
        raise FileNotFoundError(f"Missing model: {model_path}")

    llama_args = [
        "--model", str(model_path),
        "--threads", str(threads),
        "--ctx-size", str(ctx_size),
        "--n-predict", str(n_predict),
        "--temp", str(args.temperature),
        "--seed", str(args.seed),
        "--prompt", prompt,
    ]

    if args.container and args.container.exists():
        runtime = find_runtime()
        if not runtime:
            raise RuntimeError("Expected apptainer or singularity in PATH")
        llama_args[1] = f"/workspace/models/{model_name}"
        command = [
            runtime,
            "exec",
            "--bind",
            f"{ROOT}:/workspace",
            str(args.container),
            LLAMA_BIN_IN_CONTAINER,
            *llama_args,
        ]
    else:
        if not args.local_bin.exists():
            raise FileNotFoundError(
                f"No container found at {args.container} and no local binary at {args.local_bin}"
            )
        command = [str(args.local_bin), *llama_args]

    if args.time_binary:
        return [args.time_binary, "-v", *command]
    return command


def parse_llama_metrics(stderr, stdout, elapsed_s):
    prompt_eval = re.search(
        r"prompt eval time\s*=\s*([0-9.]+)\s*ms\s*/\s*([0-9]+)\s*tokens",
        stderr,
    )
    eval_time = re.search(
        r"eval time\s*=\s*([0-9.]+)\s*ms\s*/\s*([0-9]+)\s*runs",
        stderr,
    )
    max_rss = re.search(r"Maximum resident set size \(kbytes\):\s*([0-9]+)", stderr)

    prompt_time_ms = float(prompt_eval.group(1)) if prompt_eval else None
    prompt_tokens = int(prompt_eval.group(2)) if prompt_eval else None
    decode_total_ms = float(eval_time.group(1)) if eval_time else None
    output_tokens = int(eval_time.group(2)) if eval_time else None
    peak_mem_mb = int(max_rss.group(1)) / 1024 if max_rss else None

    tpot_ms = None
    throughput_tokens_s = None
    if decode_total_ms is not None and output_tokens:
        tpot_ms = decode_total_ms / output_tokens
        throughput_tokens_s = output_tokens / (decode_total_ms / 1000)

    return {
        "ttft_ms": prompt_time_ms,
        "tpot_ms": tpot_ms,
        "output_tokens": output_tokens,
        "throughput_tokens_s": throughput_tokens_s,
        "peak_mem_mb": peak_mem_mb,
    }


def read_cpu_times():
    with open("/proc/stat", encoding="utf-8") as f:
        parts = f.readline().split()[1:]
    values = [int(part) for part in parts]
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    total = sum(values)
    return total, idle


def read_memory_mb():
    values = {}
    with open("/proc/meminfo", encoding="utf-8") as f:
        for line in f:
            key, value = line.split(":", 1)
            values[key] = int(value.split()[0])
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", values.get("MemFree", 0))
    used = total - available
    return total / 1024, used / 1024, available / 1024


class ResourceMonitor:
    def __init__(self, path, interval_s):
        self.path = path
        self.interval_s = interval_s
        self.stop_event = threading.Event()
        self.thread = None

    def __enter__(self):
        if not self.path:
            return self
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, exc_type, exc, tb):
        if self.thread:
            self.stop_event.set()
            self.thread.join(timeout=max(1.0, self.interval_s * 2))

    def _run(self):
        previous_total = None
        previous_idle = None
        with self.path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp_s", "cpu_util_percent", "mem_used_mb", "mem_available_mb"])
            start = time.time()
            while not self.stop_event.is_set():
                try:
                    total, idle = read_cpu_times()
                    _, used_mb, available_mb = read_memory_mb()
                    cpu_util = ""
                    if previous_total is not None:
                        total_delta = total - previous_total
                        idle_delta = idle - previous_idle
                        if total_delta > 0:
                            cpu_util = 100.0 * (1.0 - idle_delta / total_delta)
                    previous_total, previous_idle = total, idle
                    writer.writerow([f"{time.time() - start:.3f}", cpu_util, f"{used_mb:.2f}", f"{available_mb:.2f}"])
                    f.flush()
                except Exception as exc:
                    writer.writerow([f"{time.time() - start:.3f}", "", "", f"monitor_error: {exc}"])
                    f.flush()
                self.stop_event.wait(self.interval_s)


def run_llama_once(args, model_name, threads, prompt, n_predict, ctx_size, monitor_path=None):
    command = build_llama_command(args, model_name, threads, prompt, n_predict, ctx_size)
    env = os.environ.copy()
    env["OMP_NUM_THREADS"] = str(threads)
    env["OPENBLAS_NUM_THREADS"] = str(threads)

    start = time.perf_counter()
    with ResourceMonitor(monitor_path, args.monitor_interval):
        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            universal_newlines=True,
            env=env,
            cwd=str(ROOT),
        )
    elapsed_s = time.perf_counter() - start
    metrics = parse_llama_metrics(result.stderr, result.stdout, elapsed_s)
    metrics["returncode"] = result.returncode
    return metrics, result.stdout, result.stderr, command


def node_metadata(args):
    return {
        "node_arch": args.node_label or platform.machine(),
        "hostname": socket.gethostname(),
        "slurm_partition": os.environ.get("SLURM_JOB_PARTITION", ""),
        "slurm_job_id": os.environ.get("SLURM_JOB_ID", ""),
    }


def run_concurrent_batch(args, run):
    start = time.perf_counter()
    results = []
    with ThreadPoolExecutor(max_workers=run["concurrency"]) as executor:
        monitor_dir = args.results_dir / "resource_monitoring"
        futures = {
            executor.submit(
                run_llama_once,
                args,
                run["model"],
                run["threads"],
                run["prompt"],
                run["n_predict"],
                run["ctx_size"],
                None if args.no_resource_monitor else monitor_dir / (
                    f"{safe_label(run['experiment_type'])}"
                    f"_prompt-{safe_label(run['prompt_id'])}"
                    f"_model-{safe_label(Path(run['model']).stem)}"
                    f"_threads-{run['threads']}"
                    f"_conc-{run['concurrency']}"
                    f"_trial-{run['trial']}"
                    f"_req-{request_id}.csv"
                ),
            ): request_id
            for request_id in range(1, run["concurrency"] + 1)
        }
        for future in as_completed(futures):
            request_id = futures[future]
            try:
                metrics, stdout, stderr, command = future.result()
            except Exception as exc:
                metrics = {"returncode": -1}
                stdout = ""
                stderr = str(exc)
                command = []
            results.append((request_id, metrics, stdout, stderr, command))

    batch_elapsed_s = time.perf_counter() - start
    aggregate_tokens = sum(item[1].get("output_tokens") or 0 for item in results)
    aggregate_throughput_tokens_s = aggregate_tokens / batch_elapsed_s if batch_elapsed_s > 0 else None
    return sorted(results), aggregate_throughput_tokens_s


def experiment_matrix(args, prompts):
    base_threads = args.threads_default
    matrix = []

    for prompt_id in prompts:
        matrix.append(("baseline", BASELINE_MODEL, base_threads, prompt_id, args.n_predict, args.ctx_size, 1))

    for model in QUANT_MODELS:
        matrix.append(("quantization", model, base_threads, "short_cap", args.n_predict, args.ctx_size, 1))

    for model in [BASELINE_MODEL] + ADDITIONAL_MODELS:
        matrix.append(("model_comparison", model, base_threads, "short_cap", args.n_predict, args.ctx_size, 1))

    for threads in args.thread_counts:
        matrix.append(("threading", BASELINE_MODEL, threads, "short_cap", args.n_predict, args.ctx_size, 1))

    for concurrency in args.concurrency_levels:
        request_threads = max(1, base_threads // concurrency)
        matrix.append(("concurrent_requests", BASELINE_MODEL, request_threads, "short_cap", args.n_predict, args.ctx_size, concurrency))

    matrix.append(("node_architecture", BASELINE_MODEL, base_threads, "short_cap", args.n_predict, args.ctx_size, 1))

    if args.quick:
        matrix = matrix[:4]

    for experiment_type, model, threads, prompt_id, n_predict, ctx_size, concurrency in matrix:
        prompt = prompts[prompt_id]
        for warmup in range(1, args.warmup_runs + 1):
            yield {
                "experiment_type": experiment_type,
                "model": model,
                "threads": threads,
                "prompt_id": prompt_id,
                "prompt_category": prompt["category"],
                "prompt": prompt["prompt"],
                "n_predict": n_predict,
                "ctx_size": ctx_size,
                "concurrency": concurrency,
                "trial": 0,
                "warmup": True,
                "warmup_id": warmup,
            }
        for trial in range(1, args.trials + 1):
            yield {
                "experiment_type": experiment_type,
                "model": model,
                "threads": threads,
                "prompt_id": prompt_id,
                "prompt_category": prompt["category"],
                "prompt": prompt["prompt"],
                "n_predict": n_predict,
                "ctx_size": ctx_size,
                "concurrency": concurrency,
                "trial": trial,
                "warmup": False,
                "warmup_id": "",
            }


def run_cli():
    parser = argparse.ArgumentParser(description="Run Track A1 llama.cpp benchmarks")
    parser.add_argument("--container", type=Path, default=DEFAULT_CONTAINER)
    parser.add_argument("--local-bin", type=Path, default=DEFAULT_LOCAL_BIN)
    parser.add_argument("--prompts", type=Path, default=ROOT / "prompts" / "prompts.json")
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--threads-default", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", "46")))
    parser.add_argument("--thread-counts", type=int, nargs="+", default=[1, 4, 8, 16, 32, 46])
    parser.add_argument("--concurrency-levels", type=int, nargs="+", default=[1, 2, 4, 8])
    parser.add_argument("--n-predict", type=int, default=128)
    parser.add_argument("--ctx-size", type=int, default=2048)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--node-label", default="", help="Optional label such as arm or x86 for architecture comparisons")
    parser.add_argument("--time-binary", default="/usr/bin/time")
    parser.add_argument("--warmup-runs", type=int, default=1, help="Warm-up runs per configuration; discarded from CSV/JSON results")
    parser.add_argument("--monitor-interval", type=float, default=1.0, help="Resource monitor sampling interval in seconds")
    parser.add_argument("--no-resource-monitor", action="store_true", help="Disable /proc CPU and memory sampling")
    parser.add_argument("--quick", action="store_true", help="Run a tiny smoke-test subset")
    args = parser.parse_args()

    if args.time_binary and not Path(args.time_binary).exists():
        args.time_binary = None

    prompts = load_prompts(args.prompts)
    args.results_dir.mkdir(parents=True, exist_ok=True)

    raw_dir = args.results_dir / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)

    raw_csv = raw_dir / "benchmark_results.csv"
    raw_jsonl = raw_dir / "outputs.jsonl"
    summary_csv = args.results_dir / "summary_results.csv"

    fieldnames = [
        "experiment_type", "model", "threads", "concurrency", "request_id",
        "prompt_id", "prompt_category", "n_predict", "ctx_size", "trial",
        "node_arch", "hostname", "slurm_partition", "slurm_job_id",
        "ttft_ms", "tpot_ms", "throughput_tokens_s", "peak_mem_mb",
        "returncode",
    ]
    node_info = node_metadata(args)

    with raw_csv.open("w", newline="", encoding="utf-8") as csv_file, raw_jsonl.open("w", encoding="utf-8") as jsonl_file:
        writer = csv.DictWriter(csv_file, fieldnames=fieldnames)
        writer.writeheader()
        failures = 0

        for run in experiment_matrix(args, prompts):
            label = (
                f"{run['experiment_type']} | {run['model']} | "
                f"threads={run['threads']} | prompt={run['prompt_id']} | "
                f"concurrency={run['concurrency']} | n_predict={run['n_predict']} | "
                f"trial={run['trial']}"
            )
            if run.get("warmup"):
                print(f"Warm-up {run['warmup_id']} {label}", flush=True)
            else:
                print(f"Running {label}", flush=True)

            batch_results, aggregate_throughput_tokens_s = run_concurrent_batch(args, run)
            if run.get("warmup"):
                continue

            for request_id, metrics, stdout, stderr, command in batch_results:
                if run["experiment_type"] == "concurrent_requests":
                    metrics["throughput_tokens_s"] = aggregate_throughput_tokens_s
                report_metrics = {key: metrics.get(key) for key in REPORT_METRICS}
                row = {
                    "experiment_type": run["experiment_type"],
                    "model": run["model"],
                    "threads": run["threads"],
                    "concurrency": run["concurrency"],
                    "request_id": request_id,
                    "prompt_id": run["prompt_id"],
                    "prompt_category": run["prompt_category"],
                    "n_predict": run["n_predict"],
                    "ctx_size": run["ctx_size"],
                    "trial": run["trial"],
                    **node_info,
                    **report_metrics,
                }
                writer.writerow(row)
                jsonl_file.write(
                    json.dumps(
                        {
                            **{k: v for k, v in run.items() if k != "prompt"},
                            **node_info,
                            "request_id": request_id,
                            "prompt": run["prompt"],
                            "metrics": report_metrics,
                            "generated_output": stdout,
                            "stderr_tail": stderr[-4000:],
                            "command": command,
                        },
                        ensure_ascii=True,
                    )
                    + "\n"
                )

                if metrics.get("returncode") not in (0, None):
                    failures += 1
                    print(f"WARNING: non-zero return code for {label} request={request_id}", flush=True)

            csv_file.flush()
            jsonl_file.flush()

    print(f"Wrote {raw_csv}")
    print(f"Wrote {raw_jsonl}")

    # Geração opcional do summary_results.csv. O script analyze_results.py faz a
    # agregação principal; este bloco só cria um resumo simples se pandas existir.
    try:
        import pandas as pd
        df = pd.read_csv(raw_csv)
        # Calcula a média por experiência e modelo
        summary = df.groupby(["experiment_type", "model", "threads", "concurrency"]).agg({
            "ttft_ms": "mean",
            "tpot_ms": "mean",
            "throughput_tokens_s": "mean",
            "peak_mem_mb": "mean"
        }).reset_index()
        summary.to_csv(summary_csv, index=False)
        print(f"Wrote {summary_csv}")
    except ImportError:
        # Se não houver pandas, apenas copia o CSV raw para o summary sem a coluna de output
        shutil.copyfile(raw_csv, summary_csv)

    if failures:
        print(f"ERROR: {failures} benchmark requests failed; inspect {raw_jsonl}", flush=True)
        sys.exit(1)


if __name__ == "__main__":
    run_cli()

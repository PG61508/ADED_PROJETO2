#!/usr/bin/env python3
"""Aggregate benchmark CSV rows and generate report-ready tables/plots."""

import argparse
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
METRICS = ["ttft_ms", "tpot_ms", "throughput_tokens_s", "peak_mem_mb"]


def as_float(value):
    if value in (None, ""):
        return None
    try:
        return float(value)
    except ValueError:
        return None


def mean_std(values):
    clean = [v for v in values if v is not None and not math.isnan(v)]
    if not clean:
        return None, None
    mean = statistics.mean(clean)
    std = statistics.stdev(clean) if len(clean) > 1 else 0.0
    return mean, std


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_summary(rows, output_path):
    groups = defaultdict(list)
    for row in rows:
        key = (
            row["experiment_type"],
            row["model"],
            row["threads"],
            row.get("concurrency", "1"),
            row.get("node_arch", ""),
            row["prompt_id"],
            row["n_predict"],
            row["ctx_size"],
        )
        groups[key].append(row)

    fieldnames = [
        "experiment_type",
        "model",
        "threads",
        "concurrency",
        "node_arch",
        "prompt_id",
        "n_predict",
        "ctx_size",
        "rows",
    ]
    for metric in METRICS:
        fieldnames.extend([f"{metric}_mean", f"{metric}_std"])

    with output_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for key, group_rows in sorted(groups.items()):
            output = {
                "experiment_type": key[0],
                "model": key[1],
                "threads": key[2],
                "concurrency": key[3],
                "node_arch": key[4],
                "prompt_id": key[5],
                "n_predict": key[6],
                "ctx_size": key[7],
                "rows": len(group_rows),
            }
            for metric in METRICS:
                mean, std = mean_std([as_float(row.get(metric)) for row in group_rows])
                output[f"{metric}_mean"] = f"{mean:.4f}" if mean is not None else ""
                output[f"{metric}_std"] = f"{std:.4f}" if std is not None else ""
            writer.writerow(output)


def plot_if_available(rows, output_dir):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib not installed; skipped plots")
        return

    summary = defaultdict(list)
    for row in rows:
        if row.get("returncode") not in ("0", "", None):
            continue
        summary[row["experiment_type"]].append(row)

    plot_specs = [
        ("threading", "threads", "throughput_tokens_s", "throughput_vs_threads.png", "Throughput vs. threads"),
        ("concurrent_requests", "concurrency", "throughput_tokens_s", "throughput_vs_concurrency.png", "Throughput vs. concurrent requests"),
        ("quantization", "model", "peak_mem_mb", "memory_vs_quantization.png", "Peak memory vs. quantisation"),
        ("node_architecture", "node_arch", "throughput_tokens_s", "throughput_vs_architecture.png", "Throughput vs. node architecture"),
    ]

    for experiment, x_col, y_col, filename, title in plot_specs:
        rows_for_plot = summary.get(experiment, [])
        if not rows_for_plot:
            continue
        grouped = defaultdict(list)
        for row in rows_for_plot:
            grouped[row[x_col]].append(as_float(row.get(y_col)))

        labels = list(grouped)
        means = [mean_std(grouped[label])[0] for label in labels]
        if any(value is None for value in means):
            continue

        plt.figure(figsize=(8, 4.5))
        plt.bar(labels, means)
        plt.title(title)
        plt.ylabel(y_col)
        plt.xlabel(x_col)
        plt.xticks(rotation=25, ha="right")
        plt.tight_layout()
        out = output_dir / filename
        plt.savefig(out, dpi=160)
        plt.close()
        print(f"Wrote {out}")


def main():
    parser = argparse.ArgumentParser(description="Aggregate Track A1 benchmark results")
    parser.add_argument("--input", type=Path, default=ROOT / "results" / "raw" / "benchmark_results.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    args = parser.parse_args()

    args.output_dir.mkdir(parents=True, exist_ok=True)
    rows = read_rows(args.input)
    summary_path = args.output_dir / "summary_results.csv"
    write_summary(rows, summary_path)
    print(f"Wrote {summary_path}")
    plot_if_available(rows, args.output_dir)


if __name__ == "__main__":
    main()

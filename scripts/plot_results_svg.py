#!/usr/bin/env python3
"""Create dependency-free SVG plots from benchmark summary CSV files."""

import argparse
import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARM_SUMMARY = ROOT / "results" / "runs" / "arm_1268003" / "summary_results.csv"
X86_SUMMARY = ROOT / "results" / "runs" / "x86_1268004" / "summary_results.csv"
ARM_RAW = ROOT / "results" / "runs" / "arm_1268003" / "raw" / "benchmark_results.csv"
X86_RAW = ROOT / "results" / "runs" / "x86_1268004" / "raw" / "benchmark_results.csv"


def read_summary(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def as_float(row, key):
    value = row.get(key, "")
    return float(value) if value not in ("", None) else None


def mean(values):
    clean = [v for v in values if v is not None]
    return sum(clean) / len(clean) if clean else None


def short_model(name):
    return (
        name.replace("Meta-Llama-3.1-8B-Instruct-", "Llama 8B ")
        .replace("tinyllama-1.1b-chat-v1.0.", "TinyLlama ")
        .replace("SmolLM2-360M-Instruct-", "SmolLM2 ")
        .replace(".gguf", "")
    )


def svg_header(width, height):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        "<style>",
        "text{font-family:Arial,Helvetica,sans-serif;font-size:12px;fill:#222}",
        ".title{font-size:18px;font-weight:700}",
        ".axis{stroke:#222;stroke-width:1}",
        ".grid{stroke:#ddd;stroke-width:1}",
        ".arm{fill:#2563eb;stroke:#2563eb}",
        ".x86{fill:#dc2626;stroke:#dc2626}",
        ".line{fill:none;stroke-width:2.5}",
        "</style>",
    ]


def save_svg(path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def nice_max(values):
    maximum = max(values) if values else 1.0
    if maximum <= 0:
        return 1.0
    return maximum * 1.12


def draw_axes(lines, x0, y0, width, height, ymax, ylabel):
    lines.append(f'<line class="axis" x1="{x0}" y1="{y0}" x2="{x0 + width}" y2="{y0}"/>')
    lines.append(f'<line class="axis" x1="{x0}" y1="{y0}" x2="{x0}" y2="{y0 - height}"/>')
    for i in range(5):
        value = ymax * i / 4
        y = y0 - height * i / 4
        lines.append(f'<line class="grid" x1="{x0}" y1="{y}" x2="{x0 + width}" y2="{y}"/>')
        lines.append(f'<text x="{x0 - 8}" y="{y + 4}" text-anchor="end">{value:.1f}</text>')
    lines.append(
        f'<text x="{x0 - 45}" y="{y0 - height / 2}" text-anchor="middle" '
        f'transform="rotate(-90 {x0 - 45} {y0 - height / 2})">{ylabel}</text>'
    )


def grouped_bar_chart(path, title, labels, arm_values, x86_values, ylabel):
    width, height = 980, 520
    x0, y0 = 90, 430
    chart_w, chart_h = 830, 330
    ymax = nice_max([v for v in arm_values + x86_values if v is not None])
    lines = svg_header(width, height)
    lines.append(f'<text class="title" x="{width/2}" y="32" text-anchor="middle">{title}</text>')
    draw_axes(lines, x0, y0, chart_w, chart_h, ymax, ylabel)
    group_w = chart_w / len(labels)
    bar_w = min(34, group_w * 0.28)
    for i, label in enumerate(labels):
        cx = x0 + group_w * (i + 0.5)
        for value, cls, offset in ((arm_values[i], "arm", -bar_w / 1.8), (x86_values[i], "x86", bar_w / 1.8)):
            if value is None:
                continue
            bar_h = chart_h * value / ymax
            x = cx + offset - bar_w / 2
            y = y0 - bar_h
            lines.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{bar_w}" height="{bar_h}"/>')
            lines.append(f'<text x="{x + bar_w/2}" y="{y - 5}" text-anchor="middle">{value:.1f}</text>')
        lines.append(
            f'<text x="{cx}" y="{y0 + 22}" text-anchor="end" transform="rotate(-25 {cx} {y0 + 22})">{label}</text>'
        )
    lines.append('<rect class="arm" x="760" y="55" width="14" height="14"/><text x="780" y="67">ARM</text>')
    lines.append('<rect class="x86" x="830" y="55" width="14" height="14"/><text x="850" y="67">x86</text>')
    lines.append("</svg>")
    save_svg(path, lines)


def line_chart(path, title, x_values, arm_values, x86_values, ylabel, xlabel):
    width, height = 900, 500
    x0, y0 = 90, 410
    chart_w, chart_h = 740, 320
    ymax = nice_max([v for v in arm_values + x86_values if v is not None])
    lines = svg_header(width, height)
    lines.append(f'<text class="title" x="{width/2}" y="32" text-anchor="middle">{title}</text>')
    draw_axes(lines, x0, y0, chart_w, chart_h, ymax, ylabel)

    xmin, xmax = min(x_values), max(x_values)
    span = xmax - xmin if xmax != xmin else 1

    def points(values):
        pts = []
        for xval, yval in zip(x_values, values):
            if yval is None:
                continue
            x = x0 + chart_w * (xval - xmin) / span
            y = y0 - chart_h * yval / ymax
            pts.append((x, y, yval))
        return pts

    for pts, cls in ((points(arm_values), "arm"), (points(x86_values), "x86")):
        if not pts:
            continue
        lines.append(
            f'<polyline class="line {cls}" points="'
            + " ".join(f"{x:.1f},{y:.1f}" for x, y, _ in pts)
            + '"/>'
        )
        for x, y, value in pts:
            lines.append(f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="4"/>')
            lines.append(f'<text x="{x:.1f}" y="{y - 8:.1f}" text-anchor="middle">{value:.1f}</text>')

    for xval in x_values:
        x = x0 + chart_w * (xval - xmin) / span
        lines.append(f'<text x="{x:.1f}" y="{y0 + 22}" text-anchor="middle">{xval}</text>')
    lines.append(f'<text x="{x0 + chart_w/2}" y="{height - 25}" text-anchor="middle">{xlabel}</text>')
    lines.append('<rect class="arm" x="700" y="55" width="14" height="14"/><text x="720" y="67">ARM</text>')
    lines.append('<rect class="x86" x="770" y="55" width="14" height="14"/><text x="790" y="67">x86</text>')
    lines.append("</svg>")
    save_svg(path, lines)


def row_lookup(rows, experiment, metric, key_field, key_value):
    for row in rows:
        if row["experiment_type"] == experiment and row[key_field] == str(key_value):
            return as_float(row, metric)
    return None


def baseline_category_means(rows, metric):
    categories = ["short", "medium", "long"]
    output = []
    for category in categories:
        values = [
            as_float(row, metric)
            for row in rows
            if row.get("experiment_type") == "baseline"
            and row.get("prompt_category") == category
            and row.get("returncode") in ("0", "0\r", 0)
        ]
        output.append(mean(values))
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--arm", type=Path, default=ARM_SUMMARY)
    parser.add_argument("--x86", type=Path, default=X86_SUMMARY)
    parser.add_argument("--arm-raw", type=Path, default=ARM_RAW)
    parser.add_argument("--x86-raw", type=Path, default=X86_RAW)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "plots")
    args = parser.parse_args()

    arm = read_summary(args.arm)
    x86 = read_summary(args.x86)
    arm_raw = read_summary(args.arm_raw) if args.arm_raw.exists() else []
    x86_raw = read_summary(args.x86_raw) if args.x86_raw.exists() else []
    out = args.output_dir

    quant_models = [
        "Meta-Llama-3.1-8B-Instruct-Q2_K.gguf",
        "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf",
        "Meta-Llama-3.1-8B-Instruct-Q5_K_M.gguf",
        "Meta-Llama-3.1-8B-Instruct-Q8_0.gguf",
    ]
    labels = [short_model(m).replace("Llama 8B ", "") for m in quant_models]
    grouped_bar_chart(
        out / "quantization_throughput.svg",
        "Throughput por quantizacao",
        labels,
        [row_lookup(arm, "quantization", "throughput_tokens_s_mean", "model", m) for m in quant_models],
        [row_lookup(x86, "quantization", "throughput_tokens_s_mean", "model", m) for m in quant_models],
        "tokens/s",
    )
    grouped_bar_chart(
        out / "quantization_memory.svg",
        "Memoria por quantizacao",
        labels,
        [row_lookup(arm, "quantization", "peak_mem_mb_mean", "model", m) for m in quant_models],
        [row_lookup(x86, "quantization", "peak_mem_mb_mean", "model", m) for m in quant_models],
        "MB",
    )

    thread_counts = [1, 4, 8, 16, 32, 46]
    line_chart(
        out / "throughput_vs_threads.svg",
        "Throughput vs threads",
        thread_counts,
        [row_lookup(arm, "threading", "throughput_tokens_s_mean", "threads", t) for t in thread_counts],
        [row_lookup(x86, "threading", "throughput_tokens_s_mean", "threads", t) for t in thread_counts],
        "tokens/s",
        "threads",
    )
    line_chart(
        out / "tpot_vs_threads.svg",
        "TPOT vs threads",
        thread_counts,
        [row_lookup(arm, "threading", "tpot_ms_mean", "threads", t) for t in thread_counts],
        [row_lookup(x86, "threading", "tpot_ms_mean", "threads", t) for t in thread_counts],
        "ms/token",
        "threads",
    )

    conc = [1, 2, 4, 8]
    line_chart(
        out / "throughput_vs_concurrency.svg",
        "Throughput vs concorrencia",
        conc,
        [row_lookup(arm, "concurrent_requests", "throughput_tokens_s_mean", "concurrency", c) for c in conc],
        [row_lookup(x86, "concurrent_requests", "throughput_tokens_s_mean", "concurrency", c) for c in conc],
        "tokens/s",
        "pedidos concorrentes",
    )

    model_names = [
        "Meta-Llama-3.1-8B-Instruct-Q4_K_M.gguf",
        "tinyllama-1.1b-chat-v1.0.Q4_K_M.gguf",
        "SmolLM2-360M-Instruct-Q4_K_M.gguf",
    ]
    grouped_bar_chart(
        out / "model_comparison_throughput.svg",
        "Throughput por modelo",
        [short_model(m) for m in model_names],
        [row_lookup(arm, "model_comparison", "throughput_tokens_s_mean", "model", m) for m in model_names],
        [row_lookup(x86, "model_comparison", "throughput_tokens_s_mean", "model", m) for m in model_names],
        "tokens/s",
    )

    arm_prompt_ttft = baseline_category_means(arm_raw, "ttft_ms")
    x86_prompt_ttft = baseline_category_means(x86_raw, "ttft_ms")
    if any(value is not None for value in arm_prompt_ttft + x86_prompt_ttft):
        grouped_bar_chart(
            out / "ttft_vs_prompt_length.svg",
            "TTFT vs comprimento do prompt",
            ["short", "medium", "long"],
            arm_prompt_ttft,
            x86_prompt_ttft,
            "ms",
        )

    print(f"Wrote SVG plots to {out}")


if __name__ == "__main__":
    main()

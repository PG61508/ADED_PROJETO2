#!/usr/bin/env python3
"""Compute a simple memory-bandwidth TPOT model and plot observed vs predicted."""

import argparse
import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ARM = ROOT / "results" / "runs" / "arm_1268003" / "summary_results.csv"
DEFAULT_X86 = ROOT / "results" / "runs" / "x86_1268004" / "summary_results.csv"


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def model_label(model):
    return (
        model.replace("Meta-Llama-3.1-8B-Instruct-", "Llama 8B ")
        .replace("tinyllama-1.1b-chat-v1.0.", "TinyLlama ")
        .replace("SmolLM2-360M-Instruct-", "SmolLM2 ")
        .replace(".gguf", "")
    )


def as_float(value):
    return float(value) if value not in ("", None) else None


def build_table(summary_path, arch, bandwidth_gbps):
    rows = []
    for row in read_rows(summary_path):
        if row["experiment_type"] != "quantization":
            continue
        if row["concurrency"] != "1" or row["threads"] != "46":
            continue
        model_path = ROOT / "models" / row["model"]
        if not model_path.exists():
            continue
        model_bytes = model_path.stat().st_size
        observed_tpot_ms = as_float(row["tpot_ms_mean"])
        predicted_tpot_ms = 1000.0 * model_bytes / (bandwidth_gbps * 1_000_000_000)
        rows.append(
            {
                "node_arch": arch,
                "model": row["model"],
                "model_label": model_label(row["model"]),
                "model_size_gb": model_bytes / 1_000_000_000,
                "bandwidth_gbps": bandwidth_gbps,
                "predicted_tpot_ms": predicted_tpot_ms,
                "observed_tpot_ms": observed_tpot_ms,
                "observed_over_predicted": observed_tpot_ms / predicted_tpot_ms if predicted_tpot_ms else None,
            }
        )
    return rows


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "node_arch",
        "model",
        "model_label",
        "model_size_gb",
        "bandwidth_gbps",
        "predicted_tpot_ms",
        "observed_tpot_ms",
        "observed_over_predicted",
    ]
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    key: f"{value:.6f}" if isinstance(value, float) else value
                    for key, value in row.items()
                }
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
        ".ideal{stroke:#555;stroke-width:2;stroke-dasharray:6 5}",
        "</style>",
    ]


def write_plot(path, rows):
    width, height = 850, 620
    x0, y0 = 95, 500
    chart_w, chart_h = 650, 380
    max_value = max(
        max(row["predicted_tpot_ms"], row["observed_tpot_ms"])
        for row in rows
        if row["observed_tpot_ms"] is not None
    ) * 1.15

    def xscale(value):
        return x0 + chart_w * value / max_value

    def yscale(value):
        return y0 - chart_h * value / max_value

    lines = svg_header(width, height)
    lines.append(f'<text class="title" x="{width/2}" y="34" text-anchor="middle">TPOT previsto vs observado</text>')
    lines.append(f'<line class="axis" x1="{x0}" y1="{y0}" x2="{x0 + chart_w}" y2="{y0}"/>')
    lines.append(f'<line class="axis" x1="{x0}" y1="{y0}" x2="{x0}" y2="{y0 - chart_h}"/>')
    for i in range(6):
        value = max_value * i / 5
        x = xscale(value)
        y = yscale(value)
        lines.append(f'<line class="grid" x1="{x0}" y1="{y}" x2="{x0 + chart_w}" y2="{y}"/>')
        lines.append(f'<line class="grid" x1="{x}" y1="{y0}" x2="{x}" y2="{y0 - chart_h}"/>')
        lines.append(f'<text x="{x0 - 8}" y="{y + 4}" text-anchor="end">{value:.0f}</text>')
        lines.append(f'<text x="{x}" y="{y0 + 18}" text-anchor="middle">{value:.0f}</text>')

    lines.append(f'<line class="ideal" x1="{x0}" y1="{y0}" x2="{x0 + chart_w}" y2="{y0 - chart_h}"/>')
    lines.append(f'<text x="{x0 + chart_w - 20}" y="{y0 - chart_h + 18}" text-anchor="end">observado = previsto</text>')

    offsets = {"arm": -9, "x86": 9}
    for row in rows:
        observed = row["observed_tpot_ms"]
        if observed is None:
            continue
        predicted = row["predicted_tpot_ms"]
        cls = row["node_arch"]
        x = xscale(predicted)
        y = yscale(observed)
        lines.append(f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="5"/>')
        lines.append(
            f'<text x="{x + 8:.1f}" y="{y + offsets.get(cls, 0):.1f}">'
            f'{row["model_label"]} {cls}</text>'
        )

    lines.append(f'<text x="{x0 + chart_w / 2}" y="{height - 34}" text-anchor="middle">TPOT previsto (ms/token)</text>')
    lines.append(
        f'<text x="30" y="{y0 - chart_h / 2}" text-anchor="middle" '
        f'transform="rotate(-90 30 {y0 - chart_h / 2})">TPOT observado (ms/token)</text>'
    )
    lines.append('<circle class="arm" cx="635" cy="58" r="5"/><text x="650" y="62">ARM</text>')
    lines.append('<circle class="x86" cx="705" cy="58" r="5"/><text x="720" y="62">x86</text>')
    lines.append("</svg>")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Build memory-bandwidth TPOT performance model")
    parser.add_argument("--arm-summary", type=Path, default=DEFAULT_ARM)
    parser.add_argument("--x86-summary", type=Path, default=DEFAULT_X86)
    parser.add_argument("--arm-bandwidth-gbps", type=float, default=200.0)
    parser.add_argument("--x86-bandwidth-gbps", type=float, default=150.0)
    parser.add_argument("--output-csv", type=Path, default=ROOT / "results" / "processed" / "performance_model.csv")
    parser.add_argument("--output-plot", type=Path, default=ROOT / "plots" / "predicted_vs_observed_tpot.svg")
    args = parser.parse_args()

    rows = []
    rows.extend(build_table(args.arm_summary, "arm", args.arm_bandwidth_gbps))
    rows.extend(build_table(args.x86_summary, "x86", args.x86_bandwidth_gbps))
    write_csv(args.output_csv, rows)
    write_plot(args.output_plot, rows)
    print(f"Wrote {args.output_csv}")
    print(f"Wrote {args.output_plot}")
    print("Bandwidth assumptions are configurable; replace them with measured STREAM values if available.")


if __name__ == "__main__":
    main()

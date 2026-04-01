#!/usr/bin/env python3

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.benchmark_analysis import build_report, find_touchstone_files  # noqa: E402
from utils.benchmark_labeling import CSV_FIELDNAMES  # noqa: E402
from utils.data_processing import AnalysisSettings  # noqa: E402


def load_rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def normalize_row(row):
    normalized = {field: (row.get(field, "") or "").strip() for field in CSV_FIELDNAMES}
    return normalized


def freeze_reference_rows(rows, allowed_statuses=("adjudicated",)):
    allowed = {status.strip().lower() for status in allowed_statuses}
    frozen = []
    for row in rows:
        normalized = normalize_row(row)
        status = normalized.get("review_status", "").lower()
        if normalized.get("review_status") and status not in allowed:
            continue
        frozen.append(normalized)
    frozen.sort(key=lambda row: (row["file"], row["analysis_type"], float(row["freq_mhz"] or 0.0), row["mode_label"]))
    return frozen


def write_reference_dataset(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def write_per_file_csv(path, rows):
    fieldnames = ["file", "predicted", "references", "matched", "false_positives", "false_negatives"]
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def build_manifest(source_rows, frozen_rows, source_path, reference_path, report):
    statuses = Counter((row.get("review_status") or "").strip().lower() for row in source_rows)
    analyses = Counter(row["analysis_type"] for row in frozen_rows)
    labelers = sorted({row["labeler"] for row in frozen_rows if row.get("labeler")})
    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_csv": str(source_path.resolve().relative_to(REPO_ROOT)),
        "reference_dataset": str(reference_path.resolve().relative_to(REPO_ROOT)),
        "source_rows": len(source_rows),
        "frozen_rows": len(frozen_rows),
        "review_status_counts": dict(statuses),
        "analysis_type_counts": dict(analyses),
        "labelers": labelers,
        "single_labeler_only": len(labelers) <= 1,
        "corpus_size": report["corpus_size"],
        "settings": report["settings"],
    }


def metric_line(label, value):
    if value is None:
        return f"- {label}: n/a"
    if isinstance(value, float):
        return f"- {label}: {value:.2f}"
    return f"- {label}: {value}"


def build_summary_markdown(manifest, report):
    lines = [
        "# Benchmark Release Summary",
        "",
        f"- Source CSV: `{manifest['source_csv']}`",
        f"- Frozen reference dataset: `{manifest['reference_dataset']}`",
        f"- Generated at: `{manifest['generated_at_utc']}`",
        f"- Source rows: `{manifest['source_rows']}`",
        f"- Frozen rows: `{manifest['frozen_rows']}`",
        f"- Corpus size: `{manifest['corpus_size']}` files",
        f"- Labelers: `{', '.join(manifest['labelers']) if manifest['labelers'] else 'n/a'}`",
        f"- Single labeler only: `{'yes' if manifest['single_labeler_only'] else 'no'}`",
        "",
    ]

    for analysis_type in ("reflection", "transmission"):
        run_data = report["runs"][analysis_type]
        lines.extend(
            [
                f"## {analysis_type.title()} Timing",
                "",
                metric_line("Cold total (s)", run_data["cold"]["total_sec"]),
                metric_line("Cold mean (s/file)", run_data["cold"]["mean_sec"]),
                metric_line("Warm total (s)", run_data["warm"]["total_sec"]),
                metric_line("Warm mean (s/file)", run_data["warm"]["mean_sec"]),
                metric_line("Mean detected modes", run_data["cold"]["mean_modes"]),
                metric_line("Valid detected modes", run_data["cold"]["valid_modes"]),
                "",
            ]
        )

        evaluation = report.get("evaluation", {}).get(analysis_type)
        if evaluation:
            summary = evaluation["summary"]
            lines.extend(
                [
                    f"## {analysis_type.title()} Evaluation",
                    "",
                    metric_line("True positives", summary["true_positives"]),
                    metric_line("False positives", summary["false_positives"]),
                    metric_line("False negatives", summary["false_negatives"]),
                    metric_line("Precision (%)", summary["precision_percent"]),
                    metric_line("Recall (%)", summary["recall_percent"]),
                    metric_line("F1 (%)", summary["f1_percent"]),
                    metric_line("Mean frequency error (%)", summary["mean_freq_error_percent"]),
                    metric_line("Median frequency error (%)", summary["median_freq_error_percent"]),
                    metric_line("Mean Q error (%)", summary["mean_q_error_percent"]),
                    metric_line("Median Q error (%)", summary["median_q_error_percent"]),
                    "",
                ]
            )

    lines.extend(
        [
            "## Manuscript Caveats",
            "",
            "- This frozen dataset only includes rows with `review_status=adjudicated`.",
            "- If the benchmark was produced by a single labeler, do not claim inter-rater agreement.",
            "- If the labels were created with SPARTA assistance, describe that honestly in the paper.",
            "",
        ]
    )
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description="Freeze a benchmark CSV and generate paper-ready benchmark artifacts.")
    parser.add_argument("--source", default="benchmark/annotated.csv", help="Source annotated CSV.")
    parser.add_argument("--corpus", default="files", help="Touchstone corpus directory.")
    parser.add_argument("--output-dir", default="benchmark", help="Directory for frozen benchmark artifacts.")
    parser.add_argument("--repeat", type=int, default=1, help="Number of timed passes.")
    parser.add_argument("--freq-tolerance-mhz", type=float, default=0.5, help="Matching tolerance for evaluation.")
    args = parser.parse_args()

    source_path = (REPO_ROOT / args.source).resolve()
    output_dir = (REPO_ROOT / args.output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    source_rows = load_rows(source_path)
    frozen_rows = freeze_reference_rows(source_rows)
    reference_path = output_dir / "reference_dataset.csv"
    write_reference_dataset(reference_path, frozen_rows)

    files = find_touchstone_files(REPO_ROOT / args.corpus)
    report = build_report(
        files,
        repeat=max(1, args.repeat),
        settings=AnalysisSettings(),
        references_path=str(reference_path),
        freq_tolerance_mhz=max(0.0, args.freq_tolerance_mhz),
    )

    manifest = build_manifest(source_rows, frozen_rows, source_path, reference_path, report)
    manifest_path = output_dir / "reference_dataset_manifest.json"
    report_path = output_dir / "benchmark_results.json"
    summary_path = output_dir / "benchmark_results.md"

    with open(manifest_path, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)

    with open(report_path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)

    with open(summary_path, "w", encoding="utf-8") as handle:
        handle.write(build_summary_markdown(manifest, report))

    for analysis_type in ("reflection", "transmission"):
        evaluation = report.get("evaluation", {}).get(analysis_type)
        if evaluation:
            write_per_file_csv(output_dir / f"{analysis_type}_per_file_results.csv", evaluation["per_file"])

    print(f"Wrote {reference_path.relative_to(REPO_ROOT)}")
    print(f"Wrote {manifest_path.relative_to(REPO_ROOT)}")
    print(f"Wrote {report_path.relative_to(REPO_ROOT)}")
    print(f"Wrote {summary_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3

import argparse
import csv
import json
import math
import random
import statistics
import sys
import time
from collections import Counter
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from utils.analysis_cache import clear_analysis_cache  # noqa: E402
from utils.data_processing import AnalysisSettings, analyze_touchstone_bytes  # noqa: E402


def find_touchstone_files(corpus):
    suffixes = {".s1p", ".s2p", ".s3p", ".s4p"}
    return sorted(path for path in Path(corpus).rglob("*") if path.is_file() and path.suffix.lower() in suffixes)


def summarize_rows(rows):
    elapsed = [row["elapsed_sec"] for row in rows]
    return {
        "files": len(rows),
        "total_sec": float(sum(elapsed)),
        "mean_sec": float(statistics.mean(elapsed)) if rows else 0.0,
        "median_sec": float(statistics.median(elapsed)) if rows else 0.0,
        "max_sec": float(max(elapsed)) if rows else 0.0,
        "mean_modes": float(statistics.mean(row["modes"] for row in rows)) if rows else 0.0,
        "valid_modes": int(sum(row["valid_modes"] for row in rows)),
    }


def safe_percent(numerator, denominator):
    if denominator <= 0:
        return None
    return float(numerator) / float(denominator) * 100.0


def wilson_interval(successes, total, z=1.959963984540054):
    if total <= 0:
        return None
    proportion = successes / total
    denominator = 1.0 + (z * z) / total
    center = (proportion + (z * z) / (2.0 * total)) / denominator
    margin = (
        z
        * math.sqrt((proportion * (1.0 - proportion) + (z * z) / (4.0 * total)) / total)
        / denominator
    )
    low = max(0.0, center - margin)
    high = min(1.0, center + margin)
    return [low * 100.0, high * 100.0]


def bootstrap_mean_interval(values, samples=2000, seed=12345):
    if not values:
        return None
    if len(values) == 1:
        value = float(values[0])
        return [value, value]

    rng = random.Random(seed)
    sample_count = max(100, int(samples))
    bootstrap_means = []
    population_size = len(values)

    for _ in range(sample_count):
        draw = [values[rng.randrange(population_size)] for _ in range(population_size)]
        bootstrap_means.append(float(statistics.mean(draw)))

    bootstrap_means.sort()
    low_index = max(0, math.floor(0.025 * (sample_count - 1)))
    high_index = min(sample_count - 1, math.ceil(0.975 * (sample_count - 1)))
    return [bootstrap_means[low_index], bootstrap_means[high_index]]


def summarize_error_distribution(values, bootstrap_samples=2000):
    if not values:
        return {
            "count": 0,
            "mean_percent": None,
            "median_percent": None,
            "mean_ci95_percent": None,
        }
    return {
        "count": len(values),
        "mean_percent": float(statistics.mean(values)),
        "median_percent": float(statistics.median(values)),
        "mean_ci95_percent": bootstrap_mean_interval(values, samples=bootstrap_samples),
    }


def run_pass(files, analysis_type, settings, use_cache):
    rows = []
    for path in files:
        resolved_path = path.resolve()
        raw_bytes = path.read_bytes()
        started_at = time.perf_counter()
        result = analyze_touchstone_bytes(
            raw_bytes,
            analysis_type=analysis_type,
            settings=settings,
            source_name=path.name,
            use_cache=use_cache,
        )
        elapsed_sec = time.perf_counter() - started_at
        q_methods = sorted({mode["q_method"] for mode in result.get("modes", []) if mode.get("q_method")})
        rows.append(
            {
                "file": str(resolved_path.relative_to(REPO_ROOT)),
                "analysis_type": analysis_type,
                "points": int(len(result["freq_hz"])),
                "elapsed_sec": float(elapsed_sec),
                "modes": int(len(result.get("modes", []))),
                "valid_modes": int(sum(1 for mode in result.get("modes", []) if mode.get("is_valid", True))),
                "warnings": list(result.get("warnings", [])),
                "q_methods": q_methods,
            }
        )
    return rows


def load_references(reference_path, allowed_review_statuses=("adjudicated",)):
    grouped = {}
    with open(reference_path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for row in reader:
            review_status = (row.get("review_status") or "").strip().lower()
            if allowed_review_statuses is not None and "review_status" in row:
                allowed = {status.strip().lower() for status in allowed_review_statuses}
                if review_status not in allowed:
                    continue
            key = (row["file"], row.get("analysis_type", "reflection"))
            grouped.setdefault(key, []).append(
                {
                    "freq_mhz": float(row["freq_mhz"]),
                    "q_loaded": float(row["q_loaded"]) if row.get("q_loaded") else None,
                }
            )
    return grouped


def resolve_reference_key(path, analysis_type, references, duplicate_basenames=None):
    relative_key = (str(path.resolve().relative_to(REPO_ROOT)), analysis_type)
    if relative_key in references:
        return relative_key

    basename = path.name
    basename_key = (basename, analysis_type)
    if basename_key not in references:
        return None

    duplicate_basenames = duplicate_basenames or set()
    if basename in duplicate_basenames:
        return None
    return basename_key


def evaluate_against_references(
    files,
    analysis_type,
    settings,
    references,
    freq_tolerance_mhz=0.5,
    bootstrap_samples=2000,
):
    results = []
    total_refs = 0
    matched_refs = 0
    total_predictions = 0
    freq_errors = []
    q_errors = []
    duplicate_basenames = {name for name, count in Counter(path.name for path in files).items() if count > 1}

    for path in files:
        key = resolve_reference_key(path, analysis_type, references, duplicate_basenames=duplicate_basenames)
        if key is None:
            continue
        reference_modes = references.get(key, [])
        if not reference_modes:
            continue

        total_refs += len(reference_modes)
        predicted = analyze_touchstone_bytes(
            path.read_bytes(),
            analysis_type=analysis_type,
            settings=settings,
            source_name=path.name,
            use_cache=True,
        )["modes"]
        total_predictions += len(predicted)
        unmatched_indices = set(range(len(predicted)))
        file_matches = 0

        for reference in reference_modes:
            best_index = None
            best_delta = None
            for index in list(unmatched_indices):
                delta = abs(predicted[index]["freq_mhz"] - reference["freq_mhz"])
                if best_delta is None or delta < best_delta:
                    best_delta = delta
                    best_index = index
            if best_index is None or best_delta is None or best_delta > freq_tolerance_mhz:
                continue

            unmatched_indices.remove(best_index)
            matched_refs += 1
            file_matches += 1
            prediction = predicted[best_index]
            freq_errors.append(abs(prediction["freq_mhz"] - reference["freq_mhz"]) / max(reference["freq_mhz"], 1e-9) * 100.0)
            if reference["q_loaded"] and prediction.get("q_loaded"):
                q_errors.append(abs(prediction["q_loaded"] - reference["q_loaded"]) / max(reference["q_loaded"], 1e-9) * 100.0)

        results.append(
            {
                "file": key[0],
                "predicted": len(predicted),
                "references": len(reference_modes),
                "matched": file_matches,
                "false_positives": len(predicted) - file_matches,
                "false_negatives": len(reference_modes) - file_matches,
            }
        )

    false_negatives = total_refs - matched_refs
    false_positives = total_predictions - matched_refs
    precision_percent = safe_percent(matched_refs, matched_refs + false_positives)
    recall_percent = safe_percent(matched_refs, matched_refs + false_negatives)
    if precision_percent is not None and recall_percent is not None and (precision_percent + recall_percent) > 0:
        f1_percent = 2.0 * precision_percent * recall_percent / (precision_percent + recall_percent)
    else:
        f1_percent = None
    freq_summary = summarize_error_distribution(freq_errors, bootstrap_samples=bootstrap_samples)
    q_summary = summarize_error_distribution(q_errors, bootstrap_samples=bootstrap_samples)

    summary = {
        "matching_tolerance_mhz": float(freq_tolerance_mhz),
        "files_with_references": len(results),
        "reference_modes": int(total_refs),
        "predicted_modes": int(total_predictions),
        "true_positives": int(matched_refs),
        "false_positives": int(false_positives),
        "false_negatives": int(false_negatives),
        "detection_rate_percent": recall_percent,
        "precision_percent": precision_percent,
        "precision_ci95_percent": wilson_interval(matched_refs, matched_refs + false_positives),
        "recall_percent": recall_percent,
        "recall_ci95_percent": wilson_interval(matched_refs, matched_refs + false_negatives),
        "f1_percent": f1_percent,
        "mean_freq_error_percent": freq_summary["mean_percent"],
        "median_freq_error_percent": freq_summary["median_percent"],
        "mean_freq_error_ci95_percent": freq_summary["mean_ci95_percent"],
        "mean_q_error_percent": q_summary["mean_percent"],
        "median_q_error_percent": q_summary["median_percent"],
        "mean_q_error_ci95_percent": q_summary["mean_ci95_percent"],
        "q_error_samples": q_summary["count"],
    }
    return {"per_file": results, "summary": summary}


def build_report(files, repeat, settings, references_path=None, freq_tolerance_mhz=0.5, bootstrap_samples=2000):
    report = {
        "corpus_size": len(files),
        "settings": settings.cache_payload(),
        "runs": {},
    }

    for analysis_type in ("reflection", "transmission"):
        cold_rows = []
        for _ in range(repeat):
            clear_analysis_cache()
            cold_rows.extend(run_pass(files, analysis_type, settings, use_cache=False))

        clear_analysis_cache()
        run_pass(files, analysis_type, settings, use_cache=True)
        warm_rows = []
        for _ in range(repeat):
            warm_rows.extend(run_pass(files, analysis_type, settings, use_cache=True))

        report["runs"][analysis_type] = {
            "cold": summarize_rows(cold_rows),
            "warm": summarize_rows(warm_rows),
            "samples": cold_rows[: min(10, len(cold_rows))],
        }

    if references_path:
        references = load_references(references_path)
        report["evaluation"] = {
            analysis_type: evaluate_against_references(
                files,
                analysis_type,
                settings,
                references,
                freq_tolerance_mhz=freq_tolerance_mhz,
                bootstrap_samples=bootstrap_samples,
            )
            for analysis_type in ("reflection", "transmission")
        }
    else:
        report["evaluation"] = None

    return report


def print_report(report):
    print(f"Corpus size: {report['corpus_size']} files")
    for analysis_type, data in report["runs"].items():
        cold = data["cold"]
        warm = data["warm"]
        print(f"\n[{analysis_type}]")
        print(f"  cold total:  {cold['total_sec']:.4f}s")
        print(f"  cold mean:   {cold['mean_sec']:.4f}s")
        print(f"  warm total:  {warm['total_sec']:.4f}s")
        print(f"  warm mean:   {warm['mean_sec']:.4f}s")
        print(f"  mean modes:  {cold['mean_modes']:.2f}")
        print(f"  valid modes: {cold['valid_modes']}")
    if report["evaluation"] is None:
        print("\nNo reference CSV supplied; accuracy metrics were not computed.")
    else:
        for analysis_type, evaluation in report["evaluation"].items():
            summary = evaluation["summary"]
            print(f"\n[{analysis_type} evaluation]")
            print(f"  matching tolerance: {summary['matching_tolerance_mhz']:.3f} MHz")
            print(
                f"  tp/fp/fn: {summary['true_positives']}/{summary['false_positives']}/{summary['false_negatives']}"
            )
            print(
                f"  precision: {summary['precision_percent']:.2f}%"
                if summary["precision_percent"] is not None
                else "  precision: n/a"
            )
            if summary["precision_ci95_percent"] is not None:
                print(
                    "  precision 95% CI: "
                    f"{summary['precision_ci95_percent'][0]:.2f}% to {summary['precision_ci95_percent'][1]:.2f}%"
                )
            print(
                f"  recall: {summary['recall_percent']:.2f}%"
                if summary["recall_percent"] is not None
                else "  recall: n/a"
            )
            if summary["recall_ci95_percent"] is not None:
                print(
                    "  recall 95% CI: "
                    f"{summary['recall_ci95_percent'][0]:.2f}% to {summary['recall_ci95_percent'][1]:.2f}%"
                )
            print(f"  f1: {summary['f1_percent']:.2f}%" if summary["f1_percent"] is not None else "  f1: n/a")
            print(
                f"  mean freq error: {summary['mean_freq_error_percent']:.2f}%"
                if summary["mean_freq_error_percent"] is not None
                else "  mean freq error: n/a"
            )
            print(
                f"  median freq error: {summary['median_freq_error_percent']:.2f}%"
                if summary["median_freq_error_percent"] is not None
                else "  median freq error: n/a"
            )
            if summary["mean_freq_error_ci95_percent"] is not None:
                print(
                    "  mean freq error 95% CI: "
                    f"{summary['mean_freq_error_ci95_percent'][0]:.2f}% to {summary['mean_freq_error_ci95_percent'][1]:.2f}%"
                )
            print(
                f"  mean q error: {summary['mean_q_error_percent']:.2f}%"
                if summary["mean_q_error_percent"] is not None
                else "  mean q error: n/a"
            )
            print(
                f"  median q error: {summary['median_q_error_percent']:.2f}%"
                if summary["median_q_error_percent"] is not None
                else "  median q error: n/a"
            )
            if summary["mean_q_error_ci95_percent"] is not None:
                print(
                    "  mean q error 95% CI: "
                    f"{summary['mean_q_error_ci95_percent'][0]:.2f}% to {summary['mean_q_error_ci95_percent'][1]:.2f}%"
                )


def main():
    parser = argparse.ArgumentParser(description="Benchmark SPARTA analysis performance on a Touchstone corpus.")
    parser.add_argument("--corpus", default="files", help="Directory containing Touchstone files.")
    parser.add_argument("--repeat", type=int, default=1, help="Number of cold and warm timed passes.")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of human-readable text.")
    parser.add_argument("--references", help="Optional CSV with columns: file,analysis_type,freq_mhz,q_loaded")
    parser.add_argument(
        "--freq-tolerance-mhz",
        type=float,
        default=0.5,
        help="Maximum absolute frequency difference used for one-to-one matching.",
    )
    parser.add_argument(
        "--bootstrap-samples",
        type=int,
        default=2000,
        help="Bootstrap sample count for mean error confidence intervals.",
    )
    args = parser.parse_args()

    files = find_touchstone_files(args.corpus)
    if not files:
        raise SystemExit(f"No Touchstone files found under {args.corpus}")

    report = build_report(
        files,
        repeat=max(1, args.repeat),
        settings=AnalysisSettings(),
        references_path=args.references,
        freq_tolerance_mhz=max(0.0, args.freq_tolerance_mhz),
        bootstrap_samples=max(100, args.bootstrap_samples),
    )
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print_report(report)


if __name__ == "__main__":
    main()

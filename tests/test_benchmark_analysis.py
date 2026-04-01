from pathlib import Path

from utils.data_processing import AnalysisSettings

import scripts.benchmark_analysis as benchmark_analysis
import scripts.prepare_benchmark_release as prepare_benchmark_release


def test_evaluate_against_references_reports_precision_recall_and_intervals(tmp_path, monkeypatch):
    file_a = tmp_path / "a.s2p"
    file_b = tmp_path / "b.s2p"
    file_a.write_text("dummy", encoding="utf-8")
    file_b.write_text("dummy", encoding="utf-8")

    monkeypatch.setattr(benchmark_analysis, "REPO_ROOT", tmp_path)

    def fake_analyze_touchstone_bytes(raw_bytes, analysis_type, settings, source_name, use_cache):
        if source_name == "a.s2p":
            return {
                "modes": [
                    {"freq_mhz": 100.1, "q_loaded": 105.0},
                    {"freq_mhz": 199.8, "q_loaded": 210.0},
                ]
            }
        return {
            "modes": [
                {"freq_mhz": 300.4, "q_loaded": 315.0},
                {"freq_mhz": 450.0, "q_loaded": None},
            ]
        }

    monkeypatch.setattr(benchmark_analysis, "analyze_touchstone_bytes", fake_analyze_touchstone_bytes)

    references = {
        ("a.s2p", "reflection"): [
            {"freq_mhz": 100.0, "q_loaded": 100.0},
            {"freq_mhz": 200.0, "q_loaded": 200.0},
        ],
        ("b.s2p", "reflection"): [
            {"freq_mhz": 300.0, "q_loaded": 300.0},
        ],
    }

    evaluation = benchmark_analysis.evaluate_against_references(
        [file_a, file_b],
        "reflection",
        AnalysisSettings(),
        references,
        freq_tolerance_mhz=0.5,
        bootstrap_samples=200,
    )
    summary = evaluation["summary"]

    assert summary["true_positives"] == 3
    assert summary["false_positives"] == 1
    assert summary["false_negatives"] == 0
    assert summary["precision_percent"] == 75.0
    assert summary["recall_percent"] == 100.0
    assert 85.0 < summary["f1_percent"] < 86.0
    assert summary["precision_ci95_percent"][0] <= summary["precision_percent"] <= summary["precision_ci95_percent"][1]
    assert summary["recall_ci95_percent"][0] <= summary["recall_percent"] <= summary["recall_ci95_percent"][1]
    assert summary["mean_freq_error_percent"] > 0
    assert summary["median_freq_error_percent"] > 0
    assert summary["mean_freq_error_ci95_percent"] is not None
    assert summary["mean_q_error_percent"] > 0
    assert summary["median_q_error_percent"] > 0
    assert summary["mean_q_error_ci95_percent"] is not None
    assert summary["q_error_samples"] == 3
    assert evaluation["per_file"][1]["matched"] == 1


def test_bootstrap_mean_interval_returns_fixed_bounds_for_single_value():
    interval = benchmark_analysis.bootstrap_mean_interval([5.0], samples=200)
    assert interval == [5.0, 5.0]


def test_load_references_keeps_only_adjudicated_rows(tmp_path):
    reference_path = tmp_path / "references.csv"
    reference_path.write_text(
        "\n".join(
            [
                "file,analysis_type,freq_mhz,q_loaded,review_status",
                "a.s2p,reflection,100.0,,adjudicated",
                "a.s2p,reflection,101.0,,rejected",
            ]
        ),
        encoding="utf-8",
    )

    references = benchmark_analysis.load_references(reference_path)

    assert len(references[("a.s2p", "reflection")]) == 1
    assert references[("a.s2p", "reflection")][0]["freq_mhz"] == 100.0


def test_resolve_reference_key_accepts_unique_basename_fallback(tmp_path, monkeypatch):
    nested = tmp_path / "files" / "batch_a"
    nested.mkdir(parents=True)
    touchstone_path = nested / "sample.s2p"
    touchstone_path.write_text("dummy", encoding="utf-8")

    monkeypatch.setattr(benchmark_analysis, "REPO_ROOT", tmp_path)

    key = benchmark_analysis.resolve_reference_key(
        touchstone_path,
        "reflection",
        {("sample.s2p", "reflection"): [{"freq_mhz": 100.0, "q_loaded": None}]},
        duplicate_basenames=set(),
    )

    assert key == ("sample.s2p", "reflection")


def test_freeze_reference_rows_keeps_only_adjudicated_and_sorts():
    rows = [
        {
            "file": "b.s2p",
            "analysis_type": "reflection",
            "freq_mhz": "200.0",
            "q_loaded": "",
            "mode_label": "mode_2",
            "is_valid": "true",
            "labeler": "expert",
            "review_status": "rejected",
            "notes": "",
        },
        {
            "file": "a.s2p",
            "analysis_type": "reflection",
            "freq_mhz": "100.0",
            "q_loaded": "",
            "mode_label": "mode_1",
            "is_valid": "true",
            "labeler": "expert",
            "review_status": "adjudicated",
            "notes": "",
        },
        {
            "file": "a.s2p",
            "analysis_type": "reflection",
            "freq_mhz": "90.0",
            "q_loaded": "",
            "mode_label": "mode_0",
            "is_valid": "true",
            "labeler": "expert",
            "review_status": "adjudicated",
            "notes": "",
        },
    ]

    frozen = prepare_benchmark_release.freeze_reference_rows(rows)

    assert len(frozen) == 2
    assert [row["freq_mhz"] for row in frozen] == ["90.0", "100.0"]

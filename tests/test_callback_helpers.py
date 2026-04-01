import base64
from pathlib import Path

import callbacks
from utils.analysis_cache import clear_analysis_cache
from utils.data_processing import analyze_reflection, analyze_transmission


REPO_ROOT = Path(__file__).resolve().parents[1]
S11_SAMPLE = REPO_ROOT / "files/01042025/S11-LOOP3.S2P"
TX_SAMPLE = REPO_ROOT / "files/01042025/S12-LOOP3AND0_QL.S2P"


def to_upload(path):
    return "data:application/octet-stream;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def test_mode_detail_helper_reads_from_cache_without_reanalysis(monkeypatch):
    clear_analysis_cache()
    result = analyze_reflection(to_upload(S11_SAMPLE), filename=S11_SAMPLE.name, use_cache=True)

    def fail_reanalysis(*args, **kwargs):
        raise AssertionError("mode detail helper should not re-run analyze_reflection")

    monkeypatch.setattr(callbacks, "analyze_reflection", fail_reanalysis)
    details, style = callbacks.build_reflection_mode_details(0, result["cache_key"])
    assert details is not None
    assert style == {"display": "block"}


def test_transmission_mode_detail_helper_reads_from_cache_without_reanalysis(monkeypatch):
    clear_analysis_cache()
    result = analyze_transmission(to_upload(TX_SAMPLE), filename=TX_SAMPLE.name, use_cache=True)

    def fail_reanalysis(*args, **kwargs):
        raise AssertionError("mode detail helper should not re-run analyze_transmission")

    monkeypatch.setattr(callbacks, "analyze_transmission", fail_reanalysis)
    details, style = callbacks.build_transmission_mode_details(0, result["cache_key"])
    assert details is not None
    assert style == {"display": "block"}


def test_settings_propagate_into_reflection_analysis_helper():
    clear_analysis_cache()
    default_outputs = callbacks.build_reflection_analysis_view(to_upload(S11_SAMPLE), S11_SAMPLE.name, {"s11_threshold": 40})
    strict_outputs = callbacks.build_reflection_analysis_view(to_upload(S11_SAMPLE), S11_SAMPLE.name, {"s11_threshold": 800})
    assert len(default_outputs[6]) >= len(strict_outputs[6])
    assert default_outputs[-1] != strict_outputs[-1]


def test_comparison_helper_analyzes_each_upload_once(monkeypatch):
    clear_analysis_cache()
    call_count = {"count": 0}
    real_analyze_reflection = callbacks.analyze_reflection

    def counted_analyze_reflection(*args, **kwargs):
        call_count["count"] += 1
        return real_analyze_reflection(*args, **kwargs)

    monkeypatch.setattr(callbacks, "analyze_reflection", counted_analyze_reflection)
    outputs = callbacks.build_comparison_view(
        to_upload(S11_SAMPLE),
        to_upload(S11_SAMPLE),
        S11_SAMPLE.name,
        S11_SAMPLE.name,
        {"s11_threshold": 40},
    )
    assert call_count["count"] == 2
    assert outputs[-1]["left"]
    assert outputs[-1]["right"]

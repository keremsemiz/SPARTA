import base64
from pathlib import Path

import numpy as np

from utils.analysis_cache import clear_analysis_cache
from utils.data_processing import (
    AnalysisSettings,
    _vectorized_impedance,
    analyze_reflection,
    analyze_touchstone_bytes,
    analyze_transmission,
    build_cache_key,
)


REPO_ROOT = Path(__file__).resolve().parents[1]
S11_SAMPLE = REPO_ROOT / "files/01042025/S11-LOOP3.S2P"
TX_SAMPLE = REPO_ROOT / "files/01042025/S12-LOOP3AND0_QL.S2P"


def to_upload(path):
    return "data:application/octet-stream;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def test_reflection_analysis_uses_in_memory_loader_without_temp_files():
    clear_analysis_cache()
    before = {path.name for path in REPO_ROOT.glob("temp_*")}
    result = analyze_reflection(to_upload(S11_SAMPLE), filename=S11_SAMPLE.name, use_cache=False)
    after = {path.name for path in REPO_ROOT.glob("temp_*")}
    assert result["analysis_type"] == "reflection"
    assert before == after


def test_z0_resolution_prefers_user_override_then_touchstone():
    raw_bytes = S11_SAMPLE.read_bytes()
    auto_result = analyze_touchstone_bytes(raw_bytes, "reflection", settings=AnalysisSettings(z0="auto"), use_cache=False)
    override_result = analyze_touchstone_bytes(raw_bytes, "reflection", settings=AnalysisSettings(z0=75), use_cache=False)
    assert auto_result["z0_ohm"] == 50.0
    assert auto_result["z0_source"] == "touchstone"
    assert override_result["z0_ohm"] == 75.0
    assert override_result["z0_source"] == "user_override"


def test_vectorized_impedance_matches_closed_form_away_from_singularity():
    s11 = np.array([0.1 + 0.2j, -0.4 + 0.1j, 0.8 - 0.1j], dtype=complex)
    expected = 50.0 * (1.0 + s11) / (1.0 - s11)
    actual, high_reflection_count = _vectorized_impedance(s11, 50.0)
    assert high_reflection_count == 0
    np.testing.assert_allclose(actual, expected, rtol=1e-10, atol=1e-10)


def test_reflection_detection_finds_expected_sample_modes():
    clear_analysis_cache()
    result = analyze_reflection(to_upload(S11_SAMPLE), filename=S11_SAMPLE.name, use_cache=False)
    frequencies = [mode["freq_mhz"] for mode in result["modes"]]
    assert len(frequencies) >= 2
    assert any(abs(freq - 755.05) < 0.5 for freq in frequencies)
    assert any(abs(freq - 772.71) < 0.5 for freq in frequencies)


def test_transmission_analysis_returns_q_estimates():
    clear_analysis_cache()
    result = analyze_transmission(to_upload(TX_SAMPLE), filename=TX_SAMPLE.name, use_cache=False)
    q_modes = [mode for mode in result["modes"] if mode["q_loaded"] is not None]
    assert q_modes
    assert all(mode["q_loaded"] > 0 for mode in q_modes)
    assert {mode["q_method"] for mode in q_modes}.issubset({"3dB_interpolation", "nearest_points", "phase_slope"})
    assert {mode["q_confidence"] for mode in q_modes}.issubset({"high", "medium", "low"})


def test_cache_key_changes_when_settings_change():
    raw_bytes = S11_SAMPLE.read_bytes()
    settings_a = AnalysisSettings(s11_threshold=40)
    settings_b = AnalysisSettings(s11_threshold=80)
    assert build_cache_key(raw_bytes, "reflection", settings_a) == build_cache_key(raw_bytes, "reflection", settings_a)
    assert build_cache_key(raw_bytes, "reflection", settings_a) != build_cache_key(raw_bytes, "reflection", settings_b)

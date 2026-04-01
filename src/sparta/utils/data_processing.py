import base64
import hashlib
import json
import logging
import os
import tempfile
import time
from dataclasses import asdict, dataclass
from io import StringIO

MPL_CACHE_DIR = os.path.join(tempfile.gettempdir(), "sparta-mpl")
os.makedirs(MPL_CACHE_DIR, exist_ok=True)
os.environ["MPLCONFIGDIR"] = MPL_CACHE_DIR

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks
from skrf.io.touchstone import Touchstone

from .analysis_cache import get_cached_analysis, set_cached_analysis

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class AnalysisSettings:
    s11_threshold: float = 40.0
    s11_separation: float = 0.02
    s11_smoothing: float = 2.0
    s21_threshold: float = 20.0
    s21_separation: float = 0.02
    s11_s22_threshold: float = 0.5
    z0: object = "auto"
    reflection_max_modes: int = 3
    transmission_max_modes: int = 20

    @classmethod
    def from_mapping(cls, value=None):
        if isinstance(value, cls):
            return value
        if value is None:
            return cls()
        allowed = {field.name for field in cls.__dataclass_fields__.values()}
        data = {key: value[key] for key in value if key in allowed}
        return cls(**data)

    def cache_payload(self):
        payload = asdict(self)
        # Normalize numerics so cache keys are stable across int/float UI values.
        for key, value in list(payload.items()):
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                payload[key] = float(value)
        return payload


class NamedStringIO(StringIO):
    def __init__(self, text, name):
        super().__init__(text)
        self.name = name


def safe_db(values, floor_db=-300.0):
    magnitude = np.maximum(np.abs(values), 10 ** (floor_db / 20.0))
    return 20.0 * np.log10(magnitude)


def decode_upload(contents):
    if not contents:
        raise ValueError("No file contents provided")
    if "," not in contents:
        raise ValueError("Upload payload is not a valid data URL")
    _, content_string = contents.split(",", 1)
    return base64.b64decode(content_string)


def calculate_group_delay(freq_hz, s_parameter):
    phase = np.unwrap(np.angle(s_parameter))
    return -np.gradient(phase, freq_hz) / (2.0 * np.pi)


def interpolate_crossing(x1, x2, y1, y2, y_target):
    if y1 == y2:
        return (x1 + x2) / 2.0
    return x1 + ((y_target - y1) / (y2 - y1)) * (x2 - x1)


def detect_baseline_level(freq_hz, s_db, method="percentile"):
    if method == "percentile":
        baseline_level = np.percentile(s_db, 90)
    elif method == "median_high":
        threshold = np.percentile(s_db, 75)
        baseline_level = np.median(s_db[s_db >= threshold])
    elif method == "mean_high":
        threshold = np.percentile(s_db, 80)
        baseline_level = np.mean(s_db[s_db >= threshold])
    else:
        raise ValueError(f"Unknown baseline detection method: {method}")
    idx = int(np.argmin(np.abs(s_db - baseline_level)))
    return float(baseline_level), float(freq_hz[idx])


def detect_transmission_baseline(freq_hz, s21_db, method="percentile"):
    if method == "percentile":
        baseline_level = np.percentile(s21_db, 10)
    elif method == "median_low":
        threshold = np.percentile(s21_db, 25)
        baseline_level = np.median(s21_db[s21_db <= threshold])
    elif method == "mean_low":
        threshold = np.percentile(s21_db, 20)
        baseline_level = np.mean(s21_db[s21_db <= threshold])
    else:
        raise ValueError(f"Unknown baseline detection method: {method}")
    idx = int(np.argmin(np.abs(s21_db - baseline_level)))
    return float(baseline_level), float(freq_hz[idx])


def build_cache_key(file_bytes, analysis_type, settings):
    payload = {
        "analysis_type": analysis_type,
        "settings": AnalysisSettings.from_mapping(settings).cache_payload(),
    }
    digest = hashlib.sha256()
    digest.update(file_bytes)
    digest.update(json.dumps(payload, sort_keys=True).encode("utf-8"))
    return digest.hexdigest()


def _clone_cached_result(result):
    cloned = dict(result)
    timings = dict(result.get("timings", {}))
    timings["cache_hit"] = True
    cloned["timings"] = timings
    return cloned


def _normalize_z0(candidate):
    if candidate is None:
        return None
    value = np.asarray(candidate)
    if value.size == 0:
        return None
    scalar = np.real(value.flat[0])
    try:
        return float(scalar)
    except (TypeError, ValueError):
        return None


def _resolve_touchstone_z0(touchstone):
    for attr in ("reference", "resistance"):
        if hasattr(touchstone, attr):
            z0 = _normalize_z0(getattr(touchstone, attr))
            if z0 is not None and np.isfinite(z0):
                return z0
    return None


def _resolve_z0(settings, touchstone_z0):
    if settings.z0 != "auto":
        return float(settings.z0), "user_override"
    if touchstone_z0 is not None:
        return float(touchstone_z0), "touchstone"
    return 50.0, "default_50"


def _median_frequency_step(freq_hz):
    if len(freq_hz) < 2:
        return 1.0
    diffs = np.diff(freq_hz)
    positive = diffs[diffs > 0]
    if len(positive) == 0:
        return 1.0
    return float(np.median(positive))


def _distance_points(freq_hz, min_separation_mhz):
    step_hz = _median_frequency_step(freq_hz)
    separation_hz = max(float(min_separation_mhz), 0.0) * 1e6
    if separation_hz <= 0:
        return 1
    return max(1, int(round(separation_hz / step_hz)))


def _relative_change_percent(delta_db, baseline_level):
    denominator = max(abs(float(baseline_level)), 1.0)
    return float(delta_db / denominator * 100.0)


def _extract_candidates(
    freq_hz,
    trace_db,
    *,
    mode,
    baseline_level,
    min_separation_mhz,
    max_modes,
    smoothing_sigma=0.0,
):
    working = np.asarray(trace_db, dtype=float)
    if smoothing_sigma > 0:
        working = gaussian_filter1d(working, sigma=smoothing_sigma)

    prominence = max(0.5, float(np.ptp(working)) * 0.05)
    distance = _distance_points(freq_hz, min_separation_mhz)
    signal = -working if mode == "dip" else working

    indices, props = find_peaks(signal, distance=distance, prominence=prominence, width=1)
    if len(indices) == 0 and prominence > 0.5:
        indices, props = find_peaks(signal, distance=distance, prominence=0.5, width=1)

    candidates = []
    for position, index in enumerate(indices):
        prominence_db = float(props["prominences"][position]) if "prominences" in props else 0.0
        width_points = float(props["widths"][position]) if "widths" in props else 1.0
        value_db = float(trace_db[index])
        baseline_delta_db = float(baseline_level - value_db if mode == "dip" else value_db - baseline_level)
        candidates.append(
            {
                "index": int(index),
                "value_db": value_db,
                "prominence_db": prominence_db,
                "width_points": width_points,
                "baseline_delta_db": baseline_delta_db,
                "relative_change_percent": _relative_change_percent(baseline_delta_db, baseline_level),
                "score": prominence_db + baseline_delta_db,
            }
        )

    candidates.sort(key=lambda item: item["score"], reverse=True)
    if max_modes is not None:
        candidates = candidates[: int(max_modes)]
    candidates.sort(key=lambda item: item["index"])
    return candidates


def find_resonances(
    freq,
    s11_db,
    max_modes=3,
    min_separation_mhz=0.02,
    min_depth_db=2.0,
    smoothing_sigma=2.0,
):
    baseline_level, _ = detect_baseline_level(freq, s11_db, method="percentile")
    candidates = _extract_candidates(
        freq,
        s11_db,
        mode="dip",
        baseline_level=baseline_level,
        min_separation_mhz=min_separation_mhz,
        max_modes=max_modes,
        smoothing_sigma=smoothing_sigma,
    )
    return np.array(
        [candidate["index"] for candidate in candidates if candidate["baseline_delta_db"] >= min_depth_db],
        dtype=int,
    )


def find_transmission_peaks(freq, s21_db, max_modes=20, min_separation_mhz=0.02):
    baseline_level, _ = detect_transmission_baseline(freq, s21_db, method="percentile")
    candidates = _extract_candidates(
        freq,
        s21_db,
        mode="peak",
        baseline_level=baseline_level,
        min_separation_mhz=min_separation_mhz,
        max_modes=max_modes,
        smoothing_sigma=0.0,
    )
    return np.array([candidate["index"] for candidate in candidates], dtype=int)


def _vectorized_impedance(s11, z0, high_reflection_threshold=0.95):
    epsilon = 1e-10
    denom = 1.0 - s11
    high_reflection_mask = np.abs(s11) > high_reflection_threshold
    tiny_mask = np.abs(denom) < epsilon
    regularize_mask = high_reflection_mask | tiny_mask
    real_sign = np.sign(np.real(denom))
    real_sign[real_sign == 0] = 1.0
    safe_denom = np.where(regularize_mask, denom + epsilon * real_sign, denom)

    z = z0 * (1.0 + s11) / safe_denom
    tiny_mask = np.abs(denom) < epsilon
    angle = np.angle(s11)
    z = np.where(tiny_mask & (np.abs(angle) < np.pi / 2.0), 10000.0 + 0j, z)
    z = np.where(tiny_mask & (np.abs(angle) >= np.pi / 2.0), 0.01 + 0j, z)

    high_reflection_count = int(np.count_nonzero(np.abs(s11) > high_reflection_threshold))
    return z.astype(complex), high_reflection_count


def calculate_q_factor_from_s21(freq_hz, s21_db, s21_complex, mode_index, width_points=None):
    mode_index = int(mode_index)
    if mode_index <= 0 or mode_index >= len(freq_hz) - 1:
        return None

    peak_value = float(s21_db[mode_index])
    f0 = float(freq_hz[mode_index])
    threshold_db = peak_value - 3.0

    left_below = np.where(s21_db[:mode_index] < threshold_db)[0]
    right_below = np.where(s21_db[mode_index + 1 :] < threshold_db)[0]

    if left_below.size and right_below.size:
        left_idx = int(left_below[-1])
        right_idx = int(mode_index + 1 + right_below[0])
        f1 = interpolate_crossing(
            freq_hz[left_idx],
            freq_hz[left_idx + 1],
            s21_db[left_idx],
            s21_db[left_idx + 1],
            threshold_db,
        )
        f2 = interpolate_crossing(
            freq_hz[right_idx - 1],
            freq_hz[right_idx],
            s21_db[right_idx - 1],
            s21_db[right_idx],
            threshold_db,
        )
        bandwidth = abs(f2 - f1)
        if bandwidth > 0:
            return {
                "q_loaded": f0 / bandwidth,
                "method": "3dB_interpolation",
                "confidence": "high",
                "f1": f1,
                "f2": f2,
                "bandwidth": bandwidth,
            }

    half_window = int(max(8, round((width_points or 4.0) * 6.0)))
    lower = max(0, mode_index - half_window)
    upper = min(len(freq_hz), mode_index + half_window + 1)
    left_slice = s21_db[lower:mode_index]
    right_slice = s21_db[mode_index + 1 : upper]
    if len(left_slice) > 0 and len(right_slice) > 0:
        left_local = int(np.argmin(np.abs(left_slice - threshold_db)))
        right_local = int(np.argmin(np.abs(right_slice - threshold_db)))
        f1 = float(freq_hz[lower + left_local])
        f2 = float(freq_hz[mode_index + 1 + right_local])
        bandwidth = abs(f2 - f1)
        if bandwidth > 0:
            return {
                "q_loaded": f0 / bandwidth,
                "method": "nearest_points",
                "confidence": "medium",
                "f1": f1,
                "f2": f2,
                "bandwidth": bandwidth,
            }

    phase = np.unwrap(np.angle(s21_complex))
    phase_window = int(max(5, round((width_points or 4.0) * 2.0)))
    lower = max(0, mode_index - phase_window)
    upper = min(len(freq_hz), mode_index + phase_window + 1)
    if upper - lower >= 3:
        coeffs = np.polyfit(freq_hz[lower:upper], phase[lower:upper], 1)
        slope = float(coeffs[0])
        q_estimate = abs(-f0 * slope / 2.0)
        if q_estimate > 0:
            return {
                "q_loaded": q_estimate,
                "method": "phase_slope",
                "confidence": "low",
                "f1": None,
                "f2": None,
                "bandwidth": f0 / q_estimate,
            }

    return None


def _load_touchstone(raw_bytes, source_name):
    text = raw_bytes.decode("utf-8", errors="ignore")
    touchstone = Touchstone(NamedStringIO(text, source_name))
    freq_hz, s = touchstone.get_sparameter_arrays()
    return touchstone, np.asarray(freq_hz, dtype=float), np.asarray(s, dtype=complex)


def _validate_touchstone(freq_hz, s):
    if len(freq_hz) < 3:
        raise ValueError("Touchstone file does not contain enough frequency points")
    if s.ndim != 3:
        raise ValueError("Touchstone data has an unsupported shape")
    if np.any(np.isnan(s)) or np.any(np.isinf(s)):
        raise ValueError("S-parameter file contains invalid data (NaN or Infinity values)")


def _base_result(freq_hz, s, analysis_type, z0_ohm, z0_source, warnings, cache_key):
    result = {
        "cache_key": cache_key,
        "analysis_type": analysis_type,
        "type": analysis_type,
        "freq_hz": freq_hz,
        "freq_mhz": freq_hz / 1e6,
        "s": s,
        "z0_ohm": float(z0_ohm),
        "z0_source": z0_source,
        "warnings": warnings,
        "ports": int(s.shape[1]),
    }
    if s.shape[1] >= 1:
        result["s11_db"] = safe_db(s[:, 0, 0])
        result["s11_phase"] = np.unwrap(np.angle(s[:, 0, 0])) * 180.0 / np.pi
        result["s11_group_delay"] = calculate_group_delay(freq_hz, s[:, 0, 0])
    if s.shape[1] >= 2:
        result["s21_db"] = safe_db(s[:, 1, 0])
        result["s12_db"] = safe_db(s[:, 0, 1])
        result["s22_db"] = safe_db(s[:, 1, 1])
        result["s21_phase"] = np.unwrap(np.angle(s[:, 1, 0])) * 180.0 / np.pi
        result["s22_phase"] = np.unwrap(np.angle(s[:, 1, 1])) * 180.0 / np.pi
        result["s21_group_delay"] = calculate_group_delay(freq_hz, s[:, 1, 0])
    return result


def _build_reflection_result(freq_hz, s, settings, cache_key, z0_ohm, z0_source, warnings):
    result = _base_result(freq_hz, s, "reflection", z0_ohm, z0_source, warnings, cache_key)
    s11 = s[:, 0, 0]
    s11_db = result["s11_db"]
    baseline_level, baseline_freq = detect_baseline_level(freq_hz, s11_db, method="percentile")
    impedance, high_reflection_count = _vectorized_impedance(s11, z0_ohm)

    if high_reflection_count:
        result["warnings"].append(
            f"{high_reflection_count}/{len(s11)} points had |S11| > 0.95; impedance was regularized near singularities."
        )

    candidates = _extract_candidates(
        freq_hz,
        s11_db,
        mode="dip",
        baseline_level=baseline_level,
        min_separation_mhz=settings.s11_separation,
        max_modes=settings.reflection_max_modes,
        smoothing_sigma=settings.s11_smoothing,
    )

    modes = []
    for candidate in candidates:
        if candidate["relative_change_percent"] < settings.s11_threshold:
            continue
        index = candidate["index"]
        s11_value = s11[index]
        s11_mag = float(np.abs(s11_value))
        beta = float((1.0 - s11_mag) / (1.0 + s11_mag))
        z_value = impedance[index]
        modes.append(
            {
                "mode": len(modes) + 1,
                "index": index,
                "freq": float(freq_hz[index] / 1e6),
                "freq_mhz": float(freq_hz[index] / 1e6),
                "s11": float(s11_db[index]),
                "s11_mag": s11_mag,
                "s11_phase": float(result["s11_phase"][index]),
                "beta": beta,
                "coupling_type": (
                    "Critical"
                    if abs(beta - 1.0) < 0.1
                    else "Undercoupled"
                    if beta < 1.0
                    else "Overcoupled"
                ),
                "z_real": float(np.real(z_value)),
                "z_imag": float(np.imag(z_value)),
                "z_mag": float(np.abs(z_value)),
                "baseline_delta_db": candidate["baseline_delta_db"],
                "relative_change_percent": candidate["relative_change_percent"],
                "prominence_db": candidate["prominence_db"],
                "is_valid": True,
                "q_loaded": None,
                "q_unloaded": None,
                "q_method": None,
                "q_confidence": None,
            }
        )

    result["baseline_level_db"] = float(baseline_level)
    result["baseline_freq_hz"] = float(baseline_freq)
    result["impedance"] = impedance
    result["Z"] = impedance
    result["modes"] = modes
    result["resonant_info"] = modes
    result["mode_indices"] = np.array([mode["index"] for mode in modes], dtype=int)
    return result


def _build_transmission_result(freq_hz, s, settings, cache_key, z0_ohm, z0_source, warnings):
    if s.shape[1] < 2 or s.shape[2] < 2:
        raise ValueError("This file does not contain 2-port data required for transmission analysis")

    result = _base_result(freq_hz, s, "transmission", z0_ohm, z0_source, warnings, cache_key)
    s11 = s[:, 0, 0]
    s21 = s[:, 1, 0]
    s22 = s[:, 1, 1]
    baseline_level, baseline_freq = detect_transmission_baseline(freq_hz, result["s21_db"], method="percentile")

    candidates = _extract_candidates(
        freq_hz,
        result["s21_db"],
        mode="peak",
        baseline_level=baseline_level,
        min_separation_mhz=settings.s21_separation,
        max_modes=settings.transmission_max_modes,
        smoothing_sigma=0.0,
    )

    accepted = [candidate for candidate in candidates if candidate["relative_change_percent"] >= settings.s21_threshold]
    if not accepted and candidates:
        accepted = [max(candidates, key=lambda item: item["value_db"])]

    modes = []
    for mode_number, candidate in enumerate(sorted(accepted, key=lambda item: item["index"]), start=1):
        index = candidate["index"]
        s11_abs = float(np.abs(s11[index]))
        s22_abs = float(np.abs(s22[index]))
        beta = float((1.0 - max(s11_abs, s22_abs)) / (1.0 + max(s11_abs, s22_abs)))
        asymmetry_db = float(abs(result["s11_db"][index] - result["s22_db"][index]))
        is_valid = asymmetry_db <= settings.s11_s22_threshold
        q_result = calculate_q_factor_from_s21(freq_hz, result["s21_db"], s21, index, candidate["width_points"])
        q_loaded = None if q_result is None else float(q_result["q_loaded"])
        q_unloaded = None if q_loaded is None else float(q_loaded * (1.0 + 2.0 * beta))

        if not is_valid:
            result["warnings"].append(
                f"Mode at {freq_hz[index] / 1e6:.3f} MHz failed symmetry validation: |S11-S22| = {asymmetry_db:.2f} dB."
            )

        modes.append(
            {
                "mode": mode_number,
                "index": index,
                "freq": float(freq_hz[index] / 1e6),
                "freq_mhz": float(freq_hz[index] / 1e6),
                "s11": float(result["s11_db"][index]),
                "s11_abs": s11_abs,
                "s11_phase": float(result["s11_phase"][index]),
                "s21": float(result["s21_db"][index]),
                "s21_phase": float(result["s21_phase"][index]),
                "s22": float(result["s22_db"][index]),
                "s22_abs": s22_abs,
                "s22_phase": float(result["s22_phase"][index]),
                "beta": beta,
                "baseline_delta_db": candidate["baseline_delta_db"],
                "relative_change_percent": candidate["relative_change_percent"],
                "prominence_db": candidate["prominence_db"],
                "asymmetry_db": asymmetry_db,
                "is_valid": is_valid,
                "q_loaded": q_loaded,
                "q_unloaded": q_unloaded,
                "q_method": None if q_result is None else q_result["method"],
                "q_confidence": None if q_result is None else q_result["confidence"],
                "q_bandwidth": None if q_result is None else q_result["bandwidth"],
            }
        )

    result["baseline_level_db"] = float(baseline_level)
    result["baseline_freq_hz"] = float(baseline_freq)
    result["modes"] = modes
    result["resonant_info"] = modes
    result["mode_indices"] = np.array([mode["index"] for mode in modes], dtype=int)
    return result


def analyze_touchstone_bytes(raw_bytes, analysis_type, settings=None, source_name="upload.s2p", use_cache=True):
    settings = AnalysisSettings.from_mapping(settings)
    cache_key = build_cache_key(raw_bytes, analysis_type, settings)
    if use_cache:
        cached = get_cached_analysis(cache_key)
        if cached is not None:
            return _clone_cached_result(cached)

    timings = {}
    started_at = time.perf_counter()
    parse_started = time.perf_counter()
    touchstone, freq_hz, s = _load_touchstone(raw_bytes, source_name)
    timings["parse_sec"] = time.perf_counter() - parse_started

    _validate_touchstone(freq_hz, s)

    touchstone_z0 = _resolve_touchstone_z0(touchstone)
    z0_ohm, z0_source = _resolve_z0(settings, touchstone_z0)
    warnings = []
    if np.max(np.abs(s)) > 1.05:
        warnings.append("Some |S| values exceed 1.05; results may include non-physical measurement artifacts.")

    compute_started = time.perf_counter()
    if analysis_type == "reflection":
        result = _build_reflection_result(freq_hz, s, settings, cache_key, z0_ohm, z0_source, warnings)
    elif analysis_type == "transmission":
        result = _build_transmission_result(freq_hz, s, settings, cache_key, z0_ohm, z0_source, warnings)
    else:
        raise ValueError(f"Unsupported analysis type: {analysis_type}")
    timings["compute_sec"] = time.perf_counter() - compute_started
    timings["total_sec"] = time.perf_counter() - started_at
    timings["cache_hit"] = False
    result["timings"] = timings

    set_cached_analysis(cache_key, result)
    return result


def analyze_reflection(contents, settings=None, filename="upload.s2p", use_cache=True):
    raw_bytes = decode_upload(contents)
    result = analyze_touchstone_bytes(
        raw_bytes,
        analysis_type="reflection",
        settings=settings,
        source_name=filename or "upload.s2p",
        use_cache=use_cache,
    )
    result["filename"] = filename
    return result


def analyze_transmission(contents, settings=None, filename="upload.s2p", use_cache=True):
    raw_bytes = decode_upload(contents)
    result = analyze_touchstone_bytes(
        raw_bytes,
        analysis_type="transmission",
        settings=settings,
        source_name=filename or "upload.s2p",
        use_cache=use_cache,
    )
    result["filename"] = filename
    return result


def parse_contents(contents, filename=None, settings=None):
    try:
        return analyze_reflection(contents, settings=settings, filename=filename or "upload.s2p")
    except Exception as exc:
        LOGGER.exception("Reflection analysis failed")
        return {"error": str(exc)}


def parse_transmission_data(contents, filename=None, max_modes=20, s11_s22_threshold_db=0.5, settings=None):
    try:
        merged_settings = dict(AnalysisSettings.from_mapping(settings).cache_payload())
        if max_modes is not None:
            merged_settings["transmission_max_modes"] = max_modes
        merged_settings["s11_s22_threshold"] = s11_s22_threshold_db
        return analyze_transmission(contents, settings=merged_settings, filename=filename or "upload.s2p")
    except Exception as exc:
        LOGGER.exception("Transmission analysis failed")
        return {"error": str(exc)}

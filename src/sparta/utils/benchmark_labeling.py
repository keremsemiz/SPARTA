import csv
from io import StringIO

import numpy as np

from .data_processing import calculate_q_factor_from_s21


CSV_FIELDNAMES = [
    "file",
    "analysis_type",
    "freq_mhz",
    "q_loaded",
    "mode_label",
    "is_valid",
    "labeler",
    "review_status",
    "notes",
]


def _trace_db(result):
    if result.get("analysis_type") == "transmission":
        return np.asarray(result["s21_db"], dtype=float), "S21 (dB)"
    return np.asarray(result["s11_db"], dtype=float), "S11 (dB)"


def _frequency_step_mhz(freq_mhz):
    if len(freq_mhz) < 2:
        return 0.05
    diffs = np.diff(freq_mhz)
    positive = diffs[diffs > 0]
    if len(positive) == 0:
        return 0.05
    return float(np.median(positive))


def _nearest_mode(result, selected_freq_mhz):
    modes = result.get("modes", [])
    if not modes:
        return None

    nearest = min(modes, key=lambda mode: abs(mode["freq_mhz"] - selected_freq_mhz))
    freq_mhz = np.asarray(result["freq_hz"], dtype=float) / 1e6
    tolerance_mhz = max(0.05, min(0.5, _frequency_step_mhz(freq_mhz) * 50.0))
    if abs(nearest["freq_mhz"] - selected_freq_mhz) <= tolerance_mhz:
        return nearest
    return None


def resolve_annotation_selection(result, clicked_freq_mhz):
    freq_mhz = np.asarray(result["freq_hz"], dtype=float) / 1e6
    trace_db, trace_label = _trace_db(result)
    index = int(np.argmin(np.abs(freq_mhz - float(clicked_freq_mhz))))
    snapped_freq_mhz = float(freq_mhz[index])
    nearest_mode = _nearest_mode(result, snapped_freq_mhz)

    selection = {
        "analysis_type": result.get("analysis_type", "reflection"),
        "trace_label": trace_label,
        "index": index,
        "freq_mhz": snapped_freq_mhz,
        "y_db": float(trace_db[index]),
        "suggested_q_loaded": None,
        "suggested_is_valid": True,
        "suggested_mode_label": "",
        "nearest_mode_number": None,
        "nearest_mode_freq_mhz": None,
        "nearest_mode_delta_mhz": None,
        "q_method": None,
    }

    if nearest_mode is not None:
        selection["nearest_mode_number"] = nearest_mode.get("mode")
        selection["nearest_mode_freq_mhz"] = float(nearest_mode["freq_mhz"])
        selection["nearest_mode_delta_mhz"] = float(abs(nearest_mode["freq_mhz"] - snapped_freq_mhz))
        selection["suggested_mode_label"] = f"mode_{nearest_mode['mode']}"
        selection["suggested_is_valid"] = bool(nearest_mode.get("is_valid", True))
        selection["suggested_q_loaded"] = nearest_mode.get("q_loaded")
        selection["q_method"] = nearest_mode.get("q_method")
        return selection

    if selection["analysis_type"] == "transmission":
        q_result = calculate_q_factor_from_s21(
            np.asarray(result["freq_hz"], dtype=float),
            np.asarray(result["s21_db"], dtype=float),
            np.asarray(result["s"][:, 1, 0], dtype=complex),
            index,
        )
        if q_result is not None:
            selection["suggested_q_loaded"] = float(q_result["q_loaded"])
            selection["q_method"] = q_result["method"]

    return selection


def add_annotation_row(
    existing_rows,
    selected_point,
    *,
    file_id,
    source_filename,
    labeler,
    review_status,
    mode_label,
    is_valid_value,
    q_loaded,
    notes,
):
    if not selected_point:
        raise ValueError("No selected point available")

    rows = list(existing_rows or [])
    resolved_file_id = (file_id or "").strip() or (source_filename or "").strip() or "unidentified_file"
    resolved_mode_label = (mode_label or "").strip()
    if not resolved_mode_label:
        resolved_mode_label = selected_point.get("suggested_mode_label") or f"mode_{len(rows) + 1}"

    if q_loaded in (None, ""):
        resolved_q_loaded = selected_point.get("suggested_q_loaded")
    else:
        resolved_q_loaded = float(q_loaded)

    if is_valid_value in (None, "", "auto"):
        resolved_is_valid = bool(selected_point.get("suggested_is_valid", True))
    else:
        resolved_is_valid = str(is_valid_value).lower() == "true"

    row = {
        "file": resolved_file_id,
        "analysis_type": selected_point.get("analysis_type", "reflection"),
        "freq_mhz": round(float(selected_point["freq_mhz"]), 6),
        "q_loaded": None if resolved_q_loaded is None else round(float(resolved_q_loaded), 6),
        "mode_label": resolved_mode_label,
        "is_valid": resolved_is_valid,
        "labeler": (labeler or "").strip(),
        "review_status": (review_status or "pending").strip(),
        "notes": (notes or "").strip(),
        "selected_y_db": round(float(selected_point["y_db"]), 6),
        "source_filename": (source_filename or "").strip(),
        "nearest_mode_number": selected_point.get("nearest_mode_number"),
        "nearest_mode_freq_mhz": selected_point.get("nearest_mode_freq_mhz"),
        "nearest_mode_delta_mhz": selected_point.get("nearest_mode_delta_mhz"),
        "q_method": selected_point.get("q_method"),
    }
    rows.append(row)
    return rows


def filter_annotation_rows(rows, analysis_type, file_id=None, source_filename=None):
    filtered = []
    for row in rows or []:
        if row.get("analysis_type") != analysis_type:
            continue
        if file_id and row.get("file") == file_id:
            filtered.append(row)
            continue
        if source_filename and row.get("source_filename") == source_filename:
            filtered.append(row)
    return filtered


def annotation_rows_to_csv(rows):
    buffer = StringIO()
    writer = csv.DictWriter(buffer, fieldnames=CSV_FIELDNAMES)
    writer.writeheader()
    for row in rows or []:
        writer.writerow(
            {
                "file": row.get("file", ""),
                "analysis_type": row.get("analysis_type", ""),
                "freq_mhz": f"{float(row['freq_mhz']):.6f}" if row.get("freq_mhz") is not None else "",
                "q_loaded": f"{float(row['q_loaded']):.6f}" if row.get("q_loaded") is not None else "",
                "mode_label": row.get("mode_label", ""),
                "is_valid": "true" if row.get("is_valid", True) else "false",
                "labeler": row.get("labeler", ""),
                "review_status": row.get("review_status", ""),
                "notes": row.get("notes", ""),
            }
        )
    return buffer.getvalue()

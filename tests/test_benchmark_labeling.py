import base64
from pathlib import Path

from utils.benchmark_labeling import (
    add_annotation_row,
    annotation_rows_to_csv,
    resolve_annotation_selection,
)
from utils.data_processing import analyze_reflection, analyze_transmission


REPO_ROOT = Path(__file__).resolve().parents[1]
S11_SAMPLE = REPO_ROOT / "files/01042025/S11-LOOP3.S2P"
TX_SAMPLE = REPO_ROOT / "files/01042025/S12-LOOP3AND0_QL.S2P"


def to_upload(path):
    return "data:application/octet-stream;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def test_resolve_annotation_selection_snaps_reflection_click_to_nearest_sample():
    result = analyze_reflection(to_upload(S11_SAMPLE), filename=S11_SAMPLE.name, use_cache=False)
    selection = resolve_annotation_selection(result, 755.05)
    assert selection["analysis_type"] == "reflection"
    assert abs(selection["freq_mhz"] - 755.05) < 0.2
    assert selection["trace_label"] == "S11 (dB)"
    assert selection["nearest_mode_number"] is not None


def test_resolve_annotation_selection_suggests_q_for_transmission():
    result = analyze_transmission(to_upload(TX_SAMPLE), filename=TX_SAMPLE.name, use_cache=False)
    first_mode = result["modes"][0]
    selection = resolve_annotation_selection(result, first_mode["freq_mhz"])
    assert selection["analysis_type"] == "transmission"
    assert selection["suggested_q_loaded"] is not None
    assert selection["suggested_is_valid"] == first_mode["is_valid"]


def test_add_annotation_row_and_export_csv():
    rows = add_annotation_row(
        [],
        {
            "analysis_type": "reflection",
            "freq_mhz": 755.05,
            "y_db": -23.4,
            "suggested_q_loaded": None,
            "suggested_is_valid": True,
            "suggested_mode_label": "mode_1",
            "nearest_mode_number": 1,
            "nearest_mode_freq_mhz": 755.05,
            "nearest_mode_delta_mhz": 0.0,
            "q_method": None,
        },
        file_id="files/01042025/S11-LOOP3.S2P",
        source_filename="S11-LOOP3.S2P",
        labeler="expert_a",
        review_status="pending",
        mode_label="",
        is_valid_value="auto",
        q_loaded=None,
        notes="reference label",
    )

    csv_text = annotation_rows_to_csv(rows)
    assert len(rows) == 1
    assert rows[0]["mode_label"] == "mode_1"
    assert "file,analysis_type,freq_mhz,q_loaded,mode_label,is_valid,labeler,review_status,notes" in csv_text
    assert "files/01042025/S11-LOOP3.S2P,reflection,755.050000,,mode_1,true,expert_a,pending,reference label" in csv_text

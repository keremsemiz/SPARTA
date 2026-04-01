import json
import datetime
import numpy as np
import plotly.graph_objects as go
from dash import html, dcc, Input, Output, State, dash, callback_context
from dash.dependencies import Input, Output, State
from flask import session

from .utils.analysis_cache import get_cached_analysis
from .utils.benchmark_labeling import (
    add_annotation_row,
    annotation_rows_to_csv,
    filter_annotation_rows,
    resolve_annotation_selection,
)
from .utils.data_processing import analyze_reflection, analyze_transmission
from .utils.plotting import (
    create_benchmark_annotation_plot,
    create_comparison_impedance_plot,
    create_comparison_s_plot,
    create_detailed_mode_plots,
    create_group_delay_plot,
    create_impedance_plot,
    create_s_parameter_plot,
    create_tx_mode_details,
    create_tx_parameter_plot,
    create_tx_s11_s22_plot,
    create_tx_s21_detail_plot,
)


#
# Errors are NOT real, they are merely IDE type checker limitations.
#


def _mode_options(modes, include_validity=False):
    options = []
    for index, mode in enumerate(modes):
        label = f"Mode {mode['mode']} ({mode['freq_mhz']:.2f} MHz)"
        if include_validity:
            label = f"{label} {'✓ Valid' if mode.get('is_valid') else '✗ Invalid'}"
        options.append({"label": label, "value": index})
    return options


def build_reflection_analysis_view(contents, filename, settings):
    if contents is None:
        return (
            html.Div("Important: In order to start analysis, you MUST upload a .s2p file."),
            None,
            go.Figure(),
            go.Figure(),
            go.Figure(),
            {"display": "none"},
            [],
            None,
        )

    try:
        result = analyze_reflection(contents, settings=settings, filename=filename or "upload.s2p")
    except Exception as exc:
        return (
            html.Div(f"Error processing file: {exc}"),
            None,
            go.Figure(),
            go.Figure(),
            go.Figure(),
            {"display": "none"},
            [],
            None,
        )
    warnings = [html.Li(message) for message in result.get("warnings", [])]
    file_info_children = [
        html.H4(f"File: {filename or result.get('filename', 'Upload')}"),
        html.P(f"Frequency range: {result['freq_hz'][0] / 1e6:.2f} MHz to {result['freq_hz'][-1] / 1e6:.2f} MHz"),
        html.P(f"Analysis time: {result['timings']['total_sec'] * 1000:.1f} ms"),
    ]
    if warnings:
        file_info_children.append(html.Ul(warnings, className="warning-list"))
    file_info = html.Div(file_info_children)

    resonant_table = html.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Mode"),
                        html.Th("Frequency (MHz)"),
                        html.Th("S11 (dB)"),
                        html.Th("Coupling (β)"),
                        html.Th("Coupling Type"),
                    ]
                )
            ),
            html.Tbody(
                [
                    html.Tr(
                        [
                            html.Td(f"{mode['mode']}"),
                            html.Td(f"{mode['freq_mhz']:.2f}"),
                            html.Td(f"{mode['s11']:.2f}"),
                            html.Td(f"{mode['beta']:.4f}"),
                            html.Td(mode["coupling_type"]),
                        ],
                        className="data-row",
                    )
                    for mode in result["modes"]
                ]
            ),
        ],
        className="data-table",
    )
    return (
        file_info,
        resonant_table,
        create_s_parameter_plot(result),
        create_impedance_plot(result),
        create_group_delay_plot(result, parameter="s11"),
        {"display": "block"} if result["modes"] else {"display": "none"},
        _mode_options(result["modes"]),
        result["cache_key"],
    )


def build_reflection_mode_details(selected_mode_idx, cache_key):
    if selected_mode_idx is None or not cache_key:
        return None, {"display": "none"}

    result = get_cached_analysis(cache_key)
    if result is None:
        return html.Div("Cached reflection analysis expired. Re-upload the file to continue."), {"display": "block"}

    selected_mode_idx = int(selected_mode_idx)
    mode_info = result["modes"][selected_mode_idx]
    mode_idx = mode_info["index"]
    group_delay_ns = result["s11_group_delay"][mode_idx] * 1e9
    zoom_range = 50
    start_idx = max(0, mode_idx - zoom_range)
    end_idx = min(len(result["freq_hz"]) - 1, mode_idx + zoom_range)
    mode_fig = create_detailed_mode_plots(result, mode_idx, start_idx, end_idx)

    mode_details = html.Div(
        [
            html.H3(f"Detailed Analysis: Mode {mode_info['mode']} ({mode_info['freq_mhz']:.2f} MHz)"),
            html.Div(
                [
                    html.Table(
                        [
                            html.Thead(html.Tr([html.Th("Parameter"), html.Th("Value")])),
                            html.Tbody(
                                [
                                    html.Tr([html.Td("Frequency"), html.Td(f"{mode_info['freq_mhz']:.4f} MHz")]),
                                    html.Tr([html.Td("S11 Magnitude"), html.Td(f"{mode_info['s11_mag']:.4f}")]),
                                    html.Tr([html.Td("S11 (dB)"), html.Td(f"{mode_info['s11']:.2f} dB")]),
                                    html.Tr([html.Td("S11 Phase"), html.Td(f"{mode_info['s11_phase']:.2f}°")]),
                                    html.Tr([html.Td("Group Delay"), html.Td(f"{group_delay_ns:.2f} ns")]),
                                    html.Tr([html.Td("Coupling Factor (β)"), html.Td(f"{mode_info['beta']:.4f}")]),
                                    html.Tr([html.Td("Coupling Type"), html.Td(mode_info["coupling_type"])]),
                                    html.Tr([html.Td("Impedance (Real)"), html.Td(f"{mode_info['z_real']:.2f} Ω")]),
                                    html.Tr([html.Td("Impedance (Imag)"), html.Td(f"{mode_info['z_imag']:.2f} Ω")]),
                                    html.Tr([html.Td("Impedance (Magnitude)"), html.Td(f"{mode_info['z_mag']:.2f} Ω")]),
                                ]
                            ),
                        ],
                        className="data-table",
                    )
                ]
            ),
            dcc.Graph(figure=mode_fig, className="detail-graph"),
            html.Div(
                [
                    html.H4("Interpretation"),
                    html.P(
                        f"This resonant mode at {mode_info['freq_mhz']:.2f} MHz shows a "
                        f"{mode_info['coupling_type'].lower()} response with a coupling factor β = {mode_info['beta']:.4f}."
                    ),
                    html.P("The impedance behavior around the resonance is shown in the plot, with the resonant point highlighted in red."),
                    html.P(
                        [
                            "The group delay of ",
                            html.Strong(f"{group_delay_ns:.2f} ns"),
                            " at resonance indicates the time it takes for the signal to propagate through the system.",
                        ]
                    ),
                ],
                className="interpretation",
            ),
        ]
    )
    return mode_details, {"display": "block"}


def build_transmission_analysis_view(contents, filename, settings):
    if contents is None:
        return (
            html.Div("Please upload a 2-port Touchstone (.s2p) file for transmission analysis."),
            {"display": "none"},
            None,
            go.Figure(),
            go.Figure(),
            go.Figure(),
            go.Figure(),
            {"display": "none"},
            [],
            None,
        )

    try:
        result = analyze_transmission(contents, settings=settings, filename=filename or "upload.s2p")
    except Exception as exc:
        return (
            html.Div(f"Error processing file: {exc}"),
            {"display": "none"},
            None,
            go.Figure(),
            go.Figure(),
            go.Figure(),
            go.Figure(),
            {"display": "none"},
            [],
            None,
        )
    valid_modes = sum(1 for mode in result["modes"] if mode["is_valid"])
    warnings = [html.Li(message) for message in result.get("warnings", [])]
    file_info_children = [
        html.H4(f"File: {filename or result.get('filename', 'Upload')}"),
        html.P(f"Frequency range: {result['freq_hz'][0] / 1e6:.2f} MHz to {result['freq_hz'][-1] / 1e6:.2f} MHz"),
        html.P(f"Analysis time: {result['timings']['total_sec'] * 1000:.1f} ms"),
    ]
    if warnings:
        file_info_children.append(html.Ul(warnings, className="warning-list"))
    file_info = html.Div(file_info_children)

    summary = html.Div(
        [
            html.P(
                [
                    f"Found {len(result['modes'])} resonant modes, ",
                    html.Strong(f"{valid_modes} valid ", style={"color": "green"}),
                    html.Strong(f"{len(result['modes']) - valid_modes} invalid ", style={"color": "red", "font-weight": "bold"}),
                    "for transmission analysis.",
                ]
            )
        ],
        className="summary-box",
    )

    resonant_table = html.Table(
        [
            html.Thead(
                html.Tr(
                    [
                        html.Th("Mode"),
                        html.Th("Frequency (MHz)"),
                        html.Th("S11 (dB)"),
                        html.Th("S21 (dB)"),
                        html.Th("S22 (dB)"),
                        html.Th("Valid Mode"),
                        html.Th("Q Loaded"),
                        html.Th("β"),
                        html.Th("Q Unloaded"),
                    ]
                )
            ),
            html.Tbody(
                [
                    html.Tr(
                        [
                            html.Td(f"{mode['mode']}"),
                            html.Td(f"{mode['freq_mhz']:.2f}"),
                            html.Td(f"{mode['s11']:.2f}"),
                            html.Td(f"{mode['s21']:.2f}"),
                            html.Td(f"{mode['s22']:.2f}"),
                            html.Td(
                                "✓" if mode["is_valid"] else "✗",
                                style={"color": "green" if mode["is_valid"] else "red", "font-weight": "bold"},
                            ),
                            html.Td(f"{mode['q_loaded']:.1f}" if mode["q_loaded"] is not None else "N/A"),
                            html.Td(f"{mode['beta']:.4f}"),
                            html.Td(f"{mode['q_unloaded']:.1f}" if mode["q_unloaded"] is not None else "N/A"),
                        ],
                        className="data-row",
                        style={"background-color": "rgba(200, 255, 200, 0.3)" if mode["is_valid"] else "white"},
                    )
                    for mode in result["modes"]
                ]
            ),
        ],
        className="data-table",
    )
    resonant_info = html.Div([summary, resonant_table])

    return (
        file_info,
        {"display": "block"},
        resonant_info,
        create_tx_parameter_plot(result),
        create_tx_s21_detail_plot(result),
        create_group_delay_plot(result, parameter="s21"),
        create_tx_s11_s22_plot(result),
        {"display": "block"} if result["modes"] else {"display": "none"},
        _mode_options(result["modes"], include_validity=True),
        result["cache_key"],
    )


def build_transmission_mode_details(selected_mode_idx, cache_key):
    if selected_mode_idx is None or not cache_key:
        return None, {"display": "none"}

    result = get_cached_analysis(cache_key)
    if result is None:
        return html.Div("Cached transmission analysis expired. Re-upload the file to continue."), {"display": "block"}

    selected_mode_idx = int(selected_mode_idx)
    mode_info = result["modes"][selected_mode_idx]
    mode_idx = mode_info["index"]
    freq_mhz = mode_info["freq_mhz"]

    freq_array = result["freq_hz"] / 1e6
    idx_minus_2mhz = int(np.argmin(np.abs(freq_array - (freq_mhz - 2))))
    idx_plus_2mhz = int(np.argmin(np.abs(freq_array - (freq_mhz + 2))))
    s11_minus_2mhz = result["s11_db"][idx_minus_2mhz]
    s11_plus_2mhz = result["s11_db"][idx_plus_2mhz]
    s22_minus_2mhz = result["s22_db"][idx_minus_2mhz]
    s22_plus_2mhz = result["s22_db"][idx_plus_2mhz]
    s11_diff = max(s11_minus_2mhz - mode_info["s11"], s11_plus_2mhz - mode_info["s11"])
    s22_diff = max(s22_minus_2mhz - mode_info["s22"], s22_plus_2mhz - mode_info["s22"])

    if mode_info["is_valid"]:
        validity_class = "valid-mode"
        validity_text = "✓ Valid for transmission analysis"
        validity_reason = (
            f"Meets symmetry requirements with |S11-S22| = {mode_info['asymmetry_db']:.2f} dB "
            f"and Q estimated by {mode_info['q_method']}."
        )
        q_value = f"{mode_info['q_loaded']:.1f}" if mode_info["q_loaded"] is not None else "N/A"
    else:
        validity_class = "invalid-mode"
        validity_text = "✗ Invalid for transmission analysis"
        validity_reason = (
            f"Fails symmetry validation: |S11-S22| = {mode_info['asymmetry_db']:.2f} dB, "
            f"S11 delta = {s11_diff:.2f} dB, S22 delta = {s22_diff:.2f} dB."
        )
        q_value = "N/A"

    zoom_range = 50
    start_idx = max(0, mode_idx - zoom_range)
    end_idx = min(len(result["freq_hz"]) - 1, mode_idx + zoom_range)
    mode_fig = create_tx_mode_details(result, mode_idx, start_idx, end_idx)

    mode_details = html.Div(
        [
            html.H3(f"Detailed Analysis: Mode {mode_info['mode']} ({freq_mhz:.2f} MHz)"),
            html.Div([html.H4(validity_text, className=validity_class), html.P(validity_reason)], className="validity-box"),
            html.Div(
                [
                    html.Table(
                        [
                            html.Thead(html.Tr([html.Th("Parameter"), html.Th("Value")])),
                            html.Tbody(
                                [
                                    html.Tr([html.Td("Frequency"), html.Td(f"{freq_mhz:.4f} MHz")]),
                                    html.Tr([html.Td("S11 (dB)"), html.Td(f"{mode_info['s11']:.2f} dB")]),
                                    html.Tr([html.Td("S21 (dB)"), html.Td(f"{mode_info['s21']:.2f} dB")]),
                                    html.Tr([html.Td("S22 (dB)"), html.Td(f"{mode_info['s22']:.2f} dB")]),
                                    html.Tr([html.Td("β"), html.Td(f"{mode_info['beta']:.4f}")]),
                                    html.Tr([html.Td("Q Loaded"), html.Td(q_value)]),
                                    html.Tr([html.Td("Q Unloaded"), html.Td(f"{mode_info['q_unloaded']:.1f}" if mode_info["q_unloaded"] is not None else "N/A")]),
                                    html.Tr([html.Td("Q Method"), html.Td(mode_info["q_method"] or "N/A")]),
                                    html.Tr([html.Td("Q Confidence"), html.Td(mode_info["q_confidence"] or "N/A")]),
                                    html.Tr([html.Td("Port Asymmetry"), html.Td(f"{mode_info['asymmetry_db']:.2f} dB")]),
                                ]
                            ),
                        ],
                        className="data-table",
                    )
                ]
            ),
            dcc.Graph(figure=mode_fig, className="detail-graph"),
            html.Div(
                [
                    html.H4("Interpretation"),
                    html.P(
                        f"This resonant mode at {freq_mhz:.2f} MHz is "
                        f"{'symmetric enough for Q extraction' if mode_info['is_valid'] else 'too asymmetric for a fully trusted Q estimate'}."
                    ),
                    html.P(
                        [
                            "The loaded Q is ",
                            html.Strong(q_value),
                            " and the estimated confidence is ",
                            html.Strong(mode_info["q_confidence"] or "N/A"),
                            ".",
                        ]
                    ),
                ],
                className="interpretation",
            ),
        ]
    )
    return mode_details, {"display": "block"}


def build_comparison_view(contents1, contents2, filename1, filename2, settings):
    if contents1 is None or contents2 is None:
        return (
            html.Div("Upload first .s2p file" if contents1 is None else f"File 1: {filename1}"),
            html.Div("Upload second .s2p file" if contents2 is None else f"File 2: {filename2}"),
            html.Div("Upload both files to see comparison."),
            go.Figure(),
            go.Figure(),
            None,
        )

    try:
        result1 = analyze_reflection(contents1, settings=settings, filename=filename1 or "upload_1.s2p")
        result2 = analyze_reflection(contents2, settings=settings, filename=filename2 or "upload_2.s2p")
    except Exception as exc:
        return (
            html.Div("Error loading first file"),
            html.Div("Error loading second file"),
            html.Div(f"Error processing one or both files: {exc}"),
            go.Figure(),
            go.Figure(),
            None,
        )

    file1_info = html.Div(
        [
            html.H4(f"File 1: {filename1}"),
            html.P(f"Frequency range: {result1['freq_hz'][0] / 1e6:.2f} MHz to {result1['freq_hz'][-1] / 1e6:.2f} MHz"),
        ]
    )
    file2_info = html.Div(
        [
            html.H4(f"File 2: {filename2}"),
            html.P(f"Frequency range: {result2['freq_hz'][0] / 1e6:.2f} MHz to {result2['freq_hz'][-1] / 1e6:.2f} MHz"),
        ]
    )

    rows = []
    for left_mode, right_mode in zip(result1["modes"], result2["modes"]):
        freq_diff = right_mode["freq_mhz"] - left_mode["freq_mhz"]
        freq_diff_percent = (freq_diff / left_mode["freq_mhz"] * 100.0) if left_mode["freq_mhz"] else 0.0
        beta_diff = right_mode["beta"] - left_mode["beta"]
        beta_diff_percent = (beta_diff / left_mode["beta"] * 100.0) if left_mode["beta"] else 0.0
        rows.append(
            html.Tr(
                [
                    html.Td(f"Mode {left_mode['mode']}"),
                    html.Td(f"{left_mode['freq_mhz']:.2f} MHz"),
                    html.Td(f"{right_mode['freq_mhz']:.2f} MHz"),
                    html.Td(f"{freq_diff:.2f} MHz ({freq_diff_percent:.1f}%)"),
                    html.Td(f"{left_mode['s11']:.2f} dB"),
                    html.Td(f"{right_mode['s11']:.2f} dB"),
                    html.Td(f"{right_mode['s11'] - left_mode['s11']:.2f} dB"),
                    html.Td(f"{left_mode['beta']:.4f}"),
                    html.Td(f"{right_mode['beta']:.4f}"),
                    html.Td(f"{beta_diff:.4f} ({beta_diff_percent:.1f}%)"),
                ],
                className="data-row",
            )
        )

    comparison_summary = html.Div(
        [
            html.H3("Comparison Summary"),
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [
                                html.Th("Mode"),
                                html.Th("Freq 1 (MHz)"),
                                html.Th("Freq 2 (MHz)"),
                                html.Th("Freq Diff"),
                                html.Th("S11 1 (dB)"),
                                html.Th("S11 2 (dB)"),
                                html.Th("S11 Diff"),
                                html.Th("β 1"),
                                html.Th("β 2"),
                                html.Th("β Diff"),
                            ]
                        )
                    ),
                    html.Tbody(rows),
                ],
                className="comparison-table",
            ),
        ]
    )

    comparison_keys = {"left": result1["cache_key"], "right": result2["cache_key"]}
    return (
        file1_info,
        file2_info,
        comparison_summary,
        create_comparison_s_plot(result1, result2, filename1 or "File 1", filename2 or "File 2"),
        create_comparison_impedance_plot(result1, result2, filename1 or "File 1", filename2 or "File 2"),
        comparison_keys,
    )


def build_benchmark_labeling_analysis(contents, filename, analysis_type, settings):
    if contents is None:
        return html.Div("Upload a Touchstone file to start expert labeling."), None

    try:
        if analysis_type == "transmission":
            result = analyze_transmission(contents, settings=settings, filename=filename or "upload.s2p")
        else:
            result = analyze_reflection(contents, settings=settings, filename=filename or "upload.s2p")
    except Exception as exc:
        return html.Div(f"Error processing file for labeling: {exc}"), None

    warnings = [html.Li(message) for message in result.get("warnings", [])]
    info_children = [
        html.H4(f"File: {filename or 'Upload'}"),
        html.P(f"Analysis type: {analysis_type.title()}"),
        html.P(f"Frequency range: {result['freq_hz'][0] / 1e6:.2f} MHz to {result['freq_hz'][-1] / 1e6:.2f} MHz"),
        html.P(f"Auto-detected modes: {len(result['modes'])}"),
        html.P(f"Analysis time: {result['timings']['total_sec'] * 1000:.1f} ms"),
    ]
    if warnings:
        info_children.append(html.Ul(warnings, className="warning-list"))
    return html.Div(info_children), result["cache_key"]


def build_benchmark_click_summary(selected_point):
    if not selected_point:
        return html.Div(
            [
                html.H4("Click A Point"),
                html.P("Click the plotted trace to snap a benchmark label to the nearest frequency sample."),
            ]
        )

    children = [
        html.H4(f"Selected {selected_point['freq_mhz']:.4f} MHz"),
        html.P(f"Snapped trace value: {selected_point['trace_label']} = {selected_point['y_db']:.2f} dB"),
    ]

    if selected_point.get("nearest_mode_number") is not None:
        children.append(
            html.P(
                "Nearest detected mode: "
                f"Mode {selected_point['nearest_mode_number']} at "
                f"{selected_point['nearest_mode_freq_mhz']:.4f} MHz "
                f"(delta {selected_point['nearest_mode_delta_mhz']:.4f} MHz)"
            )
        )
    else:
        children.append(html.P("No detected mode was close enough to use as the default suggestion."))

    if selected_point.get("suggested_q_loaded") is not None:
        q_method = selected_point.get("q_method") or "suggested"
        children.append(html.P(f"Suggested Q_loaded: {selected_point['suggested_q_loaded']:.2f} ({q_method})"))

    children.append(
        html.P(
            f"Suggested validity: {'valid' if selected_point.get('suggested_is_valid', True) else 'artifact / invalid'}"
        )
    )
    children.append(html.P("Press 'Add Clicked Point' to append this label to the CSV queue."))
    return html.Div(children)


def build_benchmark_annotation_table(rows):
    rows = rows or []
    if not rows:
        return html.Div("No benchmark rows collected yet.")

    table_rows = [
        html.Tr(
            [
                html.Td(row.get("file", "")),
                html.Td(row.get("analysis_type", "")),
                html.Td(f"{float(row['freq_mhz']):.6f}" if row.get("freq_mhz") is not None else ""),
                html.Td(f"{float(row['q_loaded']):.2f}" if row.get("q_loaded") is not None else ""),
                html.Td(row.get("mode_label", "")),
                html.Td("true" if row.get("is_valid", True) else "false"),
                html.Td(row.get("labeler", "")),
                html.Td(row.get("review_status", "")),
                html.Td(row.get("notes", "")),
            ],
            className="data-row",
        )
        for row in rows
    ]

    return html.Div(
        [
            html.Div(
                [
                    html.H4("CSV Preview"),
                    html.P(f"{len(rows)} rows queued for export."),
                ],
                className="summary-box",
            ),
            html.Table(
                [
                    html.Thead(
                        html.Tr(
                            [
                                html.Th("File"),
                                html.Th("Analysis"),
                                html.Th("Frequency (MHz)"),
                                html.Th("Q Loaded"),
                                html.Th("Mode Label"),
                                html.Th("Is Valid"),
                                html.Th("Labeler"),
                                html.Th("Review Status"),
                                html.Th("Notes"),
                            ]
                        )
                    ),
                    html.Tbody(table_rows),
                ],
                className="data-table",
            ),
        ]
    )


def register_callbacks(app):
    
    # Stores current analysis data when a file is uploaded
    @app.callback(
        Output('current-analysis-store', 'children'),
        [Input('upload-data', 'contents'),
         Input('upload-data-tx', 'contents')],
        [State('upload-data', 'filename'),
         State('upload-data-tx', 'filename')]
    )
    def store_current_analysis(single_contents, tx_contents, single_filename, tx_filename):
        ctx = callback_context
        if not ctx.triggered:
            return None
            
        trigger_id = ctx.triggered[0]['prop_id'].split('.')[0]
        
        if trigger_id == 'upload-data' and single_contents:
            return json.dumps({
                'type': 'reflection',
                'filename': single_filename,
                'contents': single_contents
            })
        elif trigger_id == 'upload-data-tx' and tx_contents:
            return json.dumps({
                'type': 'transmission',
                'filename': tx_filename,
                'contents': tx_contents
            })
        return None

    # Controls the save analysis modal visibility
    @app.callback(
        Output('save-analysis-modal', 'style'),
        [Input('save-analysis-btn', 'n_clicks'),
        Input('close-save-modal', 'n_clicks'),
        Input('cancel-save-btn', 'n_clicks'),
        Input('confirm-save-btn', 'n_clicks')],
        [State('save-analysis-modal', 'style')],
        prevent_initial_call=True
    )
    def toggle_save_modal(save_clicks, close_clicks, cancel_clicks, confirm_clicks, current_style):
        ctx = callback_context
        if not ctx.triggered:
            return current_style or {'display': 'none'}
            
        button_id = ctx.triggered[0]['prop_id'].split('.')[0]
        
        if button_id == 'save-analysis-btn' and save_clicks:
            return {'display': 'block'}
        elif button_id in ['close-save-modal', 'cancel-save-btn', 'confirm-save-btn']:
            return {'display': 'none'}
        else:
            return current_style or {'display': 'none'}

    # Populates project dropdown
    @app.callback(
        Output('project-dropdown', 'options'),
        Input('save-analysis-modal', 'style'),
        State('session-store', 'data')
    )
    def update_project_dropdown(modal_style, session_data):
        if modal_style.get('display') == 'block' and session_data and session_data.get('loggedIn'):
            from .database import get_user_projects
            user_id = session_data.get('userId')
            if not user_id:
                return []
            
            user_projects = get_user_projects(user_id)
            return [{'label': p['name'], 'value': p['id']} for p in user_projects]
        return []

    # Toggles save option fields visibility
    @app.callback(
        [Output('new-project-fields', 'style'),
         Output('existing-project-field', 'style'),
         Output('current-project-field', 'style')],
        Input('save-option', 'value')
    )
    def toggle_save_fields(option):
        if option == 'new':
            return {'display': 'block'}, {'display': 'none'}, {'display': 'none'}
        elif option == 'existing':
            return {'display': 'none'}, {'display': 'block'}, {'display': 'none'}
        else:  
            return {'display': 'none'}, {'display': 'none'}, {'display': 'block'}

    @app.callback(
    [Output('save-result', 'children'),
    Output('current-project-store', 'data')],
    Input('confirm-save-btn', 'n_clicks'),
    [State('save-option', 'value'),
    State('project-name-input', 'value'),
    State('project-description-input', 'value'),
    State('project-dropdown', 'value'),
    State('current-project-store', 'data'),
    State('current-analysis-store', 'children'),
    State('open-after-save', 'value'),
    State('session-store', 'data')],
    prevent_initial_call=True
    )
    def save_analysis_and_update_store(n_clicks, save_option, project_name, project_description, 
                            project_id, current_project, analysis_json, open_after_save, session_data):
        if not n_clicks or not analysis_json or not session_data or not session_data.get('loggedIn'):
            return None, current_project or None
            
        try:
            analysis_data = json.loads(analysis_json)
            user_id = session_data.get('userId')
            open_project = open_after_save and 'open' in open_after_save
            
            import time
            import uuid
            analysis_id = f"{int(time.time())}_{uuid.uuid4().hex[:8]}"
            
            analysis_data['date'] = datetime.datetime.now().isoformat()
            
            target_project_id = None
            updated_project_store = current_project
            
            if save_option == 'new':
                if not project_name:
                    return "Project name is required", current_project
                    
                from .database import create_project
                
                target_project_id = create_project(
                    user_id,
                    project_name,
                    project_description or "",
                    {'analyses': {analysis_id: analysis_data}}  # Store in 'analyses' dict with unique ID
                )
                
                updated_project_store = {
                    'id': target_project_id,
                    'name': project_name,
                    'description': project_description or ""
                }
                
                if open_project:
                    return dcc.Location(id='redirect-to-project', 
                                    pathname=f'/projects/{target_project_id}', 
                                    refresh=True), updated_project_store
                else:
                    return "Analysis saved to new project successfully", updated_project_store
                    
            elif save_option == 'existing':
                if not project_id:
                    return "Please select a project", current_project
                
                target_project_id = project_id
                
                from .database import get_project, update_project
                project_info = get_project(project_id)
                
                project_data = project_info.get('data', {})
                
                if not isinstance(project_data, dict):
                    project_data = {}
                    
                if 'analyses' not in project_data:
                    project_data['analyses'] = {}
                
                project_data['analyses'][analysis_id] = analysis_data
                
                project_data['analysis'] = analysis_data
                
                update_project(
                    project_id,
                    data=project_data
                )
                
                updated_project_store = {
                    'id': project_id,
                    'name': project_info.get('name', ''),
                    'description': project_info.get('description', '')
                }
                
                if open_project:
                    return dcc.Location(id='redirect-to-project', 
                                    pathname=f'/projects/{project_id}', 
                                    refresh=True), updated_project_store
                else:
                    return "Analysis saved to existing project successfully", updated_project_store
                    
            else: 
                if not current_project or not current_project.get('id'):
                    return "No current project selected", current_project
                    
                target_project_id = current_project['id']
                
                from .database import get_project, update_project
                project_info = get_project(target_project_id)
                
                project_data = project_info.get('data', {})
                
                if not isinstance(project_data, dict):
                    project_data = {}
                    
                if 'analyses' not in project_data:
                    project_data['analyses'] = {}
                
                project_data['analyses'][analysis_id] = analysis_data
                
                project_data['analysis'] = analysis_data
                
                update_project(
                    target_project_id,
                    data=project_data
                )
                
                if open_project:
                    return dcc.Location(id='redirect-to-project', 
                                    pathname=f'/projects/{target_project_id}', 
                                    refresh=True), current_project
                else:
                    return "Analysis saved to current project successfully", current_project
                    
        except Exception as e:
            print(f"Error saving analysis: {str(e)}")
            return f"Error saving analysis: {str(e)}", current_project

        return None, current_project

    # Updates project info in save modal
    @app.callback(
        [Output('current-project-info', 'children'),
         Output('save-option', 'value')],
        Input('save-analysis-modal', 'style'),
        State('current-project-store', 'data')
    )
    def update_current_project_info(modal_style, current_project_data):
        if modal_style.get('display') == 'block':
            if current_project_data and current_project_data.get('id'):
                project_name = current_project_data.get('name', 'Unnamed Project')
                project_desc = current_project_data.get('description', '')
                return [
                    html.Strong(f"Project: {project_name}"),
                    html.P(project_desc) if project_desc else None,
                ], 'current'
        
        return ["No current project selected"], 'new'
    
    # Loads analysis data from project
    @app.callback(
        [Output('upload-data', 'contents'),
        Output('upload-data', 'filename'),
        Output('upload-data-tx', 'contents'),
        Output('upload-data-tx', 'filename')],
        [Input('url', 'search')],
        [State('current-project-store', 'data')]
    )
    def load_analysis_from_project(search, current_project):
        if search and '?' in search:
            try:
                from urllib.parse import parse_qs
                params = parse_qs(search.lstrip('?'))
                
                project_id = int(params.get('project', [''])[0])
                analysis_id = params.get('analysis', ['default'])[0]
                
                if project_id:
                    from .database import get_project
                    project = get_project(project_id)
                    
                    if project and 'data' in project:
                        analysis = None
                        
                        if 'analysis' in project['data'] and analysis_id == 'default':
                            analysis = project['data']['analysis']
                        elif 'analyses' in project['data']:
                            if analysis_id in project['data']['analyses']:
                                analysis = project['data']['analyses'][analysis_id]
                            elif 'default' in project['data']['analyses'] and analysis_id == 'default':
                                analysis = project['data']['analyses']['default']
                        
                        if analysis:
                            analysis_type = analysis.get('type')
                            if analysis_type == 'reflection':
                                return analysis.get('contents'), analysis.get('filename'), None, None
                            elif analysis_type == 'transmission':
                                return None, None, analysis.get('contents'), analysis.get('filename')
                    
            except Exception as e:
                print(f"Error loading analysis: {str(e)}")
        
        return None, None, None, None


    # Updates session store from Flask session
    @app.callback(
        Output('session-store', 'data'),
        Input('session-refresh', 'n_intervals')
    )
    def update_session_store(n_intervals):
        try:
            if 'user' in session:
                return {
                    'loggedIn': True,
                    'username': session['user'].get('name', session['user'].get('preferred_username', 'User')),
                    'userId': session['user'].get('sub'),
                    'timestamp': n_intervals or 0
                }
        except Exception as e:
            print(f"Session store error: {str(e)}")
        
        return {'loggedIn': False}

    # Updates user name in header
    @app.callback(
        Output('user-name-display', 'children'),
        Input('session-store', 'data')
    )
    def update_user_name(session_data):
        if session_data and session_data.get('loggedIn'):
            username = session_data.get('username', 'User')
            return username
        return 'User'  # Fallback if session not loaded yet
    
    # Renders project controls
    @app.callback(
        Output('project-controls-container', 'children'),
        Input('session-store', 'data')
    )
    def render_project_controls(session_data):
        if not session_data or not session_data.get('loggedIn'):
            return html.Div()  
        
        username = session_data.get('username', 'User')
        
        return html.Div([
            html.Div([
                html.Span(f"Welcome, {username}!", className="welcome-message"),
            ], className="user-welcome"),
            html.Div([
                html.Button("Manage Projects & Account", id="new-project-btn", className="action-button"),
                html.Button("Save Analysis", id="save-analysis-btn", className="action-button"),
            ], className="project-actions"),
            html.Div(id='current-analysis-store', style={'display': 'none'})
        ], className="project-controls")
    
    @app.callback(
        Output("current-year", "children"),
        Input("current-year", "id")
    )
    def update_year(dummy):
        return datetime.datetime.now().year
    
    # Processes reflection analysis data
    @app.callback(
        [Output('file-info', 'children'),
         Output('resonant-info', 'children'),
         Output('s-parameter-plot', 'figure'),
         Output('impedance-plot', 'figure'),
         Output('group-delay-plot', 'figure'),
         Output('mode-selector-container', 'style'),
         Output('mode-selector', 'options'),
         Output('reflection-analysis-key', 'data')],
        [Input('upload-data', 'contents'),
         Input('settings-store', 'data')],
        State('upload-data', 'filename')
    )
    def update_output(contents, settings_data, filename):
        outputs = build_reflection_analysis_view(contents, filename, settings_data)
        cache_key = outputs[-1]
        if cache_key:
            session['current_result_context'] = {'type': 'reflection', 'cache_key': cache_key}
        return outputs

    # Shows detailed mode analysis
    @app.callback(
        [Output('mode-details', 'children'),
        Output('mode-details', 'style')],
        [Input('mode-selector', 'value'),
        Input('reflection-analysis-key', 'data')]
    )
    def update_mode_details(selected_mode_idx, cache_key):
        return build_reflection_mode_details(selected_mode_idx, cache_key)
    
    # Processes transmission analysis data
    @app.callback(
        [Output('file-info-tx', 'children'),
        Output('transmission-info', 'style'),
        Output('tx-resonant-info', 'children'),
        Output('tx-parameter-plot', 'figure'),
        Output('tx-s21-plot', 'figure'),
        Output('tx-group-delay-plot', 'figure'),
        Output('tx-s11-s22-plot', 'figure'),
        Output('tx-mode-selector-container', 'style'),
        Output('tx-mode-selector', 'options'),
        Output('transmission-analysis-key', 'data')],
        [Input('upload-data-tx', 'contents'),
         Input('settings-store', 'data')],
        [State('upload-data-tx', 'filename')]
    )
    
    def update_tx_output(contents, settings_data, filename):
        outputs = build_transmission_analysis_view(contents, filename, settings_data)
        cache_key = outputs[-1]
        if cache_key:
            session['current_result_context'] = {'type': 'transmission', 'cache_key': cache_key}
        return outputs
    

    # Shows detailed transmission mode analysis
    @app.callback(
        [Output('tx-mode-details', 'children'),
        Output('tx-mode-details', 'style')],
        [Input('tx-mode-selector', 'value'),
        Input('transmission-analysis-key', 'data')]
    )
    def update_tx_mode_details(selected_mode_idx, cache_key):
        return build_transmission_mode_details(selected_mode_idx, cache_key)
 
    # Compares two uploads for reflection analysis
    @app.callback(
        [Output('file1-info', 'children'),
         Output('file2-info', 'children'),
         Output('comparison-summary', 'children'),
         Output('comparison-s-plot', 'figure'),
         Output('comparison-impedance-plot', 'figure'),
         Output('comparison-analysis-keys', 'data')],
        [Input('upload-data-1', 'contents'),
         Input('upload-data-2', 'contents'),
         Input('settings-store', 'data')],
        [State('upload-data-1', 'filename'),
         State('upload-data-2', 'filename')]
    )
    def update_comparison(contents1, contents2, settings_data, filename1, filename2):
        outputs = build_comparison_view(contents1, contents2, filename1, filename2, settings_data)
        comparison_keys = outputs[-1]
        if comparison_keys:
            session['current_result_context'] = {'type': 'comparison', 'cache_keys': comparison_keys}
        return outputs

    @app.callback(
        [Output('benchmark-file-info', 'children'),
         Output('benchmark-analysis-key', 'data'),
         Output('benchmark-file-id', 'value')],
        [Input('benchmark-upload', 'contents'),
         Input('benchmark-analysis-type', 'value'),
         Input('settings-store', 'data')],
        [State('benchmark-upload', 'filename'),
         State('benchmark-file-id', 'value')]
    )
    def update_benchmark_analysis(contents, analysis_type, settings_data, filename, current_file_id):
        file_info, cache_key = build_benchmark_labeling_analysis(contents, filename, analysis_type, settings_data)
        ctx = callback_context
        trigger_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else None

        if trigger_id == 'benchmark-upload' and filename:
            next_file_id = filename
        elif (not current_file_id) and filename:
            next_file_id = filename
        else:
            next_file_id = dash.no_update

        return file_info, cache_key, next_file_id

    @app.callback(
        Output('benchmark-annotation-plot', 'figure'),
        [Input('benchmark-analysis-key', 'data'),
         Input('benchmark-annotation-rows', 'data'),
         Input('benchmark-file-id', 'value')],
        [State('benchmark-analysis-type', 'value'),
         State('benchmark-upload', 'filename')]
    )
    def update_benchmark_plot(cache_key, rows, file_id, analysis_type, source_filename):
        if not cache_key:
            return go.Figure()

        result = get_cached_analysis(cache_key)
        if result is None:
            fig = go.Figure()
            fig.add_annotation(
                text="Cached labeling analysis expired. Re-upload the file to continue.",
                x=0.5,
                y=0.5,
                xref="paper",
                yref="paper",
                showarrow=False,
            )
            fig.update_layout(template="plotly_white", height=400)
            return fig

        relevant_rows = filter_annotation_rows(rows, analysis_type, file_id=file_id, source_filename=source_filename)
        return create_benchmark_annotation_plot(result, relevant_rows)

    @app.callback(
        [Output('benchmark-selected-point', 'data'),
         Output('benchmark-click-summary', 'children')],
        [Input('benchmark-annotation-plot', 'clickData'),
         Input('benchmark-analysis-key', 'data')]
    )
    def update_benchmark_click_selection(click_data, cache_key):
        ctx = callback_context
        trigger_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else None

        if not cache_key:
            return None, build_benchmark_click_summary(None)

        if trigger_id == 'benchmark-analysis-key':
            return None, build_benchmark_click_summary(None)

        if not click_data or not click_data.get("points"):
            return dash.no_update, dash.no_update

        clicked_freq_mhz = click_data["points"][0].get("x")
        if clicked_freq_mhz is None:
            return dash.no_update, dash.no_update

        result = get_cached_analysis(cache_key)
        if result is None:
            return None, html.Div("Cached labeling analysis expired. Re-upload the file to continue.")

        selected_point = resolve_annotation_selection(result, clicked_freq_mhz)
        return selected_point, build_benchmark_click_summary(selected_point)

    @app.callback(
        [Output('benchmark-annotation-rows', 'data'),
         Output('benchmark-row-status', 'children')],
        [Input('benchmark-add-row-btn', 'n_clicks'),
         Input('benchmark-remove-last-btn', 'n_clicks'),
         Input('benchmark-clear-rows-btn', 'n_clicks')],
        [State('benchmark-annotation-rows', 'data'),
         State('benchmark-selected-point', 'data'),
         State('benchmark-file-id', 'value'),
         State('benchmark-upload', 'filename'),
         State('benchmark-labeler', 'value'),
         State('benchmark-review-status', 'value'),
         State('benchmark-mode-label', 'value'),
         State('benchmark-is-valid', 'value'),
         State('benchmark-q-loaded', 'value'),
         State('benchmark-notes', 'value')],
        prevent_initial_call=True
    )
    def update_benchmark_rows(
        add_clicks,
        remove_clicks,
        clear_clicks,
        rows,
        selected_point,
        file_id,
        source_filename,
        labeler,
        review_status,
        mode_label,
        is_valid_value,
        q_loaded,
        notes,
    ):
        ctx = callback_context
        trigger_id = ctx.triggered[0]['prop_id'].split('.')[0] if ctx.triggered else None
        rows = rows or []

        if trigger_id == 'benchmark-clear-rows-btn':
            return [], "Cleared all benchmark rows."

        if trigger_id == 'benchmark-remove-last-btn':
            if not rows:
                return [], "No benchmark rows to remove."
            return rows[:-1], f"Removed last row. {len(rows) - 1} rows remain."

        if trigger_id == 'benchmark-add-row-btn':
            if not selected_point:
                return dash.no_update, "Click a plot position before adding a CSV row."
            try:
                updated_rows = add_annotation_row(
                    rows,
                    selected_point,
                    file_id=file_id,
                    source_filename=source_filename,
                    labeler=labeler,
                    review_status=review_status,
                    mode_label=mode_label,
                    is_valid_value=is_valid_value,
                    q_loaded=q_loaded,
                    notes=notes,
                )
            except Exception as exc:
                return dash.no_update, f"Failed to add benchmark row: {exc}"
            return (
                updated_rows,
                f"Added {selected_point['freq_mhz']:.4f} MHz for {file_id or source_filename or 'current file'}. "
                f"{len(updated_rows)} rows queued.",
            )

        return dash.no_update, dash.no_update

    @app.callback(
        Output('benchmark-annotation-table', 'children'),
        Input('benchmark-annotation-rows', 'data')
    )
    def render_benchmark_rows(rows):
        return build_benchmark_annotation_table(rows)

    @app.callback(
        Output('benchmark-download', 'data'),
        Input('benchmark-download-btn', 'n_clicks'),
        State('benchmark-annotation-rows', 'data'),
        prevent_initial_call=True
    )
    def download_benchmark_rows(n_clicks, rows):
        if not n_clicks or not rows:
            return dash.no_update
        timestamp = datetime.datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        return {
            "content": annotation_rows_to_csv(rows),
            "filename": f"benchmark_annotations_{timestamp}.csv",
            "type": "text/csv",
        }

    @app.callback(
        Output('_new-project-redirect', 'children'),
        Input('new-project-btn', 'n_clicks'),
        prevent_initial_call=True
    )
    def redirect_to_projects(n_clicks):
        if n_clicks:
            return dcc.Location(id='redirect-to-projects', pathname='/projects', refresh=True)
        return None
    
    # Settings Modal Controls
    @app.callback(
        Output('settings-modal', 'style'),
        [Input('open-settings-btn', 'n_clicks'),
         Input('close-settings-modal', 'n_clicks')],
        [State('settings-modal', 'style')],
        prevent_initial_call=True
    )
    def toggle_settings_modal(open_clicks, close_clicks, current_style):
        ctx = callback_context
        if not ctx.triggered:
            return current_style or {'display': 'none'}
            
        button_id = ctx.triggered[0]['prop_id'].split('.')[0]
        
        if button_id == 'open-settings-btn':
            print("🔧 Opening settings modal")
            return {'display': 'flex', 'align-items': 'flex-start', 'justify-content': 'center'}
        else:
            print("🔧 Closing settings modal")
            return {'display': 'none'}
    
    # Apply Settings
    @app.callback(
        [Output('settings-store', 'data'),
         Output('settings-status', 'children')],
        [Input('apply-settings-btn', 'n_clicks'),
         Input('reset-settings-btn', 'n_clicks')],
        [State('s11-threshold-slider', 'value'),
         State('s11-separation-input', 'value'),
         State('s11-smoothing-slider', 'value'),
         State('s21-threshold-slider', 'value'),
         State('s21-separation-input', 'value'),
         State('s11-s22-threshold-slider', 'value'),
         State('z0-selection', 'value')],
        prevent_initial_call=True
    )
    def apply_settings(apply_clicks, reset_clicks, s11_thresh, s11_sep, s11_smooth,
                      s21_thresh, s21_sep, s11_s22_thresh, z0):
        ctx = callback_context
        if not ctx.triggered:
            return dash.no_update, ""
            
        button_id = ctx.triggered[0]['prop_id'].split('.')[0]
        
        if button_id == 'reset-settings-btn':
            # Reset to defaults
            settings = {
                's11_threshold': 40,
                's11_separation': 0.02,
                's11_smoothing': 2.0,
                's21_threshold': 20,
                's21_separation': 0.02,
                's11_s22_threshold': 0.5,
                'z0': 'auto'
            }
            return settings, "✓ Settings reset to defaults"
        
        elif button_id == 'apply-settings-btn':
            settings = {
                's11_threshold': s11_thresh,
                's11_separation': s11_sep,
                's11_smoothing': s11_smooth,
                's21_threshold': s21_thresh,
                's21_separation': s21_sep,
                's11_s22_threshold': s11_s22_thresh,
                'z0': z0
            }
            return settings, "✓ Settings applied successfully"
        
        return dash.no_update, ""
    
    # Load Settings into Modal
    @app.callback(
        [Output('s11-threshold-slider', 'value'),
         Output('s11-separation-input', 'value'),
         Output('s11-smoothing-slider', 'value'),
         Output('s21-threshold-slider', 'value'),
         Output('s21-separation-input', 'value'),
         Output('s11-s22-threshold-slider', 'value'),
         Output('z0-selection', 'value')],
        Input('settings-modal', 'style'),
        State('settings-store', 'data')
    )
    def load_settings(modal_style, settings):
        if settings:
            return (
                settings.get('s11_threshold', 40),
                settings.get('s11_separation', 0.02),
                settings.get('s11_smoothing', 2.0),
                settings.get('s21_threshold', 20),
                settings.get('s21_separation', 0.02),
                settings.get('s11_s22_threshold', 0.5),
                settings.get('z0', 'auto')
            )
        return 40, 0.02, 2.0, 20, 0.02, 0.5, 'auto'

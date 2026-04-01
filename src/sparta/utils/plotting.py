import os

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def _modes(result):
    return result.get("modes", result.get("resonant_info", []))


def _mode_indices(result):
    if "mode_indices" in result:
        return np.asarray(result["mode_indices"], dtype=int)
    return np.array([mode["index"] for mode in _modes(result)], dtype=int)


def _freq_mhz(result):
    return np.asarray(result["freq_hz"], dtype=float) / 1e6


def _downsample_xy(x, y, max_points=2000):
    x = np.asarray(x)
    y = np.asarray(y)
    if len(x) <= max_points:
        return x, y

    bucket_size = int(np.ceil(len(x) / max_points))
    kept_x = []
    kept_y = []
    for start in range(0, len(x), bucket_size):
        end = min(len(x), start + bucket_size)
        x_bucket = x[start:end]
        y_bucket = y[start:end]
        if len(x_bucket) == 0:
            continue
        if len(x_bucket) <= 2:
            kept_x.extend(x_bucket.tolist())
            kept_y.extend(y_bucket.tolist())
            continue
        min_index = int(np.argmin(y_bucket))
        max_index = int(np.argmax(y_bucket))
        ordered = sorted({0, len(x_bucket) - 1, min_index, max_index})
        kept_x.extend(x_bucket[ordered].tolist())
        kept_y.extend(y_bucket[ordered].tolist())
    return np.asarray(kept_x), np.asarray(kept_y)


def _scattergl_trace(x, y, **kwargs):
    x_plot, y_plot = _downsample_xy(x, y)
    return go.Scattergl(x=x_plot, y=y_plot, **kwargs)


def create_s_parameter_plot(result):
    freq_mhz = _freq_mhz(result)
    mode_indices = _mode_indices(result)
    fig = go.Figure()
    fig.add_trace(
        _scattergl_trace(
            freq_mhz,
            result["s11_db"],
            mode="lines",
            name="S11",
        )
    )
    if len(mode_indices) > 0:
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[mode_indices],
                y=result["s11_db"][mode_indices],
                mode="markers",
                marker=dict(size=10, color="red"),
                name="Resonant Modes",
            )
        )
    fig.update_layout(
        title="S11 Parameter with Resonant Modes",
        xaxis_title="Frequency (MHz)",
        yaxis_title="S11 (dB)",
        legend=dict(y=0.99, x=0.01),
        template="plotly_white",
        height=500,
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def create_impedance_plot(result):
    freq_mhz = _freq_mhz(result)
    impedance = result["impedance"]
    mode_indices = _mode_indices(result)
    fig = make_subplots(
        rows=2,
        cols=1,
        subplot_titles=("Impedance Magnitude", "Real and Imaginary Components"),
    )
    fig.add_trace(
        _scattergl_trace(freq_mhz, np.abs(impedance), mode="lines", name="|Z|"),
        row=1,
        col=1,
    )
    fig.add_trace(
        _scattergl_trace(freq_mhz, np.real(impedance), mode="lines", name="Real(Z)"),
        row=2,
        col=1,
    )
    fig.add_trace(
        _scattergl_trace(freq_mhz, np.imag(impedance), mode="lines", name="Imag(Z)"),
        row=2,
        col=1,
    )
    for idx in mode_indices:
        x_value = freq_mhz[idx]
        fig.add_vline(x=x_value, line_dash="dash", line_color="green", row=1, col=1)
        fig.add_vline(x=x_value, line_dash="dash", line_color="green", row=2, col=1)
    fig.update_layout(
        height=700,
        template="plotly_white",
        xaxis_title="Frequency (MHz)",
        xaxis2_title="Frequency (MHz)",
        yaxis_title="Impedance Magnitude (Ohm)",
        yaxis2_title="Impedance (Ohm)",
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def create_detailed_mode_plots(result, mode_idx, start_idx, end_idx):
    freq_mhz = _freq_mhz(result)
    s = result["s"]
    impedance = result["impedance"]
    window = slice(start_idx, end_idx + 1)
    fig = make_subplots(
        rows=3,
        cols=2,
        subplot_titles=("S11 Magnitude (dB)", "Impedance Components", "S11 Phase", "Smith Chart", "Group Delay", ""),
        specs=[[{}, {}], [{}, {}], [{"colspan": 2}, None]],
    )
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=result["s11_db"][window], mode="lines", name="S11 (dB)"),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=[freq_mhz[mode_idx]],
            y=[result["s11_db"][mode_idx]],
            mode="markers",
            marker=dict(size=10, color="red"),
            name="Resonance",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=np.real(impedance[window]), mode="lines", name="Real(Z)"),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=np.imag(impedance[window]), mode="lines", name="Imag(Z)"),
        row=1,
        col=2,
    )
    fig.add_vline(x=freq_mhz[mode_idx], line_dash="dash", line_color="red", row=1, col=2)
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=result["s11_phase"][window], mode="lines", name="S11 Phase", line=dict(color="purple")),
        row=2,
        col=1,
    )
    fig = create_smith_chart_plot(fig, s[window, 0, 0], row=2, col=2, name="S11")
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=result["s11_group_delay"][window] * 1e9, mode="lines", name="S11 Group Delay", line=dict(color="blue")),
        row=3,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=[freq_mhz[mode_idx]],
            y=[result["s11_group_delay"][mode_idx] * 1e9],
            mode="markers",
            marker=dict(size=12, color="red"),
            name="Resonance Point",
        ),
        row=3,
        col=1,
    )
    fig.update_xaxes(title="Frequency (MHz)", row=1, col=1)
    fig.update_xaxes(title="Frequency (MHz)", row=1, col=2)
    fig.update_xaxes(title="Frequency (MHz)", row=2, col=1)
    fig.update_xaxes(title="Real", row=2, col=2)
    fig.update_xaxes(title="Frequency (MHz)", row=3, col=1)
    fig.update_yaxes(title="S11 (dB)", row=1, col=1)
    fig.update_yaxes(title="Impedance (Ohm)", row=1, col=2)
    fig.update_yaxes(title="Phase (degrees)", row=2, col=1)
    fig.update_yaxes(title="Imaginary", row=2, col=2)
    fig.update_yaxes(title="Group Delay (ns)", row=3, col=1)
    fig.update_layout(
        height=900,
        template="plotly_white",
        showlegend=True,
        legend=dict(orientation="h", y=1.1, x=0.5, xanchor="center"),
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def create_tx_s11_s22_plot(result):
    freq_mhz = _freq_mhz(result)
    modes = _modes(result)
    fig = go.Figure()
    fig.add_trace(_scattergl_trace(freq_mhz, result["s11_db"], mode="lines", name="S11"))
    fig.add_trace(
        _scattergl_trace(
            freq_mhz,
            result["s22_db"],
            mode="lines",
            name="S22",
            line=dict(color="green", dash="dash"),
        )
    )
    valid_indices = [mode["index"] for mode in modes if mode.get("is_valid")]
    invalid_indices = [mode["index"] for mode in modes if not mode.get("is_valid")]
    if valid_indices:
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[valid_indices],
                y=result["s11_db"][valid_indices],
                mode="markers",
                marker=dict(size=10, color="blue"),
                name="Valid Modes (S11)",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[valid_indices],
                y=result["s22_db"][valid_indices],
                mode="markers",
                marker=dict(size=10, color="darkgreen"),
                name="Valid Modes (S22)",
            )
        )
    if invalid_indices:
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[invalid_indices],
                y=result["s11_db"][invalid_indices],
                mode="markers",
                marker=dict(size=8, color="red", symbol="x"),
                name="Invalid Modes (S11)",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[invalid_indices],
                y=result["s22_db"][invalid_indices],
                mode="markers",
                marker=dict(size=8, color="darkred", symbol="x"),
                name="Invalid Modes (S22)",
            )
        )
    fig.update_layout(
        title="S11 vs S22 with Resonant Modes",
        xaxis_title="Frequency (MHz)",
        yaxis_title="Magnitude (dB)",
        legend=dict(y=0.99, x=0.01),
        template="plotly_white",
        height=500,
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def create_tx_parameter_plot(result):
    freq_mhz = _freq_mhz(result)
    mode_indices = _mode_indices(result)
    fig = go.Figure()
    fig.add_trace(
        _scattergl_trace(
            freq_mhz,
            result["s21_db"],
            mode="lines",
            name="S21",
            line=dict(color="red"),
        )
    )
    if len(mode_indices) > 0:
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[mode_indices],
                y=result["s21_db"][mode_indices],
                mode="markers",
                marker=dict(size=10, color="blue"),
                name="Resonant Modes",
            )
        )
    fig.update_layout(
        title="S21 with Transmission Resonant Modes",
        xaxis_title="Frequency (MHz)",
        yaxis_title="Magnitude (dB)",
        legend=dict(y=0.99, x=0.01),
        template="plotly_white",
        height=500,
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def create_tx_s21_detail_plot(result):
    freq_mhz = _freq_mhz(result)
    modes = _modes(result)
    valid_indices = [mode["index"] for mode in modes if mode.get("is_valid")]
    invalid_indices = [mode["index"] for mode in modes if not mode.get("is_valid")]
    fig = go.Figure()
    fig.add_trace(
        _scattergl_trace(
            freq_mhz,
            result["s21_db"],
            mode="lines",
            name="S21",
            line=dict(color="red"),
        )
    )
    if valid_indices:
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[valid_indices],
                y=result["s21_db"][valid_indices],
                mode="markers",
                marker=dict(size=10, color="green"),
                name="Valid Modes",
            )
        )
    if invalid_indices:
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[invalid_indices],
                y=result["s21_db"][invalid_indices],
                mode="markers",
                marker=dict(size=10, color="red"),
                name="Invalid Modes",
            )
        )
    fig.update_layout(
        title="S21 Parameter with Mode Validation",
        xaxis_title="Frequency (MHz)",
        yaxis_title="S21 (dB)",
        legend=dict(y=0.99, x=0.01),
        template="plotly_white",
        height=500,
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def create_benchmark_annotation_plot(result, annotation_rows=None):
    freq_mhz = _freq_mhz(result)
    analysis_type = result.get("analysis_type", "reflection")
    fig = go.Figure()

    if analysis_type == "transmission":
        valid_indices = [mode["index"] for mode in _modes(result) if mode.get("is_valid", True)]
        invalid_indices = [mode["index"] for mode in _modes(result) if not mode.get("is_valid", True)]
        fig.add_trace(
            go.Scattergl(
                x=freq_mhz,
                y=result["s21_db"],
                mode="lines",
                name="S21",
                line=dict(color="#c0392b", width=2),
            )
        )
        if valid_indices:
            fig.add_trace(
                go.Scatter(
                    x=freq_mhz[valid_indices],
                    y=result["s21_db"][valid_indices],
                    mode="markers",
                    marker=dict(size=10, color="#1f7a1f"),
                    name="Detected Valid Modes",
                )
            )
        if invalid_indices:
            fig.add_trace(
                go.Scatter(
                    x=freq_mhz[invalid_indices],
                    y=result["s21_db"][invalid_indices],
                    mode="markers",
                    marker=dict(size=10, color="#b30000", symbol="x"),
                    name="Detected Invalid Modes",
                )
            )
        yaxis_title = "S21 (dB)"
        title = "Benchmark Labeling: Click S21 Positions"
    else:
        mode_indices = _mode_indices(result)
        fig.add_trace(
            go.Scattergl(
                x=freq_mhz,
                y=result["s11_db"],
                mode="lines",
                name="S11",
                line=dict(color="#0033a0", width=2),
            )
        )
        if len(mode_indices) > 0:
            fig.add_trace(
                go.Scatter(
                    x=freq_mhz[mode_indices],
                    y=result["s11_db"][mode_indices],
                    mode="markers",
                    marker=dict(size=10, color="#d35400"),
                    name="Detected Modes",
                )
            )
        yaxis_title = "S11 (dB)"
        title = "Benchmark Labeling: Click S11 Positions"

    if annotation_rows:
        x_values = [float(row["freq_mhz"]) for row in annotation_rows if row.get("freq_mhz") is not None]
        y_values = [float(row["selected_y_db"]) for row in annotation_rows if row.get("selected_y_db") is not None]
        if x_values and len(x_values) == len(y_values):
            fig.add_trace(
                go.Scatter(
                    x=x_values,
                    y=y_values,
                    mode="markers",
                    marker=dict(size=12, color="#f4b400", symbol="diamond"),
                    name="CSV Labels",
                )
            )

    fig.update_layout(
        title=title,
        xaxis_title="Frequency (MHz)",
        yaxis_title=yaxis_title,
        template="plotly_white",
        height=540,
        margin=dict(l=60, r=30, t=80, b=60),
        hovermode="closest",
        clickmode="event+select",
        legend=dict(y=0.99, x=0.01),
    )
    return fig


def create_smith_chart_plot(fig, s_data, row=None, col=None, name="S-Parameter", line_dash=None):
    theta = np.linspace(0, 2 * np.pi, 200)
    unit_circle_x = np.cos(theta)
    unit_circle_y = np.sin(theta)
    trace_line = dict(color="blue" if line_dash is None else "green", dash=line_dash)

    if row is None or col is None:
        chart = go.Figure()
        chart.add_trace(go.Scatter(x=unit_circle_x, y=unit_circle_y, mode="lines", line=dict(color="lightgray")))
        chart.add_trace(
            go.Scatter(
                x=np.real(s_data),
                y=np.imag(s_data),
                mode="lines+markers",
                line=trace_line,
                marker=dict(size=4),
                name=name,
            )
        )
        chart.update_layout(
            title=f"{name} Smith Chart",
            xaxis=dict(range=[-1.1, 1.1], showticklabels=False, showgrid=False, title="Real"),
            yaxis=dict(range=[-1.1, 1.1], showticklabels=False, showgrid=False, title="Imaginary", scaleanchor="x"),
            width=500,
            height=500,
            template="plotly_white",
        )
        return chart

    fig.add_trace(
        go.Scatter(
            x=unit_circle_x,
            y=unit_circle_y,
            mode="lines",
            line=dict(color="lightgray", width=1),
            hoverinfo="skip",
            showlegend=False,
        ),
        row=row,
        col=col,
    )
    fig.add_trace(
        go.Scatter(
            x=np.real(s_data),
            y=np.imag(s_data),
            mode="lines+markers",
            line=trace_line,
            marker=dict(size=4),
            name=name,
        ),
        row=row,
        col=col,
    )
    fig.update_xaxes(range=[-1.1, 1.1], showticklabels=False, showgrid=False, title="Real", row=row, col=col)
    fig.update_yaxes(
        range=[-1.1, 1.1],
        showticklabels=False,
        showgrid=False,
        title="Imaginary",
        scaleanchor=f"x{(row - 1) * 2 + col}",
        row=row,
        col=col,
    )
    return fig


def save_plot_as_image(fig, filename, format="png"):
    output_dir = os.path.join("static", "output")
    os.makedirs(output_dir, exist_ok=True)
    file_path = os.path.join(output_dir, f"{filename}.{format}")
    try:
        fig.write_image(file_path, format=format)
        return file_path
    except Exception:
        return None


def create_tx_mode_details(result, mode_idx, start_idx, end_idx):
    freq_mhz = _freq_mhz(result)
    s = result["s"]
    window = slice(start_idx, end_idx + 1)
    mode_info = next((mode for mode in _modes(result) if mode["index"] == mode_idx), None)
    fig = make_subplots(
        rows=3,
        cols=2,
        subplot_titles=("S21 Magnitude", "S-Parameters Phase", "S21 Detail", "S11 & S22 Magnitude", "Smith Chart", ""),
        specs=[[{}, {}], [{}, {}], [{}, {}]],
    )
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=result["s21_db"][window], mode="lines", name="S21", line=dict(color="red")),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=[freq_mhz[mode_idx]],
            y=[result["s21_db"][mode_idx]],
            mode="markers",
            marker=dict(size=10, color="blue"),
            name="S21 Resonance",
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=result["s21_phase"][window], mode="lines", name="S21 Phase", line=dict(color="red")),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Scatter(
            x=[freq_mhz[mode_idx]],
            y=[result["s21_phase"][mode_idx]],
            mode="markers",
            marker=dict(size=10, color="purple"),
            name="Phase at Resonance",
        ),
        row=1,
        col=2,
    )
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=result["s21_db"][window], mode="lines", name="S21 Detail", line=dict(color="red")),
        row=2,
        col=1,
    )
    peak_value = result["s21_db"][mode_idx]
    fig.add_hline(y=peak_value - 3.0, line_dash="dash", line_color="orange", row=2, col=1)
    fig.add_trace(
        go.Scatter(x=[freq_mhz[mode_idx]], y=[peak_value], mode="markers", marker=dict(size=10, color="blue"), name="Peak"),
        row=2,
        col=1,
    )
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=result["s11_db"][window], mode="lines", name="S11", line=dict(color="blue")),
        row=2,
        col=2,
    )
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=result["s22_db"][window], mode="lines", name="S22", line=dict(color="green")),
        row=2,
        col=2,
    )
    fig = create_smith_chart_plot(fig, s[window, 0, 0], row=3, col=1, name="S11")
    fig = create_smith_chart_plot(fig, s[window, 1, 1], row=3, col=1, name="S22", line_dash="dot")
    if "s21_group_delay" in result:
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[window],
                y=result["s21_group_delay"][window] * 1e9,
                mode="lines",
                name="S21 Group Delay",
                line=dict(color="black"),
            ),
            row=3,
            col=2,
        )
        fig.add_trace(
            go.Scatter(
                x=[freq_mhz[mode_idx]],
                y=[result["s21_group_delay"][mode_idx] * 1e9],
                mode="markers",
                marker=dict(size=10, color="red"),
                name="Group Delay at Resonance",
            ),
            row=3,
            col=2,
        )
    if mode_info and not mode_info.get("is_valid", True):
        fig.add_annotation(
            xref="paper",
            yref="paper",
            x=0.98,
            y=0.98,
            text="Asymmetric mode",
            showarrow=False,
            font=dict(color="red"),
        )
    fig.update_layout(
        height=1000,
        width=1000,
        template="plotly_white",
        showlegend=True,
        legend=dict(orientation="h", y=1.08, x=0.5, xanchor="center"),
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def create_group_delay_plot(result, parameter="s21"):
    field_name = f"{parameter}_group_delay"
    fig = go.Figure()
    if field_name not in result:
        fig.add_annotation(text="Group delay data not available", x=0.5, y=0.5, xref="paper", yref="paper", showarrow=False)
        fig.update_layout(template="plotly_white", height=400, margin=dict(l=60, r=30, t=80, b=60))
        return fig

    freq_mhz = _freq_mhz(result)
    group_delay_ns = result[field_name] * 1e9
    mode_indices = _mode_indices(result)
    fig.add_trace(_scattergl_trace(freq_mhz, group_delay_ns, mode="lines", name="Group Delay"))
    if len(mode_indices) > 0:
        fig.add_trace(
            go.Scatter(
                x=freq_mhz[mode_indices],
                y=group_delay_ns[mode_indices],
                mode="markers",
                marker=dict(size=10, color="red"),
                name="Resonant Modes",
            )
        )
    fig.update_layout(
        title=f"{parameter.upper()} Group Delay",
        xaxis_title="Frequency (MHz)",
        yaxis_title="Group Delay (ns)",
        template="plotly_white",
        height=400,
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def add_group_delay_to_mode_details(fig, result, mode_idx, start_idx, end_idx, parameter="s11"):
    field_name = f"{parameter}_group_delay"
    if field_name not in result:
        return fig
    freq_mhz = _freq_mhz(result)
    window = slice(start_idx, end_idx + 1)
    group_delay_ns = result[field_name] * 1e9
    fig.add_trace(
        go.Scatter(x=freq_mhz[window], y=group_delay_ns[window], mode="lines", name=f"{parameter.upper()} Group Delay"),
        row=3,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=[freq_mhz[mode_idx]],
            y=[group_delay_ns[mode_idx]],
            mode="markers",
            marker=dict(size=12, color="red"),
            name="Resonance Point",
        ),
        row=3,
        col=1,
    )
    return fig


def create_comparison_s_plot(result1, result2, label1="File 1", label2="File 2"):
    freq1_mhz = _freq_mhz(result1)
    freq2_mhz = _freq_mhz(result2)
    mode_indices1 = _mode_indices(result1)
    mode_indices2 = _mode_indices(result2)
    fig = go.Figure()
    fig.add_trace(_scattergl_trace(freq1_mhz, result1["s11_db"], mode="lines", name=f"S11 - {label1}"))
    fig.add_trace(
        _scattergl_trace(
            freq2_mhz,
            result2["s11_db"],
            mode="lines",
            name=f"S11 - {label2}",
            line=dict(dash="dash"),
        )
    )
    if len(mode_indices1) > 0:
        fig.add_trace(
            go.Scatter(
                x=freq1_mhz[mode_indices1],
                y=result1["s11_db"][mode_indices1],
                mode="markers",
                marker=dict(size=10, color="red"),
                name=f"Modes - {label1}",
            )
        )
    if len(mode_indices2) > 0:
        fig.add_trace(
            go.Scatter(
                x=freq2_mhz[mode_indices2],
                y=result2["s11_db"][mode_indices2],
                mode="markers",
                marker=dict(size=10, color="blue"),
                name=f"Modes - {label2}",
            )
        )
    fig.update_layout(
        title="S11 Parameter Comparison",
        xaxis_title="Frequency (MHz)",
        yaxis_title="S11 (dB)",
        legend=dict(y=0.99, x=0.01),
        template="plotly_white",
        height=500,
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig


def create_comparison_impedance_plot(result1, result2, label1="File 1", label2="File 2"):
    freq1_mhz = _freq_mhz(result1)
    freq2_mhz = _freq_mhz(result2)
    impedance1 = result1["impedance"]
    impedance2 = result2["impedance"]
    fig = make_subplots(rows=2, cols=1, subplot_titles=("Impedance Magnitude Comparison", "Real Impedance Comparison"))
    fig.add_trace(
        _scattergl_trace(freq1_mhz, np.abs(impedance1), mode="lines", name=f"|Z| - {label1}"),
        row=1,
        col=1,
    )
    fig.add_trace(
        _scattergl_trace(
            freq2_mhz,
            np.abs(impedance2),
            mode="lines",
            name=f"|Z| - {label2}",
            line=dict(dash="dash"),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        _scattergl_trace(freq1_mhz, np.real(impedance1), mode="lines", name=f"Real(Z) - {label1}"),
        row=2,
        col=1,
    )
    fig.add_trace(
        _scattergl_trace(
            freq2_mhz,
            np.real(impedance2),
            mode="lines",
            name=f"Real(Z) - {label2}",
            line=dict(dash="dash"),
        ),
        row=2,
        col=1,
    )
    fig.update_layout(
        height=700,
        template="plotly_white",
        xaxis_title="Frequency (MHz)",
        xaxis2_title="Frequency (MHz)",
        yaxis_title="Impedance Magnitude (Ohm)",
        yaxis2_title="Real Impedance (Ohm)",
        legend=dict(y=0.99, x=0.01),
        margin=dict(l=60, r=30, t=80, b=60),
    )
    return fig

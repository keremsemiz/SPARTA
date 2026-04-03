# SPARTA

SPARTA is an open-source Python framework for automated resonance analysis from
Touchstone VNA measurements. The name expands to
`Spectral Parameter Analysis for Resonance Tracking and Assessment`.

The current release combines in-memory Touchstone parsing, unified multi-mode
resonance detection, loaded-Q estimation for transmission-mode analysis,
coupling and impedance analysis, interactive Dash/Plotly visualization, and a
cache-first execution model in a single web-based workflow.

- Repository: <https://github.com/keremsemiz/SPARTA>
- Software DOI: <https://doi.org/10.5281/zenodo.19368994>
- License: Academic Free License v3.0
- Current software version: `v1.0`

## What SPARTA Does

- analyzes reflection-mode resonances from `S11`
- analyzes transmission-mode resonances from `S21` with `S11/S22` validation
- estimates loaded Q in transmission mode using `3 dB` interpolation with
  explicit fallbacks
- computes coupling factor `beta`, coupling classification, impedance, phase,
  and group delay
- provides an interactive Dash web interface for per-file inspection
- includes a frozen benchmark package and a reproducible benchmark CLI

## Current Release Summary

The `v1.0` release uses a deterministic in-memory analysis pipeline implemented
in [`src/sparta`](src/sparta).

Key analysis defaults:

- `s11_threshold = 40.0`
- `s11_separation = 0.02 MHz`
- `s11_smoothing = 2.0`
- `s21_threshold = 20.0`
- `s21_separation = 0.02 MHz`
- `s11_s22_threshold = 0.5 dB`
- `z0 = auto`
- `reflection_max_modes = 3`
- `transmission_max_modes = 20`

Performance and benchmark results for the current frozen corpus:

| Analysis mode | Precision | Recall | F1 | Cold mean runtime | Warm mean runtime |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reflection | 100.00% | 76.32% | 86.57% | 19.24 ms/file | 0.49 ms/file |
| Transmission | 84.00% | 85.14% | 84.56% | 17.70 ms/file | 0.42 ms/file |

These figures come from the frozen benchmark package in [`benchmark`](benchmark)
and are summarized in [`benchmark/benchmark_results.md`](benchmark/benchmark_results.md).

## Installation

SPARTA is tested with Python `>=3.10`.

```bash
python3 -m pip install -r requirements.txt
```

## Quick Start

Run the web application:

```bash
python3 app.py
```

Run the automated test suite:

```bash
python3 -m pytest -q
```

Run the benchmark on the bundled corpus:

```bash
python3 scripts/benchmark_analysis.py \
  --corpus files \
  --repeat 1 \
  --references benchmark/reference_dataset.csv
```

Freeze a working annotation table into a reproducible benchmark package:

```bash
python3 scripts/prepare_benchmark_release.py \
  --source benchmark/annotated.csv \
  --corpus files \
  --output-dir benchmark
```

## Repository Layout

- [`src/sparta/app.py`](src/sparta/app.py): Flask and Dash application entry point
- [`src/sparta/callbacks.py`](src/sparta/callbacks.py): Dash callback layer
- [`src/sparta/layout.py`](src/sparta/layout.py): UI layout
- [`src/sparta/utils/data_processing.py`](src/sparta/utils/data_processing.py): analysis core
- [`src/sparta/utils/plotting.py`](src/sparta/utils/plotting.py): plotting helpers
- [`src/sparta/utils/analysis_cache.py`](src/sparta/utils/analysis_cache.py): LRU analysis cache
- [`scripts/benchmark_analysis.py`](scripts/benchmark_analysis.py): timing and scoring CLI
- [`scripts/prepare_benchmark_release.py`](scripts/prepare_benchmark_release.py): benchmark freezer
- [`benchmark`](benchmark): working annotations, frozen benchmark, and reports
- [`tests`](tests): automated tests
- [`docs`](docs): publication and benchmark notes
- [`manuscript`](manuscript): manuscript support material

The root-level `app.py`, `callbacks.py`, `layout.py`, `database.py`, `auth.py`,
and `utils/` modules are compatibility shims. The canonical source tree is
under [`src/sparta`](src/sparta), which keeps the repository aligned with
SoftwareX expectations for `repo/src`.

## Benchmark Package

The current frozen benchmark package contains:

- [`benchmark/reference_dataset.csv`](benchmark/reference_dataset.csv)
- [`benchmark/reference_dataset_manifest.json`](benchmark/reference_dataset_manifest.json)
- [`benchmark/benchmark_results.json`](benchmark/benchmark_results.json)
- [`benchmark/benchmark_results.md`](benchmark/benchmark_results.md)
- [`benchmark/reflection_per_file_results.csv`](benchmark/reflection_per_file_results.csv)
- [`benchmark/transmission_per_file_results.csv`](benchmark/transmission_per_file_results.csv)

Current frozen benchmark facts:

- corpus size: `33` Touchstone files
- source annotation rows: `150`
- frozen adjudicated rows: `132`
- reflection references: `38`
- transmission references: `94`
- current labeler count recorded in the manifest: `1`

The current benchmark should therefore be described as a
`single-labeler adjudicated benchmark`. Do not claim inter-rater agreement from
this release alone.

Benchmark workflow details are documented in:

- [`benchmark/README.md`](benchmark/README.md)
- [`benchmark/reference_template.csv`](benchmark/reference_template.csv)
- [`docs/BENCHMARK_PROTOCOL.md`](docs/BENCHMARK_PROTOCOL.md)

## SoftwareX Submission Support

The repository already includes the core materials typically expected by a
SoftwareX software paper:

- `README.md`
- `LICENSE.txt`
- source code under [`src`](src)
- a DOI-backed software release
- a frozen benchmark package
- tests and CI

Submission-facing notes are kept in:

- [`docs/SOFTWAREX_SUBMISSION_CHECKLIST.md`](docs/SOFTWAREX_SUBMISSION_CHECKLIST.md)
- [`docs/DATA_AVAILABILITY_TEMPLATE.md`](docs/DATA_AVAILABILITY_TEMPLATE.md)
- [`manuscript/README.md`](manuscript/README.md)
- [`manuscript/HIGHLIGHTS.txt`](manuscript/HIGHLIGHTS.txt)

## Citation

If you use SPARTA, cite the software release:

> Semiz K. SPARTA: Spectral Parameter Analysis for Resonance Tracking and
> Assessment. v1.0 [software]. Zenodo; 2026.
> <https://doi.org/10.5281/zenodo.19368994>

Machine-readable citation metadata is provided in [`CITATION.cff`](CITATION.cff).

## License

This project is released under the Academic Free License v3.0.

- [`LICENSE`](LICENSE)
- [`LICENSE.txt`](LICENSE.txt)

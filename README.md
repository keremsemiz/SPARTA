# SPARTA

SPARTA is a research software application for resonance analysis of Touchstone S-parameter files. It provides:

- reflection analysis from `S11`
- transmission analysis from `S21/S11/S22`
- mode validation, coupling, impedance, and Q estimation
- a Dash web UI for interactive inspection
- a reproducible batch benchmark and benchmark-freeze workflow

This repository is structured for SoftwareX-style software publication:

- `README.md` and `LICENSE.txt` are present at the repository root
- canonical source code lives under [`src/sparta`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta)
- benchmark data and frozen benchmark artifacts live under [`benchmark`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark)
- tests, CI, and documentation are included in-repo

## Current Status

The codebase now supports:

- in-memory Touchstone parsing without repo-local temp files
- settings-aware analysis and server-side result caching
- reusable analysis entry points in [`src/sparta/utils/data_processing.py`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta/utils/data_processing.py)
- automated tests and a reproducible benchmark harness
- a frozen benchmark package generated from expert annotations

What it does not yet provide on its own:

- a public DOI-backed release archive
- a completed SoftwareX manuscript in the official template
- confirmed authorship / citation metadata for final release

## Quick Start

Install dependencies:

```bash
python3 -m pip install -r requirements.txt
```

Run the test suite:

```bash
python3 -m pytest -q
```

Run the benchmark on the bundled corpus:

```bash
python3 scripts/benchmark_analysis.py --corpus files --repeat 1
```

Start the web application:

```bash
python3 app.py
```

The root-level `app.py`, `callbacks.py`, `layout.py`, `database.py`, `auth.py`, and `utils/` modules are compatibility shims. The canonical source tree is under [`src/sparta`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta).

## Repository Structure

- [`src/sparta/app.py`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta/app.py): Flask and Dash application entry point
- [`src/sparta/callbacks.py`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta/callbacks.py): Dash callback layer
- [`src/sparta/layout.py`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta/layout.py): UI layout
- [`src/sparta/utils/data_processing.py`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta/utils/data_processing.py): analysis core
- [`src/sparta/utils/plotting.py`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta/utils/plotting.py): plotting helpers
- [`scripts/benchmark_analysis.py`](/Users/keremsemiz/Downloads/SPARTA-Release/scripts/benchmark_analysis.py): timing and reference-scoring CLI
- [`scripts/prepare_benchmark_release.py`](/Users/keremsemiz/Downloads/SPARTA-Release/scripts/prepare_benchmark_release.py): freeze a working annotation CSV into a publication benchmark package
- [`benchmark/`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark): annotation inputs, frozen benchmark, and generated benchmark artifacts
- [`tests/`](/Users/keremsemiz/Downloads/SPARTA-Release/tests): automated tests
- [`docs/`](/Users/keremsemiz/Downloads/SPARTA-Release/docs): submission and publication guidance
- [`manuscript/`](/Users/keremsemiz/Downloads/SPARTA-Release/manuscript): manuscript-facing preparation notes

## Benchmarking and Accuracy

The benchmark CLI supports two modes:

1. Timing-only benchmarking on a Touchstone corpus
2. Accuracy scoring against a manually curated reference CSV

Timing only:

```bash
python3 scripts/benchmark_analysis.py --corpus files --repeat 3
```

Timing plus accuracy scoring:

```bash
python3 scripts/benchmark_analysis.py \
  --corpus files \
  --repeat 1 \
  --freq-tolerance-mhz 0.5 \
  --references benchmark/reference_dataset.csv
```

Freeze a working annotation CSV into a paper-ready benchmark package:

```bash
python3 scripts/prepare_benchmark_release.py \
  --source benchmark/annotated.csv \
  --corpus files \
  --output-dir benchmark
```

The reference CSV format is documented in:

- [benchmark/README.md](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/README.md)
- [benchmark/reference_template.csv](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/reference_template.csv)
- [docs/BENCHMARK_PROTOCOL.md](/Users/keremsemiz/Downloads/SPARTA-Release/docs/BENCHMARK_PROTOCOL.md)

The benchmark CLI now reports:

- timing on cold and warm cache passes
- true positives, false positives, and false negatives
- precision, recall, and F1
- mean and median frequency and Q error
- Wilson confidence intervals for precision and recall
- bootstrap confidence intervals for mean frequency and Q error

The Dash application also includes a `Benchmark Labeling` tab for expert annotation. It lets labelers upload a file, click resonance positions directly on the plotted trace, review the snapped frequency and suggested metadata, and download the accumulated rows as a benchmark-ready CSV.

The repository now also contains a frozen benchmark package generated from the current adjudicated annotation file:

- [`benchmark/reference_dataset.csv`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/reference_dataset.csv)
- [`benchmark/reference_dataset_manifest.json`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/reference_dataset_manifest.json)
- [`benchmark/benchmark_results.json`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/benchmark_results.json)
- [`benchmark/benchmark_results.md`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/benchmark_results.md)

Use the frozen dataset for reproducible scoring. If the benchmark comes from a single labeler or was created with SPARTA assistance, describe that limitation honestly in the manuscript.

## SoftwareX Readiness

Submission-specific guidance and remaining tasks are tracked in:

- [docs/SOFTWAREX_SUBMISSION_CHECKLIST.md](/Users/keremsemiz/Downloads/SPARTA-Release/docs/SOFTWAREX_SUBMISSION_CHECKLIST.md)
- [docs/DATA_AVAILABILITY_TEMPLATE.md](/Users/keremsemiz/Downloads/SPARTA-Release/docs/DATA_AVAILABILITY_TEMPLATE.md)
- [manuscript/README.md](/Users/keremsemiz/Downloads/SPARTA-Release/manuscript/README.md)

## License

This project is licensed under the Academic Free License 3.0.

- [LICENSE](/Users/keremsemiz/Downloads/SPARTA-Release/LICENSE)
- [LICENSE.txt](/Users/keremsemiz/Downloads/SPARTA-Release/LICENSE.txt)

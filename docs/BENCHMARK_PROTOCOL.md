# Benchmark Protocol

This file describes the benchmark workflow used by the current SPARTA release.

## Files

- Working annotation table: `benchmark/annotated.csv`
- Frozen reference dataset: `benchmark/reference_dataset.csv`
- Provenance manifest: `benchmark/reference_dataset_manifest.json`
- Results report: `benchmark/benchmark_results.json`
- Human-readable summary: `benchmark/benchmark_results.md`

## Freeze Workflow

1. Maintain the working annotation file in `benchmark/annotated.csv`.
2. Mark accepted rows with `review_status=adjudicated`.
3. Mark excluded rows with `review_status=rejected`.
4. Freeze the benchmark package:

```bash
python3 scripts/prepare_benchmark_release.py \
  --source benchmark/annotated.csv \
  --corpus files \
  --output-dir benchmark
```

## Scoring Protocol

The benchmark CLI in `scripts/benchmark_analysis.py` evaluates the frozen
dataset with the following rules:

- only `review_status=adjudicated` rows are scored
- one-to-one nearest-frequency matching is used
- default matching tolerance is `0.5 MHz`
- reflection and transmission are scored separately
- reported metrics are `TP`, `FP`, `FN`, precision, recall, and `F1`
- precision and recall use Wilson `95%` confidence intervals
- mean error confidence intervals use bootstrap resampling with
  `2000` samples and seed `12345`

Run the scorer with:

```bash
python3 scripts/benchmark_analysis.py \
  --corpus files \
  --repeat 1 \
  --freq-tolerance-mhz 0.5 \
  --references benchmark/reference_dataset.csv
```

## Current Frozen Benchmark

According to `benchmark/reference_dataset_manifest.json`, the current frozen
benchmark package contains:

- `33` Touchstone files
- `150` source annotation rows
- `132` frozen adjudicated rows
- `38` reflection reference rows
- `94` transmission reference rows
- `18` rejected rows excluded from scoring
- `1` recorded labeler

## Interpretation Notes

- The current benchmark is a `single-labeler adjudicated benchmark`.
- It supports reproducible scoring for the released software version.
- It does not support an inter-rater agreement claim.
- If labels were created with SPARTA assistance, that should be stated
  explicitly in the manuscript.

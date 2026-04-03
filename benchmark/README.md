# Benchmark Package

This directory contains the working annotation table, the frozen benchmark
release package, and the generated benchmark reports used for SPARTA `v1.0`.

## Current Frozen Benchmark

The current benchmark package was frozen from `benchmark/annotated.csv` and
contains:

- `33` Touchstone files in the bundled corpus
- `150` source annotation rows
- `132` adjudicated rows included in `reference_dataset.csv`
- `18` rejected rows excluded from scoring
- `38` reflection reference rows
- `94` transmission reference rows
- `1` recorded labeler in the manifest

The current package should therefore be described as a
`single-labeler adjudicated benchmark`.

## Files In This Directory

- `annotated.csv`: working annotation table
- `reference_dataset.csv`: frozen benchmark used by the scorer
- `reference_dataset_manifest.json`: provenance, settings, and row counts
- `benchmark_results.json`: full machine-readable timing and accuracy report
- `benchmark_results.md`: manuscript-friendly summary
- `reflection_per_file_results.csv`: per-file reflection scoring breakdown
- `transmission_per_file_results.csv`: per-file transmission scoring breakdown
- `reference_template.csv`: template for future annotation work

## Reproducing The Frozen Package

```bash
python3 scripts/prepare_benchmark_release.py \
  --source benchmark/annotated.csv \
  --corpus files \
  --output-dir benchmark
```

## Re-running The Benchmark

```bash
python3 scripts/benchmark_analysis.py \
  --corpus files \
  --repeat 1 \
  --freq-tolerance-mhz 0.5 \
  --references benchmark/reference_dataset.csv
```

## Current Reported Results

From `benchmark/benchmark_results.md`:

- Reflection: `TP=29`, `FP=0`, `FN=9`, precision `100.00%`, recall `76.32%`,
  F1 `86.57%`
- Transmission: `TP=63`, `FP=12`, `FN=11`, precision `84.00%`,
  recall `85.14%`, F1 `84.56%`
- Reflection cold runtime: `19.24 ms/file`
- Transmission cold runtime: `17.70 ms/file`
- Warm-cache runtime: below `1 ms/file` for both modes

## Important Notes

- Only `review_status=adjudicated` rows are included in the frozen dataset.
- `rejected` rows are excluded automatically.
- The scorer uses one-to-one nearest-frequency matching with a default tolerance
  of `0.5 MHz`.
- Precision and recall are reported with Wilson `95%` confidence intervals.
- Mean error confidence intervals use bootstrap resampling with `2000` samples.
- Do not claim inter-rater agreement from this benchmark release.

# Benchmark Package

This directory contains the benchmark data and generated benchmark artifacts used for evaluation.

## Recommended Workflow

1. Keep the working expert/adjudication file as `annotated.csv`.
2. Freeze the final benchmark package:

```bash
python3 scripts/prepare_benchmark_release.py \
  --source benchmark/annotated.csv \
  --corpus files \
  --output-dir benchmark
```

3. This produces:

- `reference_dataset.csv`: frozen benchmark rows used by the scorer
- `reference_dataset_manifest.json`: provenance and dataset summary
- `benchmark_results.json`: full machine-readable timing and accuracy report
- `benchmark_results.md`: manuscript-friendly summary
- `reflection_per_file_results.csv`: per-file reflection breakdown
- `transmission_per_file_results.csv`: per-file transmission breakdown

## Notes

- Only `review_status=adjudicated` rows are included in `reference_dataset.csv`.
- `rejected` rows are excluded automatically.
- If the benchmark comes from a single labeler, do not claim inter-rater agreement in the paper.

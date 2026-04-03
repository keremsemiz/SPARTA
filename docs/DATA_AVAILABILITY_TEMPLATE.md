# Data Availability Template

Use or adapt the following wording for the SoftwareX submission.

## Recommended Wording

The software release, source code, benchmark manifest, adjudicated benchmark
annotations, benchmark scoring outputs, and bundled representative Touchstone
files are publicly available at Zenodo:
<https://doi.org/10.5281/zenodo.19368994> and in the GitHub repository
<https://github.com/keremsemiz/SPARTA>.

The full internal CERN laboratory measurement collection from which the frozen
benchmark was derived is not publicly released. The public benchmark package
therefore contains a reproducible subset consisting of the distributed sample
files, `reference_dataset.csv`, `reference_dataset_manifest.json`, and the
generated benchmark reports required to reproduce the results reported for
SPARTA v1.0.

## Files Included In The Public Benchmark Package

- `benchmark/reference_dataset.csv`
- `benchmark/reference_dataset_manifest.json`
- `benchmark/benchmark_results.json`
- `benchmark/benchmark_results.md`
- `benchmark/reflection_per_file_results.csv`
- `benchmark/transmission_per_file_results.csv`

## Important Limitation To Keep In The Paper

The current frozen benchmark manifest records a single labeler. The data
availability statement should not imply an inter-rater study unless a new,
multi-labeler benchmark release is created later.

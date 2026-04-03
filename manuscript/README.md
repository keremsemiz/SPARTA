# SoftwareX Manuscript Support

This directory contains text assets and notes that support the SPARTA SoftwareX
submission.

## What The Repository Already Supports

- canonical source tree under [`src/sparta`](../src/sparta)
- DOI-backed software release at <https://doi.org/10.5281/zenodo.19368994>
- benchmark package under [`benchmark`](../benchmark)
- benchmark summary in [`benchmark/benchmark_results.md`](../benchmark/benchmark_results.md)
- benchmark manifest in
  [`benchmark/reference_dataset_manifest.json`](../benchmark/reference_dataset_manifest.json)
- highlight bullets in [`HIGHLIGHTS.txt`](HIGHLIGHTS.txt)
- submission notes in [`../docs/SOFTWAREX_SUBMISSION_CHECKLIST.md`](../docs/SOFTWAREX_SUBMISSION_CHECKLIST.md)
- data statement wording in [`../docs/DATA_AVAILABILITY_TEMPLATE.md`](../docs/DATA_AVAILABILITY_TEMPLATE.md)

## Current Paper-Safe Facts

- software version: `v1.0`
- software DOI: `10.5281/zenodo.19368994`
- license: Academic Free License v3.0
- benchmark corpus size: `33` files
- frozen adjudicated benchmark rows: `132`
- reflection results: `100.00% / 76.32% / 86.57%`
  for precision / recall / F1
- transmission results: `84.00% / 85.14% / 84.56%`
  for precision / recall / F1
- cold mean runtime: `19.24 ms/file` for reflection and `17.70 ms/file`
  for transmission
- warm-cache runtime: below `1 ms/file`

## Important Manuscript Caveats

- The current benchmark manifest records a single labeler.
- Do not claim inter-rater agreement from the current benchmark.
- Reflection-mode `Q` extraction is not enabled in `v1.0`.
- The current paper should describe reflection-mode `Q` as future work.
- If any reference annotations were created with SPARTA assistance, state that
  clearly in the benchmark methods or limitations section.

## Recommended Submission Assets

- official SoftwareX manuscript source in the journal template
- a figure set capped at the journal limit
- `HIGHLIGHTS.txt`
- final metadata table with DOI, repository, license, and support email
- CRediT, funding, competing interests, and data availability statements

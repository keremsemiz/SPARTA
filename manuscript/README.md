# SoftwareX Manuscript Notes

This directory is a staging area for the SoftwareX submission package. The journal requires:

- a short descriptive paper using the official SoftwareX template
- a public GitHub repository
- `README.md` and `LICENSE.txt` at repository root
- source code under `repo/src`
- a research data statement

## What The Repository Already Provides

- canonical source tree under [`src/sparta`](/Users/keremsemiz/Downloads/SPARTA-Release/src/sparta)
- benchmark package under [`benchmark`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark)
- benchmark summary report in [`benchmark/benchmark_results.md`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/benchmark_results.md)
- benchmark manifest in [`benchmark/reference_dataset_manifest.json`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/reference_dataset_manifest.json)
- data-availability wording in [`docs/DATA_AVAILABILITY_TEMPLATE.md`](/Users/keremsemiz/Downloads/SPARTA-Release/docs/DATA_AVAILABILITY_TEMPLATE.md)
- submission checklist in [`docs/SOFTWAREX_SUBMISSION_CHECKLIST.md`](/Users/keremsemiz/Downloads/SPARTA-Release/docs/SOFTWAREX_SUBMISSION_CHECKLIST.md)

## What Still Needs To Be Authored Manually

- title page in the official SoftwareX template
- abstract of at most 250 words
- 1 to 7 keywords
- 3 to 5 highlights as a separate file
- figure set capped at 6 figures
- acknowledgements, funding, competing interests, and CRediT statements
- data statement aligned with the actual benchmark release policy
- software citation for the final DOI-backed release

## Manuscript Integrity Notes

- The current frozen benchmark package is based on a single labeler according to [`benchmark/reference_dataset_manifest.json`](/Users/keremsemiz/Downloads/SPARTA-Release/benchmark/reference_dataset_manifest.json#L15).
- Do not claim inter-rater agreement unless a multi-labeler benchmark is added later.
- If labels were created with SPARTA assistance, state that explicitly in the Methods or Limitations section.

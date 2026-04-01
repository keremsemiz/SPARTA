# Benchmark Release Summary

- Source CSV: `benchmark/annotated.csv`
- Frozen reference dataset: `benchmark/reference_dataset.csv`
- Generated at: `2026-04-01T12:01:02.663003+00:00`
- Source rows: `150`
- Frozen rows: `132`
- Corpus size: `33` files
- Labelers: `M. Neroni`
- Single labeler only: `yes`

## Reflection Timing

- Cold total (s): 0.63
- Cold mean (s/file): 0.02
- Warm total (s): 0.02
- Warm mean (s/file): 0.00
- Mean detected modes: 0.94
- Valid detected modes: 31

## Reflection Evaluation

- True positives: 29
- False positives: 0
- False negatives: 9
- Precision (%): 100.00
- Recall (%): 76.32
- F1 (%): 86.57
- Mean frequency error (%): 0.00
- Median frequency error (%): 0.00
- Mean Q error (%): n/a
- Median Q error (%): n/a

## Transmission Timing

- Cold total (s): 0.58
- Cold mean (s/file): 0.02
- Warm total (s): 0.01
- Warm mean (s/file): 0.00
- Mean detected modes: 4.18
- Valid detected modes: 113

## Transmission Evaluation

- True positives: 63
- False positives: 12
- False negatives: 11
- Precision (%): 84.00
- Recall (%): 85.14
- F1 (%): 84.56
- Mean frequency error (%): 0.00
- Median frequency error (%): 0.00
- Mean Q error (%): 0.00
- Median Q error (%): 0.00

## Manuscript Caveats

- This frozen dataset only includes rows with `review_status=adjudicated`.
- If the benchmark was produced by a single labeler, do not claim inter-rater agreement.
- If the labels were created with SPARTA assistance, describe that honestly in the paper.

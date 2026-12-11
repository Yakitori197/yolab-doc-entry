# Offline extraction benchmark
Fixed fictional dataset. Seed 5150, 36 originals, each rendered as PDF and JPG.

Each field is compared with JSON ground truth in row order. Missing and extra rows count as errors.
Exact matches include faithfully copied errors. A false green is a misread or deliberately incorrect value marked green.
Timing includes cold start, reading, extraction and checks. Generation and scoring are excluded.

## PDF

Exact matches 36/36. Injected errors flagged red 15/15. False greens 0.
Median time 43.0 ms, P95 52.4 ms.

| Field | Correct / compared | Accuracy |
|---|---:|---:|
| Description | 167/167 | 100.0% |
| Unit Price | 167/167 | 100.0% |
| Qty | 167/167 | 100.0% |
| Item | 167/167 | 100.0% |
| Amount | 167/167 | 100.0% |
| Document No. | 36/36 | 100.0% |
| Partner | 36/36 | 100.0% |
| Subtotal | 36/36 | 100.0% |
| Date | 36/36 | 100.0% |
| Sales tax | 36/36 | 100.0% |
| Type | 36/36 | 100.0% |
| Tax ID | 36/36 | 100.0% |
| Total | 36/36 | 100.0% |

### False greens

| Document | Field (zero-based row) | Original | Extracted | Type |
|---|---|---|---|---|
| None | | | | |

## Simulated photos

Exact matches 31/36. Injected errors flagged red 15/15. False greens 0.
Median time 1086.9 ms, P95 1358.7 ms.

| Field | Correct / compared | Accuracy |
|---|---:|---:|
| Description | 167/167 | 100.0% |
| Unit Price | 167/167 | 100.0% |
| Qty | 165/167 | 98.8% |
| Item | 167/167 | 100.0% |
| Amount | 167/167 | 100.0% |
| Document No. | 36/36 | 100.0% |
| Partner | 36/36 | 100.0% |
| Subtotal | 36/36 | 100.0% |
| Date | 36/36 | 100.0% |
| Sales tax | 36/36 | 100.0% |
| Type | 36/36 | 100.0% |
| Tax ID | 33/36 | 91.7% |
| Total | 36/36 | 100.0% |

### False greens

| Document | Field (zero-based row) | Original | Extracted | Type |
|---|---|---|---|---|
| None | | | | |

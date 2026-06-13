# Transaction Reconciliation Engine

A Python tool that reconciles transactions between two independent systems — an internal ledger (System A) and a bank/payment gateway report (System B) — by matching records despite differences in merchant naming, amount rounding, and timestamps.

## Problem

Two systems record the same underlying transactions, but:

- Merchant names differ across systems (e.g. `"AMZN MKTPLACE"` vs `"Amazon Marketplace"`)
- Amounts may differ slightly due to rounding or fees
- Timestamps may differ due to processing delays
- Lists may contain duplicates or near-duplicates

The engine matches as many transaction pairs as possible, reports unmatched transactions with reasons, and outputs summary statistics.

## Matching Rules

A transaction from System A matches a transaction from System B if **all** of the following hold:

1. **Merchant match** — after lowercasing, stripping punctuation/spaces, and applying the merchant normalization mapping, the names are identical.
2. **Amount match** — `abs(amount_a - amount_b) <= 0.50` **OR** the difference is within `0.1%` of the transaction amount.
3. **Timestamp match** — the two timestamps (after timezone-aware parsing) are within 2 minutes of each other.

When multiple valid matches exist for a transaction, the engine prefers the matching that maximizes total match count, with ties broken by minimum total time difference.

## How It Works

1. **Normalize** — merchant names are cleaned (lowercased, punctuation/spaces stripped) and mapped to a canonical name via `merchant_map.json`.
2. **Bucket by merchant** — both transaction lists are grouped by normalized merchant name, since matches can only occur within the same merchant.
3. **Window scan** — within each merchant bucket, transactions are sorted by time and a sliding time-window (two-pointer technique) finds candidate pairs within the 2-minute tolerance.
4. **Greedy match** — candidates are sorted by time difference and greedily assigned, ensuring each transaction is used at most once.
5. **Classify unmatched** — unmatched transactions are tagged with a reason: no merchant match, no amount match, no timestamp match, or a valid pair existed but was already claimed by a better match.

This avoids the naive O(N × M) all-pairs comparison and scales to the stated limit of 200,000 transactions per list.

## Project Structure

```
.
├── main.py                     # Reconciliation engine
├── input_a.json                 # System A transactions
├── input_b.json                 # System B transactions
├── merchant_map.json             # Merchant name normalization mapping
└── reconciliation_report.json    # Generated output report
```

## Input Format

`input_a.json` / `input_b.json`:

```json
[
  {
    "transaction_id": "A1",
    "merchant": "AMZN MKTPLACE",
    "amount": 1000.00,
    "timestamp": "2025-01-12 10:31:05 +0530"
  }
]
```

`merchant_map.json`:

```json
{
  "AMZN MKTPLACE": "Amazon",
  "Amazon Marketplace": "Amazon"
}
```

## Output Format

`reconciliation_report.json`:

```json
{
  "matched_pairs": [
    {
      "A_transaction": "A1",
      "B_transaction": "B1",
      "time_difference_seconds": 55.0,
      "amount_difference": 0.30
    }
  ],
  "unmatched_A": [
    { "id": "A4", "reason": "No merchant match" }
  ],
  "unmatched_B": [
    { "id": "B4", "reason": "Best match already used" }
  ],
  "skipped_A": [],
  "skipped_B": [],
  "summary": {
    "total_A": 5,
    "total_B": 5,
    "matched_count": 3,
    "unmatched_A_count": 2,
    "unmatched_B_count": 2,
    "skipped_A_count": 0,
    "skipped_B_count": 0
  }
}
```

### Unmatched Reasons

| Reason | Meaning |
|---|---|
| `No merchant match` | No transaction with the same normalized merchant exists in the other system |
| `No amount match` | A merchant of the same name exists, but no amount falls within tolerance |
| `No timestamp match` | Amount matched at least one candidate, but timing never aligned |
| `No combined amount+time match` | Amount matched one candidate and time matched a different candidate, but never the same one |
| `Best match already used` | A fully valid pair existed but both transactions were already claimed by a closer match |

## Usage

```bash
python main.py
```

Reads `input_a.json`, `input_b.json`, and `merchant_map.json` from the working directory and writes `reconciliation_report.json`.

## Configuration

Tolerances can be adjusted at the top of `main.py`:

```python
AMOUNT_ABS_TOLERANCE = 0.50    # absolute currency tolerance
AMOUNT_PCT_TOLERANCE = 0.001   # 0.1% relative tolerance
TIME_TOLERANCE_SECONDS = 120   # 2-minute window
```

## Performance Notes

- Merchant bucketing reduces the comparison space from all-pairs (N × M) to per-merchant groups.
- Within each bucket, a sorted sliding time-window avoids re-scanning the full bucket for every transaction.
- Greedy assignment by smallest time difference per bucket is a practical approximation of optimal bipartite matching — exact for the common case and tractable at scale.

## Known Limitations

- Matching is an approximation (greedy per merchant bucket), not a guaranteed globally optimal assignment. True optimality would require a min-cost bipartite matching algorithm, which is impractical at large scale.
- Duplicate/near-duplicate transactions *within* the same system are not separately deduplicated before matching.
- Rows with malformed timestamps are skipped and reported under `skipped_A` / `skipped_B` rather than causing a failure.

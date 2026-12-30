# Understand the project before publishing

1. Open backend/models.py. Explain why Decimal is used and why extra fields are forbidden.
2. Read backend/database.py. Draw the account → ledger → transaction relations. Explain what BEGIN IMMEDIATE prevents.
3. Read backend/services/banking.py. Trace a $50 transfer: validate, convert, check balance, infer risk, post two ledger entries, audit, return state.
4. Explain idempotency: same request key/same payload returns existing result; a mismatched payload fails. Without this, retries could debit twice.
5. Trace suspicious payment and review. Pending holds no funds in this version; an approval rechecks available funds.
6. Read machine_learning/data.py and train.py. Explain synthetic label generation, train/validation/test separation, threshold tuning and class imbalance.
7. Compare ROC-AUC vs PR-AUC, precision, recall and F1. Explain the confusion matrix. Do not claim that synthetic-data metrics prove a real-world fraud detector.
8. Read backend/inference.py. The probability is sigmoid(intercept + sum(coefficient × feature)). Contributions explain log-odds, not causal reasons.
9. Open frontend/js/api.js and views.js. Explain why the frontend cannot update a balance independently.
10. Run all tests, add one of your own (e.g. a second-currency rejected transfer) and verify it fails before fixing a real regression.

## Personal portfolio contribution checklist

- [ ] Run and understand the entire project.
- [ ] Compare training thresholds and write a short analysis in your own words.
- [ ] Add, test and document a feature you personally implement.
- [ ] Record screenshots of your verified local run.
- [ ] Publish to your GitHub with accurate attribution and a clear demo-data disclaimer.

A useful next extension: customer-specific historical features derived from ledger history, evaluated on a temporally separated dataset. A stronger production-like extension requires authentication, authorization and privacy/security engineering; do not expose this demo publicly.

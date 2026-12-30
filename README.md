# CEDRA — AI Banking Sandbox

A Lebanese-inspired, fictional digital banking system demonstrating transaction engineering, explainable ML and a responsive customer/admin experience. All balances and payments are simulated. This is a local portfolio prototype, not a production bank.

## Run locally (Windows)

Extract the project. Double-click **START_CEDRA.bat**. It creates a Python virtual environment, installs open-source runtime dependencies if needed, and launches the local app. Internet is needed for the initial dependency installation; there are no paid APIs or external runtime model calls.

Or open the project folder in VS Code:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py --open
```

- **Banking app:** http://127.0.0.1:8766/
- **Bank analyst view:** http://127.0.0.1:8766/?mode=admin
- **Interactive OpenAPI docs:** http://127.0.0.1:8766/docs

This version deliberately uses port 8766 so an older prototype on port 8765 can remain open. The server binds to localhost only. The responsive frontend is HTML/CSS and modular JavaScript, not Flutter or a React app.

## Demonstration

1. In Phone app, flip the virtual card. Transfer $50 to the demo recipient; both accounts change.
2. Select Pay → Suspicious scenario → Screen & submit. The transaction is screened by Python; a flagged payment remains pending, with **no ledger debit**.
3. Enter Bank admin → Risk alerts → Details. Approve or reject the payment. Approving rechecks available funds and frozen-card status. A completed payment creates two balanced ledger entries.
4. Open AI model for model comparisons and confusion matrix; open Audit trail for persisted server events.
5. Settings → Reset demo returns the fictional sandbox to its initial state.

## Architecture

```mermaid
flowchart LR
  A[Customer web UI] -->|HTTP JSON| C[FastAPI REST API]
  B[Bank analyst UI] -->|HTTP JSON| C
  C --> D[Banking domain service]
  D --> E[Server-side model inference]
  E --> F[Learned JSON artifacts]
  D --> G[(Relational SQLite)]
  G --> H[Account and double-entry ledger]
  G --> I[Transactions and audit events]
  J[Synthetic data generator] --> K[Train / validate / test]
  K --> F
```

### Implementation highlights

- Server-authoritative balance validation and fraud decisions; no browser-side ledger updates.
- Decimal API amounts converted to integer minor units (USD cents, whole LBP), not floating-point accounting.
- SQLite transactional writes with `BEGIN IMMEDIATE`, foreign keys, constraints and currency-specific ledger entries.
- Double-entry transaction postings with a clearing account for simulated external merchants.
- Idempotent submission keys and payload hashes; repeated same requests cannot debit twice.
- Pending payments post no ledger entries; human review approves or rejects once. Approval rechecks funds.
- Two interfaces synchronize by reading the shared API revision. Audit events record actions.
- Modular responsive frontend, CSS motion animations, API client and view builders.

## Machine learning

**Fraud data is fully synthetic**: 18,000 stochastic examples generated from a documented risk mechanism, including amount ratio, device and location anomalies, recent attempt count, and time. Fraud prevalence is about 7.7%. This illustrates a model pipeline, not the validity of fraud detection against actual customers.

Data split: 10,800 train / 3,600 validation / 3,600 test, stratified and reproducible. Three classifiers trained on the training split; each review threshold is selected on validation F1 only. Held-out test metrics:

| Model | Threshold | ROC-AUC | PR-AUC | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| Logistic regression | 0.30 | 0.8518 | 0.4453 | 0.5139 | 0.3993 | 0.4494 |
| Random forest | 0.35 | 0.8323 | 0.4375 | 0.5263 | 0.3597 | 0.4274 |
| Gradient boosting | 0.25 | 0.8475 | 0.4395 | 0.4957 | 0.4101 | 0.4488 |

Logistic regression is served for its compact, transparent additive log-odds contributions. Its held-out confusion matrix (actual row, predicted column) is [[3217,105],[167,111]]. This shows why accuracy alone (92.44%) is insufficient on imbalanced data: the model misses many simulated positives. The model should not be deployed for real financial decisions.

The server loads the learned JSON coefficients and calculates the probability and per-feature contributions. The training script asserts parity against scikit-learn's predicted probabilities. The merchant classifier is a separately trained multinomial Naive Bayes on 48 hand-written synthetic descriptions. Its tiny held-out evaluation is descriptive only.

Retrain:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-ml.txt
.venv\Scripts\python.exe -m machine_learning.train
```

This regenerates the two JSON artifacts. Restart the app after retraining.

## Tests

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
node tests/test_views.mjs
```

The API suite covers 12 scenarios, including overdrafts, simultaneous debit requests, duplicate submission, approval/rejection, frozen cards, USD/LBP precision, audit events, input validation, reset and static asset serving. The frontend view test validates HTML output, escaped merchant text, the alerts filter and model/audit rendering. This is separate from an end-to-end browser/device test.

## Repository organization

```
backend/
  main.py                 FastAPI endpoints and dependency composition
  models.py               Decimal/typed request schemas
  database.py             Relational schema, transactions and balances
  inference.py            Server-side model serving and explanations
  services/banking.py     Domain rules and ledger posting
frontend/
  index.html              Small application shell
  css/base.css            Design system
  css/motion.css          Animations and phone-responsive layout
  js/api.js               Typed-by-contract HTTP boundary
  js/app.js               UI controller and dialogs
  js/views.js             Rendering functions
  js/format.js            Display helpers
machine_learning/
  data.py                 Reproducible synthetic generator
  train.py                Split, training, validation/test and export
artifacts/                Learned coefficients, metrics and training log
tests/                    API integration and view rendering tests
docs/                     API contract and interview walkthrough
```

## Limitations / responsible use

- No real bank, card network, login, KYC, identity verification or production security controls. Analyst mode is a demo switch, not an authorization boundary. Never expose this server publicly or enter real account data.
- The simulation uses a fixed spending baseline and user-selectable synthetic context. Pending payments are held for review but do not reserve funds; funds are rechecked on approval.
- The model confidence is calibrated only against the synthetic label process, not real fraud probability. A flag is not proof of fraud. Real deployment would require representative data, calibration and operational controls.
- Current version retains the visual interface while separating app code and moving ledger/model logic to the backend. It is not a native mobile app.
- Initial software scaffolding and implementation were AI-assisted. If used in a portfolio, review the code, run tests, understand the design and describe actual personal contributions honestly.

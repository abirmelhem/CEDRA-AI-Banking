# REST API contract

The OpenAPI schema is generated at runtime: /docs and /openapi.json.

| Method | Path | Responsibility |
|---|---|---|
| GET | /api/health | Runtime identity and model version |
| GET | /api/state | Read-only shared ledger state and revision |
| GET | /api/models | Model evaluation, threshold and learned explanations |
| GET | /api/audit | Recent persisted events |
| POST | /api/transactions | Validate, score and atomically post or hold |
| POST | /api/transactions/{id}/review | Approve or reject a pending payment |
| POST | /api/card/freeze | Set card state |
| POST | /api/reset | Reset sandbox, explicit confirmation string |

## Example synthetic payment

```json
{
  "request_id": "unique-demo-request-001",
  "kind": "card",
  "name": "Demo merchant",
  "amount": "12.50",
  "currency": "USD",
  "new_device": false,
  "foreign_location": false,
  "recent_attempts": 1,
  "late_night": false
}
```

The server returns transaction details and the updated state. The exact amount must be a positive, supported currency unit. Repeated same keys replay the result; different payload with same key returns 409. Overdraft, frozen-card and invalid-state review errors return 409; validation errors return 422. No arbitrary state write endpoint exists.

## Ledger invariants

- Each completed transaction has two entries summing to zero, in identical currency.
- Pending and rejected payments have no entries.
- A review only transitions Pending → Completed/Rejected.
- Writes are serialized and amounts use integer minor units.
- Accounts derive balances from opening amount plus posted entries.
- No negative customer balance is permitted by the domain service.

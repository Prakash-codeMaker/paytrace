# Data pack — Pilgrim Project 02

The engine expects the source exports listed below in this directory. The public Git repository includes this data dictionary but does not duplicate the complete challenge-provided row-level exports. Download the original Pilgrim assignment data pack and extract its CSV/JSONL files into `data/` before running the full November test suite or replaying the full webhook fixture.

The supplied challenge data is synthetic; store order email fields use the reserved `example.com` domain. Do not replace synthetic inputs with live customer exports in a public repository.

## Required input files

| File | Purpose |
|---|---|
| `store_orders.csv` | Order ID, created time, rupee totals, payment method/status, delivery state and delivered timestamp. |
| `razorpay_payments.csv` | Razorpay payment attempts; amount, fee and tax are in paise; created_at is Unix UTC. |
| `cashfree_payments.csv` | Cashfree attempts; amount, fee and tax are in rupees; payment_time is IST. |
| `refunds.csv` | Refund ID, gateway, original payment ID, amount, status and timestamp. |
| `chargebacks.csv` | Dispute ID, original payment, amount, reason, state and opened time. |
| `razorpay_settlements.csv` | Settlement batch lines; amount/fee/tax in paise; one UTR per bank transfer. |
| `cashfree_settlements.csv` | Settlement batch lines; amounts in rupees and one UTR per bank transfer. |
| `cod_remittances.csv` | Courier AWB, order, amount collected, amount remitted, remittance reference and date. |
| `bank_statement.csv` | Bank credits and debits; NEFT references identify gateway batches and IMPS references identify COD batches. |
| `webhook_events.jsonl` | Source event fixture used by the emitter; one JSON event per line. |

## Reporting period and cutoff

The original challenge month is November 2026, in India Standard Time (UTC+05:30). Settlement, courier and bank files extend through 9 December 2026. The reporting engine infers the month from orders and the cutoff from the source files; both may also be supplied explicitly using CLI flags.

## Reproducibility

From the repository root, after placing the original data exports into this directory:

```bash
python src/reconcile.py
python -m unittest discover -s tests -v
python scripts/webhook_emitter.py --url https://YOUR-DEPLOYMENT/webhooks/payments --secret "$WEBHOOK_SECRET"
```

The reconciliation engine produces `output/exceptions.csv` and `output/summary.json`. The required CSV header is exactly:

`issue_type,order_id,payment_id,amount,explanation`

# PayTrace — Pilgrim Project 02: Payment Reconciliation

**Live product:** [PayTrace Command Center](https://paytrace-command-center.vercel.app)  
**Backend/API:** [pilgrim-paytrace.vercel.app](https://pilgrim-paytrace.vercel.app)  
**Demo recording (3:25):** [Watch the walkthrough](https://files.catbox.moe/pyu2rq.mp4)

PayTrace is a reconciliation console for a direct-to-consumer retailer. It reconciles prepaid payments, Razorpay and Cashfree settlement batches, refunds, chargebacks, COD courier remittances and bank credits. It generates the required exception CSV and a cash-position bridge that must tie to the rupee.

## Repository contents

- `src/reconcile.py` — deterministic, Decimal-based reconciliation engine.
- `app/` — Next.js dashboard and API routes, including HMAC-protected payment webhooks.
- `migrations/` — PostgreSQL schema.
- `tests/` — reconciliation, dynamic-month, webhook-emitter and security tests.
- `data/` — supplied synthetic challenge fixtures and webhook replay fixture.
- `output/` — reproducible November 2026 summary and exception CSV.
- `docs/` — architecture, production verification, demo and limitations.
- `BUILD_LOG.md` — implementation record and evidence-based acceptance status.

## November 2026 reconciliation snapshot

| Metric | Result |
|---|---:|
| Orders | 5,000 |
| Prepaid / COD / no-payment orders | 3,354 / 1,586 / 60 |
| Exceptions | 51 across 12 issue types |
| Expected cash | ₹5,367,067.61 |
| Received in bank | ₹5,084,720.13 |
| In transit | ₹185,327.35 |
| Explained cash exceptions | ₹97,020.13 |
| Unexplained cash-bridge difference | **₹0.00** |

Exception-row amounts are not a net cash-loss figure: categories can overlap and some items are customer or operational risks rather than additional cash shortfalls.

## Webhook verification

The supplied fixture contains 3,619 events. The production replay stored and verified all 3,619 unique event IDs, acknowledged 120 extra duplicate deliveries without duplicate ledger writes, and rejected one forged signature with HTTP 401. The final payment/refund ledger matched the independently calculated fixture state.

Webhook events are not bank-credit evidence. The cash bridge changes only when supported by gateway settlement, courier-remittance and bank-statement evidence.

## Run locally

Requirements: Python 3.10+, Node.js 20+, npm, and PostgreSQL for the API routes.

```bash
python -m unittest discover -s tests -v
python src/reconcile.py
npm install
cp .env.example .env.local
# Set DATABASE_URL and WEBHOOK_SECRET in .env.local
npm run dev
```

Open http://localhost:3000.

To run a different month without changing the engine:

```bash
python src/reconcile.py --data-dir ./data --output-dir ./output --month 2027-01 --snapshot-cutoff 2027-02-09T23:59:59+05:30
```

The reconciliation engine writes `output/exceptions.csv` with the exact required columns:

`issue_type,order_id,payment_id,amount,explanation`

## Production URLs and deployment split

- Presentation frontend v1.3.1: https://paytrace-command-center.vercel.app
- Existing Next.js/PostgreSQL backend v1.2.1: https://pilgrim-paytrace.vercel.app
- The presentation frontend is a separate static Vercel deployment; it proxies `/api/*` and `/webhooks/payments` to the backend. It is **not** a newly built Next.js backend deployment.
- The Next.js v1.3.0 source refresh is committed here, but a fresh `next build` for that source version has not been confirmed.

## Important limitations

- No private Pilgrim answer key or real second-month interview dataset was supplied. Hidden-answer-key accuracy and generalization to Pilgrim's unseen month therefore remain unverified. A synthetic January 2027 smoke test passes.
- Challenge data and the fixture signing secret are synthetic test material. Rotate the webhook secret before any real gateway integration.
- No live merchant gateway credentials or real bank/courier feeds are connected. Authentication/roles, multi-tenant authorization, import review, alerting and operational hardening remain production work.
- The prior Vercel build reported two dependency audit findings (one moderate, one high); review and remediate before real financial use.

## Build record

See [BUILD_LOG.md](BUILD_LOG.md), [docs/production-deployment.md](docs/production-deployment.md), [docs/architecture.md](docs/architecture.md), and [FINAL_SUBMISSION_CHECKLIST.md](FINAL_SUBMISSION_CHECKLIST.md).

**AI assistance:** GPT-6 assisted with source-data analysis, architecture review, implementation scaffolding and test planning. The applicant should personally inspect and understand the reconciliation logic, cash-bridge equations, database transactions and webhook security before making any code-ownership declaration.

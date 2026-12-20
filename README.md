# PayTrace — Pilgrim Project 02: Payment Reconciliation

**Repository:** https://github.com/Prakash-codeMaker/paytrace  
**Live presentation:** https://paytrace-command-center.vercel.app  
**Backend/API:** https://pilgrim-paytrace.vercel.app  
**Demo recording (3:25):** https://files.catbox.moe/pyu2rq.mp4

PayTrace is a payment-reconciliation console for a direct-to-consumer retailer. It reconciles store orders, Razorpay and Cashfree payment attempts, gateway settlement batches, refunds, chargebacks, COD courier remittances and bank credits. It produces the required five-column exception CSV and a cash-position bridge that must tie to the rupee.

## Assignment requirements covered

1. Establish payment status from source evidence rather than assuming that a store order marked paid proves a capture.
2. Match Razorpay/Cashfree settlement UTRs and COD remittance references to bank credits.
3. Account for gateway fees, GST on fees, refunds and chargeback adjustments.
4. Apply the courier's 10-day COD remittance window.
5. Explain exceptions with issue type, order/payment reference, rupee amount and reason.
6. Generate `output/exceptions.csv` with exactly:
   `issue_type,order_id,payment_id,amount,explanation`.
7. Enforce the cash bridge:
   `expected = received + in_transit + exceptions`.
8. Accept HMAC-signed payment/refund webhooks, deduplicate event IDs and protect payment/refund state from stale event updates.
9. Support a new reporting month through input/CLI changes, not an engine rewrite.

## November 2026 result

| Metric | Result |
|---|---:|
| Orders | 5,000 |
| Prepaid / COD / no-payment | 3,354 / 1,586 / 60 |
| Refunds | 48 (44 processed, 4 failed) |
| Exception records | 51 across 12 issue types |
| Expected cash | ₹5,367,067.61 |
| Received in bank | ₹5,084,720.13 |
| In transit | ₹185,327.35 |
| Explained cash exceptions | ₹97,020.13 |
| Unexplained difference | **₹0.00** |

Exception-row amounts total ₹118,600.98. This is not net cash loss: duplicate captures, failed refunds and chargebacks are operational/customer exposure and may overlap other categories. The cash bridge uses only the cash-position exception bucket of ₹97,020.13.

The exact exported result is committed at [output/exceptions.csv](output/exceptions.csv), with the numerical summary at [output/summary.json](output/summary.json).

## Webhook verification evidence

The supplied test fixture contains 3,619 events. The production replay stored and verified all 3,619 distinct event IDs, acknowledged 120 extra duplicate deliveries without duplicate ledger writes, and rejected one forged signature with HTTP 401. The resulting payment/refund ledger matched the fixture-derived expected state. The static frontend's proxied invalid-signature request also returned HTTP 401.

A webhook capture proves gateway activity, not bank credit. PayTrace deliberately updates the cash bridge only from settlement, courier-remittance and bank-statement evidence.

## Architecture

- **Next.js / React:** responsive overview, searchable exception queue, CSV export and webhook operations workspaces.
- **PostgreSQL:** reconciliation snapshots, exceptions, signed webhook events and gateway-scoped payment/refund ledgers.
- **Python:** deterministic `Decimal`-based monthly reconciliation engine in `src/reconcile.py`.
- **Webhook ingress:** raw-body HMAC-SHA256 verification, timing-safe signature comparison, body size/schema checks, event ID idempotency and timestamp-ordered ledger upserts.

See [docs/architecture.md](docs/architecture.md) for the data flow and money-matching model.

## Run locally

Requirements: Python 3.10+, Node.js 20+, npm and PostgreSQL.

1. Download the original Pilgrim challenge data pack.
2. Extract the required source CSV/JSONL inputs into `data/` as described in [data/README.md](data/README.md). The full row-level challenge pack is intentionally not duplicated in this public repository.
3. Install dependencies and configure server-only environment values:

```bash
npm install
cp .env.example .env.local
# Set DATABASE_URL and WEBHOOK_SECRET in .env.local.
# Apply migrations/001_schema.sql and seed a reconciliation snapshot.
npm run dev
```

Open http://localhost:3000.

Run the reconciliation engine:

```bash
python src/reconcile.py
# Or specify a new month and cutoff:
python src/reconcile.py --data-dir ./data --output-dir ./output \
  --month 2027-01 --snapshot-cutoff 2027-02-09T23:59:59+05:30
```

Run tests after placing the challenge data files into `data/`:

```bash
python -m unittest discover -s tests -v
```

The suite includes supplied-dataset assertions, exact CSV schema and cash-bridge checks, a synthetic January 2027 dynamic-period smoke test, event-emitter ordering/duplication tests and HMAC helper tests. The 16-test run recorded in the build log passed in the prepared project workspace with the original data pack present. A fresh clone does not include those full inputs until you add them.

## Webhook replay

Configure `WEBHOOK_SECRET` server-side, then run:

```bash
python scripts/webhook_emitter.py \
  --url https://YOUR-DEPLOYMENT/webhooks/payments \
  --secret "$WEBHOOK_SECRET"
```

The supplied fixture emitter shuffles a sample of deliveries, adds duplicate deliveries, includes one forged signature and retries non-2xx responses.

## Production URLs and deployment split

- **Presentation frontend v1.3.1:** https://paytrace-command-center.vercel.app
- **Existing Next.js/PostgreSQL backend v1.2.1:** https://pilgrim-paytrace.vercel.app
- The presentation frontend is a separate static Vercel deployment whose rewrites proxy `/api/*` and `/webhooks/payments` to the backend. It is not a newly built Next.js backend deployment.
- The refreshed Next.js source (v1.3.0) is in this repository, but a new production `next build` for that source has not been verified. The existing backend was intentionally left untouched.

See [docs/production-deployment.md](docs/production-deployment.md) and [docs/demo-recording.md](docs/demo-recording.md).

## Known limitations and remaining validation

- Pilgrim's private answer key was not in the supplied archive, so official answer-key comparison is not certified.
- No real second-month interview dataset was supplied. A synthetic January 2027 month passed; the actual unseen-month evaluation remains open.
- No live merchant gateway credentials or real bank/courier feeds are connected.
- Authentication, role-based access, multi-tenant isolation, reviewed imports, alerts and operational hardening remain production work.
- An earlier deployment build reported two dependency audit findings (one moderate, one high); a current remediation run has not been recorded.
- Rotate the fixture webhook secret before any real gateway integration. Never commit real secrets.

## Git history and submission materials

This public repository contains the application source, reconciliation engine, migrations, tests, output artifacts, data dictionary, build log and documentation. Changes were committed incrementally to `main`.

- [BUILD_LOG.md](BUILD_LOG.md)
- [FINAL_SUBMISSION_CHECKLIST.md](FINAL_SUBMISSION_CHECKLIST.md)
- [Architecture](docs/architecture.md)
- [Demo script](docs/demo-script.md)
- [Production verification](docs/production-deployment.md)

**AI assistance:** GPT-6 assisted with source-data analysis, architecture review, implementation scaffolding and test planning. The applicant should personally inspect and understand the reconciliation engine, cash-bridge equations, SQL transactions and webhook security before making any code-ownership declaration.

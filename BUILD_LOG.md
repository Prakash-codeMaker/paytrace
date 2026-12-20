# BUILD_LOG.md — PayTrace / Pilgrim Project 02: Payment Reconciliation

_Last updated: 20 December 2026 (Asia/Kolkata)._

## 1. Delivered product

PayTrace reconciles prepaid gateway captures and settlement batches, COD collections and courier remittances, bank credits, refunds and chargebacks. It creates the required five-column exception CSV and a rupee-exact cash bridge. The source includes a Python reconciliation engine, Next.js/React application, PostgreSQL schema and APIs, HMAC-protected webhook receiver, tests and documentation.

## 2. Public repository and production URLs

- **Public code repository:** https://github.com/Prakash-codeMaker/paytrace
- **Presentation frontend v1.3.1:** https://paytrace-command-center.vercel.app
- **Existing Next.js/PostgreSQL backend v1.2.1:** https://pilgrim-paytrace.vercel.app
- **Demo recording:** https://files.catbox.moe/pyu2rq.mp4 (3 minutes 25 seconds)
- **Exact static presentation frontend package:** https://files.catbox.moe/cwqh98.gz

The repository is populated with incrementally committed source, migration, tests, output, data dictionary and documentation. The full row-level challenge CSV/JSONL input files are not duplicated in this public repository. They are fictional test inputs with customer-shaped fields; obtain the original Pilgrim challenge data pack and extract its files into `data/` as documented in `data/README.md`.

## 3. November 2026 reconciliation result

- Orders: 5,000 — 3,354 prepaid, 1,586 COD, 60 no-payment.
- Refunds: 48 — 44 processed, 4 failed.
- Exception CSV: 51 records across 12 issue types.
- Expected cash: **₹5,367,067.61**.
- Received in bank: **₹5,084,720.13**.
- In transit: **₹185,327.35**.
- Explained cash exceptions: **₹97,020.13**.
- Unexplained cash bridge difference: **₹0.00**.

`output/exceptions.csv` contains the exact required header: `issue_type,order_id,payment_id,amount,explanation`. The sum of exception-row amounts is ₹118,600.98; that is not a net cash-loss value because issue categories may overlap or describe customer/operational exposure.

## 4. Webhook verification

Production replay of the supplied fixture verified:

- 3,619 distinct event IDs stored and signature-valid.
- 3,372 payment captures, 199 failed payments, 44 processed refunds and 4 failed refunds.
- 120 deliberate duplicate deliveries acknowledged without duplicate event writes.
- One deliberately forged delivery rejected with HTTP 401.
- The resulting payment/refund ledger matched the independently computed fixture state.
- An intentionally invalid-signature request through the new frontend's webhook proxy also returned HTTP 401.

Capture/refund webhooks prove gateway activity; they do not prove bank credit. The cash bridge remains based on settlement, courier remittance and bank-statement evidence.

## 5. Test/build evidence

- Python regression suite: **16/16 passed** in the prepared project workspace with the original challenge input pack available.
- Python compilation and JavaScript/JSX transpile checks passed.
- Presentation root `/`: HTTP 200.
- Proxied `/api/summary`, `/api/exceptions`, `/api/live-ledger`: HTTP 200.
- Proxied `/webhooks/payments` with invalid signature: HTTP 401, `Invalid HMAC signature`.
- Synthetic January 2027 dynamic-month smoke test passed.

**Build caveat:** a new Next.js production `next build` for the v1.3.0 source refresh has not been confirmed. The v1.3.1 presentation frontend is a separate static Vercel deployment with rewrites and does not require a Next.js build. The existing backend v1.2.1 remains the system of record.

## 6. Repository content

The GitHub repository includes:
- `app/page.js`, `app/layout.js`, `app/globals.css`;
- API routes for summary, exceptions, live ledger and signed payment/refund webhooks;
- `src/reconcile.py`, package metadata and SQL migration;
- unit/integration-style tests, webhook fixture emitter and environment template;
- output summary and the exact 51-row exceptions CSV;
- data dictionary, architecture, deployment, demo and submission documentation.

The complete row-level challenge fixture is intentionally excluded from the public repository; restore it from the supplied challenge data pack before rerunning the November dataset tests. No real credentials are committed.

## 7. Requirement status

| Requirement | Status | Evidence / caveat |
|---|---|---|
| Process the supplied ~5,000-order month | PASS | 5,000 November orders |
| Razorpay/Cashfree reconciliation | PASS on supplied data | Capture, settlement net, fees/GST, refunds/disputes and bank matching |
| COD reconciliation | PASS on supplied data | 10-day courier SLA, remittances and bank IMPS matching |
| Refunds/chargebacks | PASS on supplied data | 48 refund rows and dispute states |
| Required exception CSV schema | PASS | Exact five columns; 51 rows |
| Cash bridge ties to rupee | PASS | Difference ₹0.00 |
| Signed webhook security/idempotency | PASS on replay | 3,619 valid, duplicates deduped, forged event 401 |
| Different real month | NOT VERIFIED | Synthetic January 2027 smoke test only |
| Pilgrim private answer key | NOT VERIFIED | Not present in supplied challenge archive |
| New Next.js production build | NOT VERIFIED | Presentation static frontend is deployed separately |
| Official portal submission | NOT SUBMITTED | Portal URL/workflow not provided |

## 8. Security and limitations

- Challenge dataset and webhook fixture secret are test material. Rotate the signing secret before any real gateway integration.
- No live merchant gateway credentials or actual bank/courier feeds are connected.
- Authentication, RBAC, tenant isolation, reviewed data import, key rotation, alerting and production operational hardening remain future work.
- Earlier build logs reported two dependency audit findings (one moderate, one high); a current remediation run has not been recorded.

## 9. Local run

After placing the original Pilgrim data exports into `data/`:

```bash
python src/reconcile.py
python -m unittest discover -s tests -v
npm install
cp .env.example .env.local
# Set DATABASE_URL and WEBHOOK_SECRET server-side.
npm run dev
```

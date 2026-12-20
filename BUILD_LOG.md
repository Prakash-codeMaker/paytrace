# BUILD_LOG.md — PayTrace / Pilgrim Project 02

_Last updated: 20 December 2026 (Asia/Kolkata)._

## Delivered system

PayTrace reconciles prepaid order payments, Razorpay/Cashfree settlement batches, COD courier remittances, bank credits, refunds and chargebacks. It generates the required exception CSV and a rupee-exact cash bridge. The application includes a PostgreSQL-backed Next.js API, HMAC-verified webhook receiver, reconciliation dashboard and responsive presentation frontend.

## Production URLs

- Presentation frontend v1.3.1: https://paytrace-command-center.vercel.app
- Existing Next.js/PostgreSQL backend v1.2.1: https://pilgrim-paytrace.vercel.app
- 3:25 production demo recording: https://files.catbox.moe/pyu2rq.mp4
- Exact static presentation frontend package: https://files.catbox.moe/cwqh98.gz

The two deployments are deliberately separate. The v1.3.1 presentation is a static HTML/CSS/JavaScript deployment whose Vercel rewrites proxy `/api/*` and `/webhooks/payments` to the existing backend. It does not replace or redeploy the database-backed API. The Next.js v1.3.0 source refresh is provided in the submitted source archive; a successful fresh `next build` for that refresh was not confirmed.

## Supplied November 2026 dataset

- 5,000 store orders: 3,354 prepaid, 1,586 COD, 60 no-payment.
- 48 refunds: 44 processed, 4 failed.
- 51 exception rows across 12 issue types.
- Required CSV columns: `issue_type,order_id,payment_id,amount,explanation`.

### Cash bridge

| Flow | Expected | Received | In transit | Cash exceptions |
|---|---:|---:|---:|---:|
| Razorpay + Cashfree | ₹35,69,829.56 | ₹34,83,490.98 | ₹0.00 | ₹86,338.58 |
| COD | ₹17,97,238.05 | ₹16,01,229.15 | ₹1,85,327.35 | ₹10,681.55 |
| **Total** | **₹53,67,067.61** | **₹50,84,720.13** | **₹1,85,327.35** | **₹97,020.13** |

The bridge ties: expected = received + in-transit + explained cash exceptions; difference **₹0.00**. Exception-row exposure totals ₹118,600.98 and is not a net cash-loss number because some categories overlap or represent customer/operational risk.

## Webhook production replay

- 3,619 distinct event IDs stored and signature-verified.
- Payment states: 3,372 captured, 199 failed.
- Refund states: 44 processed, 4 failed.
- 120 extra duplicate deliveries were acknowledged without duplicate event writes.
- One forged signature was rejected with HTTP 401.
- Independently computed expected fixture state matched the production payment/refund ledger.
- A further deliberately invalid-signature request through the new presentation domain also returned HTTP 401.

Webhook captures/refunds are evidence of gateway activity, not proof of bank credit. Cash bridge recognition remains tied to settlement, courier remittance and bank-statement evidence.

## Tests and endpoint checks

- Python regression suite in the v1.3.0 source package: 16/16 passed.
- Python compilation and JavaScript/JSX syntax checks passed in the source validation session.
- Presentation root `/`: HTTP 200.
- Proxied `/api/summary`, `/api/exceptions`, `/api/live-ledger`: HTTP 200.
- Proxied `/webhooks/payments` with an invalid signature: HTTP 401, `Invalid HMAC signature`.
- New-month coverage: synthetic January 2027 smoke test passed.

## Requirement assessment

| Requirement | Status |
|---|---|
| Supplied 5,000-order month | PASS |
| Gateway and COD reconciliation | PASS on supplied dataset |
| Refund/chargeback handling | PASS on supplied dataset |
| Exact exception CSV schema | PASS |
| Cash bridge ties to the rupee | PASS |
| Signed, idempotent webhook receiver | Production fixture replay passed |
| Duplicate delivery handling | PASS |
| Out-of-order state protection | Covered by implementation and replay |
| New real month | NOT VERIFIED; only synthetic month test available |
| Official private answer-key match | NOT VERIFIED; answer key was not supplied |

## Local run

Requirements: Python 3.10+, Node.js 20+, npm and PostgreSQL for API routes.

```bash
python -m unittest discover -s tests -v
python src/reconcile.py
npm install
cp .env.example .env.local
# Set DATABASE_URL and WEBHOOK_SECRET in .env.local
npm run dev
```

For a different month, supply `--month YYYY-MM` and, where needed, `--snapshot-cutoff ISO-8601`; do not rewrite the engine.

## Security and limitations

- Challenge rows and webhook fixture secret are synthetic test material. Rotate the signing secret before any real gateway integration. Never commit real credentials.
- No live merchant gateway OAuth/API credentials or real bank/courier feeds are connected.
- Authentication, role-based access, multi-tenant isolation, reviewed file import, alerting and operational hardening remain future production work.
- Earlier deployment build logs reported two dependency audit findings (one moderate, one high); remediation has not been verified here.
- No private answer key or real second-month interview dataset was included in the challenge archive.

## Submission state

- Live frontend, backend/API, code source package, build log and 3:25 demonstration recording are prepared.
- The GitHub repository is being populated with this source and documentation.
- The official assessment portal has not been submitted because its submission URL/account workflow has not been provided.

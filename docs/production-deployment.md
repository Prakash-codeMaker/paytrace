# Production deployment verification — PayTrace presentation frontend v1.3.1

**Presentation URL:** https://paytrace-command-center.vercel.app  
**Backend origin:** https://pilgrim-paytrace.vercel.app

## Verified requests

| Request | Result |
|---|---|
| `GET /` | HTTP 200, HTML page returned |
| `GET /api/summary` | HTTP 200, November 2026 summary returned |
| `GET /api/exceptions` | HTTP 200, exception rows returned |
| `GET /api/live-ledger` | HTTP 200, event/payment/refund summary returned |
| `POST /webhooks/payments` with invalid signature | HTTP 401, `Invalid HMAC signature` |

At verification time the live ledger reported 3,619 total and verified events, 3,372 captured payments, 199 failed payments, 44 processed refunds and 4 failed refunds.

## Separation of responsibilities

The presentation project is a static HTML/CSS/JavaScript frontend. Vercel rewrites proxy `/api/*` and `/webhooks/payments` to the known production backend. The frontend does not independently process or store reconciliation data. The original backend and database were not redeployed as part of the frontend redesign.

## Known caveat

The Next.js source refresh is v1.3.0; this static presentation deployment is v1.3.1. A fresh Next.js production build for v1.3.0 has not been verified.

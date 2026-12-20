# PayTrace — final assignment checklist

**Repository:** https://github.com/Prakash-codeMaker/paytrace  
**Presentation:** https://paytrace-command-center.vercel.app  
**Backend/API:** https://pilgrim-paytrace.vercel.app  
**Recording:** https://files.catbox.moe/pyu2rq.mp4 (3:25)

## Submission items

| Requirement | Status | Notes |
|---|---|---|
| Live link | READY | New PayTrace Command Center frontend |
| Public code repository | READY | Source and documentation are committed to `main` |
| Commit as you go | READY | Individual commits recorded for project source/docs |
| 3–5 minute recording | READY | Real deployed-app walkthrough, 3:25 |
| `BUILD_LOG.md` | READY | Contains verified implementation and deployment status |
| Official portal submission | NOT SUBMITTED | Portal workflow/URL not supplied |

## Assignment acceptance evidence

- November 2026 source dataset: 5,000 orders, 51 exception records, 12 issue types.
- Cash bridge: expected ₹5,367,067.61 = received ₹5,084,720.13 + in-transit ₹185,327.35 + explained cash exceptions ₹97,020.13; difference ₹0.00.
- Exception export: exact required columns `issue_type,order_id,payment_id,amount,explanation`.
- Webhook replay: 3,619 distinct verified events; 120 duplicate deliveries deduplicated; forged signature rejected with HTTP 401; final ledger state matched fixture-derived expected counts.
- Python regression tests: 16/16 passed in the prepared workspace with the original challenge data pack present.
- Frontend root/API proxy endpoints returned HTTP 200; invalid-signature webhook proxy returned HTTP 401.

## Materials in this repository

- Next.js app and CSS, API routes and webhook handler.
- Python Decimal reconciliation engine.
- PostgreSQL migration.
- Tests and webhook emitter.
- `output/summary.json` and `output/exceptions.csv`.
- Data dictionary and architecture/deployment/demo documentation.

## Explicit limitations

1. The full row-level challenge CSV/JSONL inputs are not duplicated in the public GitHub repo. Download the original assignment data pack and extract its files into `data/` before rerunning the full November dataset tests or full webhook emitter.
2. Pilgrim's private answer key was not supplied. Official hidden-test output equivalence is not certified.
3. No actual second-month interview dataset was supplied. Only the synthetic January 2027 smoke test was run.
4. The v1.3.1 presentation is a static frontend deployment that proxies to the existing v1.2.1 PostgreSQL backend. A fresh Next.js v1.3.0 production build was not verified.

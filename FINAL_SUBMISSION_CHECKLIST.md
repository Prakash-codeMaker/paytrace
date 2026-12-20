# PayTrace — final submission checklist

**As of 20 December 2026**

| Deliverable | Status | Evidence |
|---|---|---|
| Live frontend | READY | https://paytrace-command-center.vercel.app |
| Backend/API | READY | https://pilgrim-paytrace.vercel.app |
| Public code repository | IN PROGRESS | https://github.com/Prakash-codeMaker/paytrace |
| Build log | READY | [BUILD_LOG.md](BUILD_LOG.md) |
| Demo recording | READY | 3:25 MP4: https://files.catbox.moe/pyu2rq.mp4 |
| Official portal submission | NOT SUBMITTED | Portal destination not supplied |
| Private answer-key match | NOT VERIFIED | Official key not in provided archive |
| Different real month | NOT VERIFIED | Synthetic January 2027 smoke test only |

## Engineering evidence

- November dataset: 5,000 orders; 51 exception rows across 12 issue types.
- Cash bridge: expected ₹5,367,067.61 = received ₹5,084,720.13 + in-transit ₹185,327.35 + cash exceptions ₹97,020.13; difference ₹0.00.
- Python regression suite in the source package: 16/16 tests passed.
- Webhook replay: 3,619 unique verified events; 120 duplicate deliveries deduplicated; forged event rejected with HTTP 401.
- New frontend API proxies returned HTTP 200; invalid-signature webhook proxy returned HTTP 401.

## Important deployment distinction

The production presentation site (v1.3.1) is a static HTML/CSS/JavaScript deployment with Vercel rewrites. The original backend (v1.2.1) remains the PostgreSQL-backed system of record. The Next.js source refresh (v1.3.0) has not been confirmed by a fresh production `next build`.

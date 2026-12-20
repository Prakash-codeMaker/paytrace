# Architecture

```text
Monthly source exports                         Live webhook stream
(order, gateway, refunds,                     (Razorpay + Cashfree)
chargebacks, settlement, COD, bank)                    |
          |                                            v
          v                                  Verify raw-body HMAC-SHA256
  Python Decimal engine                     + event ID / provider / schema
  - infer YYYY-MM                                 + event timestamp
  - normalize paise / rupees                               |
  - normalize UTC / IST                                    v
  - match payment / settlement / bank            PostgreSQL webhook_events
  - match COD / remittance / bank                  (idempotency ledger)
  - calculate cash bridge                                  |
  - fail if bridge does not tie                 +------------+-------------+
          |                                      |                          |
          v                                      v                          v
 output/exceptions.csv                 gateway_payment_ledger    gateway_refund_ledger
 output/summary.json
          |
          v
   Seed / persist snapshot
     in PostgreSQL
          |
          +------------------+
                             v
             Next.js API / finance console
              cash bridge / exception queue /
                  webhook event operations
```

## Money flow

1. Prepaid: store order → gateway payment attempt → captured payment → settlement batch net of gateway fee, GST, refund and dispute adjustments → bank credit matched by UTR.
2. COD: store order → delivered → courier collection → remittance batch → bank credit matched by IMPS reference.
3. Refund/dispute: gateway refund or chargeback changes the net settlement amount. Failed refunds and open/lost disputes remain separate operational issues.

## Webhook state ordering

The receiver reads raw request bytes, verifies HMAC-SHA256, validates header/body event identity, provider and schema, persists the unique event ID, and upserts a gateway-scoped payment or refund state only when the incoming event time is not older than the stored state. Related database writes run in a transaction.

## Cash bridge

`expected = received + in_transit + exceptions`

The bridge is rejected if the difference is non-zero. Operational risks such as duplicate captures and failed refunds are shown in the exception queue but are not blindly counted as missing bank cash.

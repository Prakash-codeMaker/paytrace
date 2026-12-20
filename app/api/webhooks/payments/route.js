import { createHmac, timingSafeEqual } from 'node:crypto';
import { Pool } from 'pg';

export const dynamic = 'force-dynamic';
export const runtime = 'nodejs';
const MAX_BODY_BYTES = 64 * 1024;
const globalForPg = globalThis;
const pool = globalForPg.paytracePool || new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: process.env.DATABASE_URL?.includes('neon.tech') ? { rejectUnauthorized: false } : undefined,
  max: 5,
  idleTimeoutMillis: 10000,
  connectionTimeoutMillis: 8000
});
if (process.env.NODE_ENV !== 'production') globalForPg.paytracePool = pool;

function secureHexEqual(actualHex, expectedHex) {
  if (typeof actualHex !== 'string' || !/^[a-f0-9]{64}$/i.test(actualHex)) return false;
  const actual = Buffer.from(actualHex, 'hex');
  const expected = Buffer.from(expectedHex, 'hex');
  return actual.length === expected.length && timingSafeEqual(actual, expected);
}

export async function POST(request) {
  const secret = process.env.WEBHOOK_SECRET;
  if (!secret || !process.env.DATABASE_URL) {
    return Response.json({ error: 'Webhook endpoint is not configured' }, { status: 503 });
  }

  const raw = await request.text();
  if (Buffer.byteLength(raw, 'utf8') > MAX_BODY_BYTES) {
    return Response.json({ error: 'Webhook body exceeds 64 KB limit' }, { status: 413 });
  }

  // Verify the exact raw request bytes before parsing or trusting any field.
  const suppliedSignature = request.headers.get('x-signature') || '';
  const expectedSignature = createHmac('sha256', secret).update(raw, 'utf8').digest('hex');
  if (!secureHexEqual(suppliedSignature, expectedSignature)) {
    return Response.json({ error: 'Invalid HMAC signature' }, { status: 401 });
  }

  let event;
  try { event = JSON.parse(raw); }
  catch { return Response.json({ error: 'Invalid JSON body' }, { status: 400 }); }

  const eventId = String(event?.id || '');
  const headerEventId = request.headers.get('x-event-id') || '';
  const eventType = String(event?.type || '');
  const data = event?.data || {};
  const gateway = String(data.gateway || '').toLowerCase();
  const paymentId = String(data.payment_id || '');
  const orderId = data.order_id == null ? null : String(data.order_id);
  const createdAt = new Date(event?.created_at || '');
  const validTypes = new Set(['payment.captured', 'payment.failed', 'refund.processed', 'refund.failed']);

  if (!eventId || eventId.length > 160 || eventId !== headerEventId) {
    return Response.json({ error: 'X-Event-Id must match event.id' }, { status: 400 });
  }
  if (!validTypes.has(eventType)) return Response.json({ error: 'Unsupported event type' }, { status: 422 });
  if (!['razorpay', 'cashfree'].includes(gateway) || !paymentId || paymentId.length > 180) {
    return Response.json({ error: 'Invalid gateway or payment identifier' }, { status: 400 });
  }
  if (!Number.isFinite(createdAt.getTime())) return Response.json({ error: 'Invalid event timestamp' }, { status: 400 });
  const amount = Number(data.amount);
  if (!Number.isFinite(amount) || amount < 0) return Response.json({ error: 'Invalid event amount' }, { status: 400 });

  const isRefund = eventType.startsWith('refund.');
  const refundId = String(data.refund_id || '');
  if (isRefund && (!refundId || refundId.length > 180)) {
    return Response.json({ error: 'Refund events require refund_id' }, { status: 400 });
  }

  const client = await pool.connect();
  try {
    await client.query('BEGIN');
    const inserted = await client.query(
      `INSERT INTO webhook_events
        (event_id,gateway,event_type,payment_id,order_id,amount,event_created_at,payload,signature_valid)
       VALUES ($1,$2,$3,$4,$5,$6,$7,$8::jsonb,true)
       ON CONFLICT (event_id) DO NOTHING
       RETURNING event_id`,
      [eventId, gateway, eventType, paymentId, orderId, amount, createdAt.toISOString(), raw]
    );

    if (inserted.rowCount === 0) {
      await client.query('COMMIT');
      return Response.json({ ok: true, duplicate: true, event_id: eventId });
    }

    if (eventType === 'payment.captured' || eventType === 'payment.failed') {
      const status = eventType === 'payment.captured' ? 'captured' : 'failed';
      await client.query(
        `INSERT INTO gateway_payment_ledger
          (gateway,payment_id,order_id,amount,status,event_created_at,source_event_id,updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,now())
         ON CONFLICT (gateway,payment_id) DO UPDATE SET
           order_id=COALESCE(EXCLUDED.order_id,gateway_payment_ledger.order_id),
           amount=EXCLUDED.amount,
           status=EXCLUDED.status,
           event_created_at=EXCLUDED.event_created_at,
           source_event_id=EXCLUDED.source_event_id,
           updated_at=now()
         WHERE EXCLUDED.event_created_at >= gateway_payment_ledger.event_created_at`,
        [gateway, paymentId, orderId, amount, status, createdAt.toISOString(), eventId]
      );
    } else {
      const status = eventType === 'refund.processed' ? 'processed' : 'failed';
      await client.query(
        `INSERT INTO gateway_refund_ledger
          (gateway,refund_id,payment_id,order_id,amount,status,event_created_at,source_event_id,updated_at)
         VALUES ($1,$2,$3,$4,$5,$6,$7,$8,now())
         ON CONFLICT (gateway,refund_id) DO UPDATE SET
           payment_id=EXCLUDED.payment_id,
           order_id=COALESCE(EXCLUDED.order_id,gateway_refund_ledger.order_id),
           amount=EXCLUDED.amount,
           status=EXCLUDED.status,
           event_created_at=EXCLUDED.event_created_at,
           source_event_id=EXCLUDED.source_event_id,
           updated_at=now()
         WHERE EXCLUDED.event_created_at >= gateway_refund_ledger.event_created_at`,
        [gateway, refundId, paymentId, orderId, amount, status, createdAt.toISOString(), eventId]
      );
    }

    await client.query('COMMIT');
    return Response.json({ ok: true, duplicate: false, event_id: eventId, ledger: isRefund ? 'refund' : 'payment' });
  } catch (error) {
    await client.query('ROLLBACK');
    console.error('signed webhook persistence failed', error);
    return Response.json({ error: 'Could not persist the verified webhook' }, { status: 500 });
  } finally {
    client.release();
  }
}

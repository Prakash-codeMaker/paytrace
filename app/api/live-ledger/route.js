import { Pool } from 'pg';
export const dynamic = 'force-dynamic';
const globalForPg = globalThis;
const pool = globalForPg.paytracePool || new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: process.env.DATABASE_URL?.includes('neon.tech') ? { rejectUnauthorized: false } : undefined,
  max: 4,
  connectionTimeoutMillis: 8000
});
if (process.env.NODE_ENV !== 'production') globalForPg.paytracePool = pool;

export async function GET() {
  if (!process.env.DATABASE_URL) return Response.json({ error: 'DATABASE_URL is not configured' }, { status: 503 });
  try {
    const [events, payments, refunds, latest] = await Promise.all([
      pool.query(`SELECT COUNT(*)::int AS total_events, COUNT(*) FILTER (WHERE signature_valid)::int AS verified_events FROM webhook_events`),
      pool.query(`SELECT status, COUNT(*)::int AS count FROM gateway_payment_ledger GROUP BY status`),
      pool.query(`SELECT status, COUNT(*)::int AS count FROM gateway_refund_ledger GROUP BY status`),
      pool.query(`SELECT event_id,event_type,gateway,payment_id,received_at FROM webhook_events ORDER BY received_at DESC LIMIT 8`)
    ]);
    const paymentCounts = Object.fromEntries(payments.rows.map(row => [row.status, row.count]));
    const refundCounts = Object.fromEntries(refunds.rows.map(row => [row.status, row.count]));
    return Response.json({
      events: events.rows[0],
      payments: { captured: paymentCounts.captured || 0, failed: paymentCounts.failed || 0 },
      refunds: { processed: refundCounts.processed || 0, failed: refundCounts.failed || 0 },
      latest: latest.rows
    }, { headers: { 'Cache-Control': 'no-store' } });
  } catch (error) {
    console.error('live ledger read failed', error);
    return Response.json({ error: 'Could not read live webhook ledger' }, { status: 500 });
  }
}

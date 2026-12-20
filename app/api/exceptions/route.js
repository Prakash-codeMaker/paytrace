import { Pool } from 'pg';
export const dynamic = 'force-dynamic';
const globalForPg = globalThis;
const pool = globalForPg.paytracePool || new Pool({
  connectionString: process.env.DATABASE_URL,
  ssl: process.env.DATABASE_URL?.includes('neon.tech') ? { rejectUnauthorized: false } : undefined,
  max: 5,
  idleTimeoutMillis: 10000,
  connectionTimeoutMillis: 8000
});
if (process.env.NODE_ENV !== 'production') globalForPg.paytracePool = pool;

function csvCell(value) { return `"${String(value ?? '').replaceAll('"', '""')}"`; }
export async function GET(request) {
  if (!process.env.DATABASE_URL) return Response.json({ error: 'DATABASE_URL is not configured' }, { status: 503 });
  const { searchParams } = new URL(request.url);
  const term = (searchParams.get('q') || '').slice(0, 120);
  const type = (searchParams.get('type') || '').slice(0, 80);
  try {
    const { rows } = await pool.query(
      `SELECT e.issue_type, e.order_id, e.payment_id, e.amount::text AS amount, e.explanation
       FROM exception_items e JOIN reconciliation_runs r ON r.id = e.run_id
       WHERE r.id = (SELECT id FROM reconciliation_runs ORDER BY created_at DESC LIMIT 1)
         AND ($1 = '' OR e.issue_type = $1)
         AND ($2 = '' OR e.order_id ILIKE '%' || $2 || '%' OR e.payment_id ILIKE '%' || $2 || '%' OR e.explanation ILIKE '%' || $2 || '%')
       ORDER BY e.amount DESC, e.issue_type, e.order_id`, [type, term]
    );
    if (searchParams.get('format') === 'csv') {
      const header = ['issue_type','order_id','payment_id','amount','explanation'];
      const body = [header.join(','), ...rows.map(r => header.map(k => csvCell(r[k])).join(','))].join('\r\n');
      return new Response(body, { headers: {
        'Content-Type': 'text/csv; charset=utf-8',
        'Content-Disposition': 'attachment; filename="exceptions.csv"',
        'Cache-Control': 'no-store'
      }});
    }
    return Response.json({ rows, count: rows.length }, { headers: { 'Cache-Control': 'no-store' } });
  } catch (error) {
    console.error('exception query failed', error);
    return Response.json({ error: 'Could not load exception items' }, { status: 500 });
  }
}

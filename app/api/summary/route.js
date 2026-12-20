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

export async function GET() {
  if (!process.env.DATABASE_URL) return Response.json({ error: 'DATABASE_URL is not configured' }, { status: 503 });
  try {
    const { rows } = await pool.query(
      `SELECT r.id, r.period, r.snapshot_cutoff, r.summary, r.created_at,
        (SELECT COUNT(*)::int FROM exception_items e WHERE e.run_id = r.id) AS exception_rows
       FROM reconciliation_runs r ORDER BY r.created_at DESC LIMIT 1`
    );
    if (!rows.length) return Response.json({ error: 'No reconciliation run has been seeded yet' }, { status: 404 });
    const row = rows[0];
    return Response.json({ ...row, database: 'connected' }, { headers: { 'Cache-Control': 'no-store' } });
  } catch (error) {
    console.error('summary read failed', error);
    return Response.json({ error: 'Could not read reconciliation data' }, { status: 500 });
  }
}

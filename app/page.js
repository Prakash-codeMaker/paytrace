'use client';

import { useEffect, useMemo, useState } from 'react';

const money = value => new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', minimumFractionDigits: 2, maximumFractionDigits: 2
}).format(Number(value || 0));
const number = value => new Intl.NumberFormat('en-IN').format(Number(value || 0));
const label = value => String(value || '').replaceAll('_', ' ').toLowerCase().replace(/\b\w/g, c => c.toUpperCase());
const dateTime = value => value ? new Date(value).toLocaleString('en-IN', { timeZone: 'Asia/Kolkata', dateStyle: 'medium', timeStyle: 'short' }) : '—';

function Icon({ name, size = 18 }) {
  const common = { width: size, height: size, viewBox: '0 0 24 24', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round', 'aria-hidden': true };
  const paths = {
    grid: <><rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/></>,
    alert: <><path d="m12 3 9 16H3L12 3Z"/><path d="M12 9v4m0 3h.01"/></>,
    activity: <><path d="M3 12h4l3-8 4 16 3-8h4"/></>,
    arrow: <><path d="M7 17 17 7M7 7h10v10"/></>,
    refresh: <><path d="M20 7v5h-5"/><path d="M4 17v-5h5"/><path d="M5.7 9A7 7 0 0 1 18 6l2 6M4 12l2 6a7 7 0 0 0 12.3-3"/></>,
    search: <><circle cx="10.8" cy="10.8" r="6.8"/><path d="m16 16 4.5 4.5"/></>,
    download: <><path d="M12 3v12m-5-5 5 5 5-5"/><path d="M4 17v3h16v-3"/></>,
    chevron: <path d="m9 18 6-6-6-6"/>,
    shield: <><path d="M12 3 20 6v5c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6l8-3Z"/><path d="m9 12 2 2 4-4"/></>,
    clock: <><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></>,
    wallet: <><rect x="3" y="5" width="18" height="15" rx="2"/><path d="M3 8h18M16 14h2"/><path d="M6 5V3h12v2"/></>,
    layers: <><path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="m3 12 9 5 9-5M3 16l9 5 9-5"/></>,
    copy: <><rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></>,
    check: <path d="m5 12 4 4L19 6"/>,
    plus: <path d="M12 5v14M5 12h14"/>,
    menu: <><path d="M4 7h16M4 12h16M4 17h16"/></>,
  };
  return <svg {...common}>{paths[name] || paths.grid}</svg>;
}

export default function Home() {
  const [summary, setSummary] = useState(null);
  const [items, setItems] = useState([]);
  const [query, setQuery] = useState('');
  const [type, setType] = useState('ALL');
  const [activeTab, setActiveTab] = useState('Overview');
  const [busy, setBusy] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [liveLedger, setLiveLedger] = useState(null);
  const [copied, setCopied] = useState(false);
  const [endpointOrigin, setEndpointOrigin] = useState('https://paytrace-command-center.vercel.app');

  async function loadData(initial = false) {
    if (!initial) setRefreshing(true);
    setError('');
    try {
      const [s, e, l] = await Promise.all([
        fetch('/api/summary', { cache: 'no-store' }),
        fetch('/api/exceptions', { cache: 'no-store' }),
        fetch('/api/live-ledger', { cache: 'no-store' })
      ]);
      if (!s.ok || !e.ok) throw new Error('The reconciliation service could not return the latest snapshot.');
      const [summaryJson, exceptionsJson] = await Promise.all([s.json(), e.json()]);
      setSummary(summaryJson);
      setItems(exceptionsJson.rows || []);
      setLiveLedger(l.ok ? await l.json() : null);
    } catch (err) {
      setError(err.message || 'Could not load the reconciliation data.');
    } finally {
      setBusy(false);
      setRefreshing(false);
    }
  }
  useEffect(() => { loadData(true); setEndpointOrigin(window.location.origin); }, []);

  const byType = summary?.summary?.exceptions?.by_type || {};
  const types = Object.keys(byType).sort((a, b) => (byType[b].count || 0) - (byType[a].count || 0));
  const filtered = useMemo(() => items.filter(row =>
    (type === 'ALL' || row.issue_type === type) &&
    (!query || [row.issue_type, row.order_id, row.payment_id, row.explanation].join(' ').toLowerCase().includes(query.toLowerCase()))
  ), [items, type, query]);

  const bankMissing = Number(byType.SETTLEMENT_NOT_IN_BANK?.amount || 0);
  const missingPaid = Number(byType.ORDER_MARKED_PAID_WITHOUT_CAPTURE?.count || 0);
  const overdueCod = Number(byType.COD_REMITTANCE_OVERDUE?.count || 0);
  const cash = summary?.summary?.cash_position;
  const cashTotal = cash?.total;
  const periodLabel = summary?.period || summary?.summary?.period || 'Current period';
  const cutoffLabel = summary?.snapshot_cutoff ? `${dateTime(summary.snapshot_cutoff)} IST` : 'Snapshot cutoff unavailable';
  const exceptionCount = summary?.summary?.exceptions?.count ?? items.length;
  const totalOrders = summary?.summary?.orders?.total || 0;
  const verifiedEvents = Number(liveLedger?.events?.verified_events || 0);
  const maxCount = Math.max(1, ...types.slice(0, 7).map(t => byType[t].count || 0));
  const accountTotal = cashTotal ? Number(cashTotal.received || 0) + Number(cashTotal.in_transit || 0) + Number(cashTotal.exceptions || 0) : 0;
  const accountedPercent = cashTotal?.expected ? Math.min(100, accountTotal / Number(cashTotal.expected) * 100) : 0;
  const receivedPercent = cashTotal?.expected ? Number(cashTotal.received || 0) / Number(cashTotal.expected) * 100 : 0;
  const transitPercent = cashTotal?.expected ? Number(cashTotal.in_transit || 0) / Number(cashTotal.expected) * 100 : 0;
  const exceptionPercent = cashTotal?.expected ? Number(cashTotal.exceptions || 0) / Number(cashTotal.expected) * 100 : 0;
  const latestExceptions = [...items].sort((a, b) => Number(b.amount) - Number(a.amount)).slice(0, 5);
  const hasLive = verifiedEvents > 0;

  async function copyEndpoint() {
    try {
      await navigator.clipboard.writeText(`${window.location.origin}/webhooks/payments`);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      setError('Clipboard access was blocked by the browser.');
    }
  }

  const tabs = [
    { name: 'Overview', icon: 'grid', group: 'Workspace' },
    { name: 'Exceptions', icon: 'alert', count: exceptionCount },
    { name: 'Webhook events', icon: 'activity' },
  ];

  return <main className="app-shell">
    <aside className="sidebar">
      <a className="brand" href="#overview" onClick={() => setActiveTab('Overview')} aria-label="PayTrace home">
        <span className="brand-symbol"><span /></span>
        <span className="brand-copy"><strong>paytrace</strong><small>PAYMENT INTELLIGENCE</small></span>
      </a>

      <div className="workspace-switcher">
        <div className="workspace-avatar">P</div>
        <div className="workspace-copy"><strong>Pilgrim Commerce</strong><small>Business workspace</small></div>
        <span className="workspace-chevron"><Icon name="chevron" size={15}/></span>
      </div>

      <div className="sidebar-label">{tabs[0].group}</div>
      <nav className="sidebar-nav" aria-label="Main navigation">
        {tabs.map((tab, index) => <button key={tab.name} className={`nav-link ${activeTab === tab.name ? 'selected' : ''}`} onClick={() => setActiveTab(tab.name)}>
          <span className="nav-icon"><Icon name={tab.icon} size={18}/></span>
          <span>{tab.name}</span>
          {tab.count !== undefined && <span className="nav-count">{tab.count}</span>}
          {activeTab === tab.name && <span className="nav-active-rail"/>}
        </button>)}
      </nav>

      <div className="sidebar-lower">
        <div className="sidebar-label">System</div>
        <div className="system-card"><span className="system-indicator"><i/></span><div><strong>All systems operational</strong><small>PostgreSQL · Live API</small></div></div>
        <div className="profile-row"><div className="profile-avatar">PJ</div><div className="profile-copy"><strong>Finance operator</strong><small>Administrator</small></div><button className="profile-menu" aria-label="Profile menu">•••</button></div>
      </div>
    </aside>

    <section className="main-area">
      <header className="topbar">
        <div className="breadcrumbs"><span>Workspace</span><Icon name="chevron" size={13}/><strong>{activeTab === 'Webhook events' ? 'Webhook operations' : activeTab}</strong></div>
        <div className="topbar-actions">
          <span className="environment-pill"><i/> Production</span>
          <span className="period-pill">{periodLabel}</span>
          <button className="top-avatar" aria-label="Account">PJ</button>
        </div>
      </header>

      <div className="page-content">
        <div className="page-intro">
          <div>
            <div className="eyebrow"><span className="eyebrow-dot"/> PAYMENT OPERATIONS <span className="eyebrow-slash">/</span> MONTHLY CLOSE</div>
            <h1>{activeTab === 'Overview' ? 'Good afternoon. Here’s your money, accounted for.' : activeTab === 'Exceptions' ? 'Exception workspace' : 'Webhook operations'}</h1>
            <p className="page-subtitle">{activeTab === 'Overview' ? 'A clear view of every payment, payout and rupee moving through your business.' : activeTab === 'Exceptions' ? 'Find, filter and investigate every reconciliation issue in this period.' : 'Inspect signed gateway events and the evidence they add to your reconciliation.'}</p>
          </div>
          <button className={`refresh-button ${refreshing ? 'is-refreshing' : ''}`} onClick={() => loadData()} disabled={refreshing}>
            <Icon name="refresh" size={16}/><span>{refreshing ? 'Refreshing' : 'Refresh data'}</span>
          </button>
        </div>

        {error && <div className="error-banner"><span>{error}</span><button onClick={() => loadData()}>Try again</button></div>}

        {activeTab === 'Overview' && <>
          <section className="hero-card">
            <div className="hero-orb orb-one"/><div className="hero-orb orb-two"/><div className="hero-gridlines"/>
            <div className="hero-main">
              <div className="hero-status"><span className="hero-status-dot"/> RECONCILIATION SNAPSHOT <span className="hero-status-divider">·</span> {periodLabel}</div>
              <div className="hero-heading">Your money.<br/><em>All in one picture.</em></div>
              <p className="hero-description">Expected funds are accounted for across gateway settlements, courier remittances and documented exceptions.</p>
              <div className="hero-bottom">
                <div className="hero-value-wrap"><span className="hero-value-label">Total expected cash</span><strong>{busy ? 'Loading…' : money(cashTotal?.expected)}</strong><span className="hero-value-foot">{number(totalOrders)} orders in this snapshot</span></div>
                <div className="hero-divider"/>
                <div className="hero-reconciled"><div className="hero-check"><Icon name="check" size={17}/></div><div><strong>{cashTotal?.reconciled ? 'Tied to the rupee' : 'Review required'}</strong><span>{accountedPercent.toFixed(1)}% accounted for</span></div></div>
              </div>
            </div>
            <div className="hero-side">
              <div className="hero-ring" style={{'--ring-progress': `${accountedPercent}%`}}><div className="ring-inner"><strong>{cashTotal?.reconciled ? '100%' : `${accountedPercent.toFixed(0)}%`}</strong><span>ACCOUNTED</span></div></div>
              <div className="hero-ring-caption">Cash position integrity</div>
              <div className="hero-cutoff"><Icon name="clock" size={13}/><span>Snapshot as of <strong>{cutoffLabel}</strong></span></div>
            </div>
            <div className="hero-bottom-glow"/>
          </section>

          <div className="section-heading"><div><span className="section-kicker">AT A GLANCE</span><h2>Reconciliation health</h2></div><span className="section-meta">Latest snapshot <b>·</b> {periodLabel}</span></div>
          <div className="stats-grid">
            <StatCard icon="layers" tint="violet" label="Orders reconciled" value={busy ? '—' : number(totalOrders)} note={`${number(summary?.summary?.orders?.prepaid)} prepaid · ${number(summary?.summary?.orders?.cod)} COD`} trend="Across all payment rails" />
            <StatCard icon="alert" tint="rose" label="Open exception records" value={busy ? '—' : number(exceptionCount)} note="Across all detected issue types" action={() => setActiveTab('Exceptions')} actionLabel="Review queue" />
            <StatCard icon="wallet" tint="amber" label="Cash exceptions" value={busy ? '—' : money(cashTotal?.exceptions)} note="Documented cash bridge variance" />
            <StatCard icon="shield" tint="green" label="Verified gateway events" value={busy ? '—' : number(verifiedEvents)} note={hasLive ? 'HMAC-verified event ledger' : 'Waiting for verified events'} />
          </div>

          <div className="dashboard-grid">
            <section className="surface cash-surface">
              <div className="surface-head"><div><span className="surface-kicker">CASH POSITION</span><h3>Where the money stands</h3><p>Expected cash split by its current, evidenced destination.</p></div><span className={`status-chip ${cashTotal?.reconciled ? 'status-good' : 'status-warn'}`}><i/>{cashTotal?.reconciled ? 'Balanced' : 'Needs review'}</span></div>
              {cashTotal && <>
                <div className="cash-total-row"><div><small>Expected total</small><strong>{money(cashTotal.expected)}</strong></div><div className="cash-total-right"><small>Difference</small><strong className={Number(cashTotal.difference) === 0 ? 'value-good' : 'value-alert'}>{money(cashTotal.difference)}</strong></div></div>
                <div className="cash-stack" role="img" aria-label={`Cash split: ${receivedPercent.toFixed(1)} percent received, ${transitPercent.toFixed(1)} percent in transit, ${exceptionPercent.toFixed(1)} percent exceptions`}><span className="cash-stack-received" style={{width:`${receivedPercent}%`}}/><span className="cash-stack-transit" style={{width:`${transitPercent}%`}}/><span className="cash-stack-exceptions" style={{width:`${exceptionPercent}%`}}/></div>
                <div className="cash-legend">
                  <CashLegend color="teal" label="Received in bank" value={cashTotal.received} percent={receivedPercent}/>
                  <CashLegend color="blue" label="In transit" value={cashTotal.in_transit} percent={transitPercent}/>
                  <CashLegend color="orange" label="Cash exceptions" value={cashTotal.exceptions} percent={exceptionPercent}/>
                </div>
                <div className="cash-breakdown">
                  <div className="breakdown-head"><span>Payment channel</span><span>Expected</span><span>Received</span><span>In transit</span></div>
                  <div className="breakdown-row"><span><i className="channel-dot gateway"/>Gateway settlements<small>Razorpay + Cashfree</small></span><b>{money(cash.gateway.expected)}</b><b>{money(cash.gateway.received)}</b><b>{money(cash.gateway.in_transit)}</b></div>
                  <div className="breakdown-row"><span><i className="channel-dot courier"/>Cash on delivery<small>Courier remittances</small></span><b>{money(cash.cod.expected)}</b><b>{money(cash.cod.received)}</b><b>{money(cash.cod.in_transit)}</b></div>
                </div>
                <div className="cash-footnote"><Icon name="shield" size={14}/><span>Gateway webhooks confirm payment events, not bank credits. Cash changes only when settlement, courier and bank evidence is reconciled.</span></div>
              </>}
              {!cashTotal && <LoadingBlock/>}
            </section>

            <section className="surface live-surface">
              <div className="surface-head"><div><span className="surface-kicker">LIVE SIGNAL</span><h3>Gateway activity</h3><p>Events securely received by PayTrace.</p></div><span className={`live-indicator ${hasLive ? '' : 'live-off'}`}><i/>{hasLive ? 'LIVE' : 'AWAITING'}</span></div>
              <div className="event-total"><strong>{number(verifiedEvents)}</strong><span>verified events</span></div>
              <div className="activity-stats">
                <div><span className="activity-dot captured"/><span>Payments captured</span><strong>{number(liveLedger?.payments?.captured || 0)}</strong></div>
                <div><span className="activity-dot failed"/><span>Payments failed</span><strong>{number(liveLedger?.payments?.failed || 0)}</strong></div>
                <div><span className="activity-dot refund"/><span>Refunds processed</span><strong>{number(liveLedger?.refunds?.processed || 0)}</strong></div>
                <div><span className="activity-dot pending"/><span>Refunds failed</span><strong>{number(liveLedger?.refunds?.failed || 0)}</strong></div>
              </div>
              <div className="live-divider"/>
              <div className="event-feed-title"><strong>Latest signed events</strong><button onClick={() => setActiveTab('Webhook events')}>View ledger <Icon name="arrow" size={13}/></button></div>
              <div className="mini-event-feed">{(liveLedger?.latest || []).slice(0, 3).map(event => <div className="mini-event" key={event.event_id}><span className={`event-icon ${String(event.event_type).includes('refund') ? 'event-refund' : 'event-payment'}`}><Icon name={String(event.event_type).includes('refund') ? 'wallet' : 'activity'} size={14}/></span><div><strong>{label(event.event_type)}</strong><small>{event.gateway} · {event.payment_id}</small></div><time>{dateTime(event.received_at)}</time></div>)}{!liveLedger?.latest?.length && <div className="empty-feed">No verified events received yet.</div>}</div>
            </section>
          </div>

          <div className="lower-grid">
            <section className="surface exceptions-surface">
              <div className="surface-head"><div><span className="surface-kicker">ISSUE BREAKDOWN</span><h3>What needs attention</h3><p>Highest-volume exception categories in this snapshot.</p></div><button className="subtle-link" onClick={() => setActiveTab('Exceptions')}>All exceptions <Icon name="arrow" size={13}/></button></div>
              <div className="issue-bars">{types.slice(0, 7).map((issue, index) => <div className="issue-bar-row" key={issue}><span className="issue-name">{label(issue)}</span><div className="issue-bar-track"><div className={`issue-bar-fill fill-${index % 5}`} style={{width:`${Math.max(3, Number(byType[issue].count || 0) / maxCount * 100)}%`}}/></div><strong>{number(byType[issue].count)}</strong></div>)}{!types.length && <div className="empty-feed">No exception categories available.</div>}</div>
              <div className="chart-footnote"><span><i/> Records by issue type</span><b>{types.length} categories</b></div>
            </section>

            <section className="surface priorities-surface">
              <div className="surface-head"><div><span className="surface-kicker">PRIORITY REVIEW</span><h3>Start here</h3><p>Items worth investigating first.</p></div><span className="priority-counter">03</span></div>
              <Priority icon="wallet" tone="priority-red" title="Gateway payout not in bank" meta="Razorpay · settlement reference" value={bankMissing}/>
              <Priority icon="clock" tone="priority-orange" title="Overdue COD remittances" meta={`${number(overdueCod)} delivered orders · beyond 10 days`} value={byType.COD_REMITTANCE_OVERDUE?.amount}/>
              <Priority icon="alert" tone="priority-violet" title="Order marked paid, no capture" meta={`${number(missingPaid)} store records need review`} value={byType.ORDER_MARKED_PAID_WITHOUT_CAPTURE?.amount}/>
              <p className="priority-caveat">Issue exposures can overlap. Investigate each record before treating amounts as additional cash loss.</p>
            </section>
          </div>

          <section className="surface recent-surface">
            <div className="surface-head"><div><span className="surface-kicker">LATEST FINDINGS</span><h3>Recent exceptions</h3><p>Highest-value records from the current exception queue.</p></div><button className="subtle-link" onClick={() => setActiveTab('Exceptions')}>Open exception queue <Icon name="arrow" size={13}/></button></div>
            <ExceptionTable rows={latestExceptions}/>
          </section>

          <div className="data-note"><span className="data-note-icon">i</span><p><strong>Data quality note</strong> — The Razorpay payment export uses UTC month boundaries while the reporting month is IST. Boundary captures were corroborated against webhook reference events and settlement rows rather than incorrectly flagged as missing.</p></div>
        </>}

        {activeTab === 'Exceptions' && <>
          <div className="exception-intro-strip"><div className="exception-intro-icon"><Icon name="alert" size={19}/></div><div><strong>{number(exceptionCount)} exceptions need review</strong><span>Search across orders and gateway references. Export the exact challenge CSV whenever you need it.</span></div><a className="export-button" href="/api/exceptions?format=csv"><Icon name="download" size={15}/> Export CSV</a></div>
          <section className="surface queue-surface">
            <div className="queue-top"><div><span className="surface-kicker">INVESTIGATION QUEUE</span><h3>All exception records</h3><p>Filter down to the exact payment or order you need to investigate.</p></div><span className="queue-record-count">{filtered.length} <small>records shown</small></span></div>
            <div className="filters"><div className="search-field"><Icon name="search" size={17}/><input placeholder="Search order ID, payment ID or explanation…" value={query} onChange={e => setQuery(e.target.value)}/>{query && <button onClick={() => setQuery('')} aria-label="Clear search">×</button>}</div><label className="select-field"><span>Issue type</span><select value={type} onChange={e => setType(e.target.value)}><option value="ALL">All types</option>{types.map(t => <option key={t} value={t}>{label(t)}</option>)}</select></label><span className="result-count">Showing {number(filtered.length)} of {number(items.length)}</span></div>
            <ExceptionTable rows={filtered}/>
          </section>
        </>}

        {activeTab === 'Webhook events' && <>
          <div className="webhook-hero"><div className="webhook-hero-icon"><Icon name="shield" size={22}/></div><div><span className="surface-kicker">SECURE EVENT INGESTION</span><h2>Your gateway events, verified before they count.</h2><p>PayTrace validates every raw-body HMAC signature, enforces event identity and stores a deduplicated event ledger.</p></div><span className="secure-stamp"><Icon name="check" size={14}/> HMAC-SHA256</span></div>
          <div className="webhook-stats-grid"><StatCard icon="activity" tint="green" label="Verified events" value={number(verifiedEvents)} note="Signature-valid webhook events"/><StatCard icon="wallet" tint="violet" label="Captured payments" value={number(liveLedger?.payments?.captured || 0)} note="Capture events in payment ledger" /><StatCard icon="alert" tint="amber" label="Failed payments" value={number(liveLedger?.payments?.failed || 0)} note="Failed payment events" /><StatCard icon="layers" tint="blue" label="Refunds processed / failed" value={`${number(liveLedger?.refunds?.processed || 0)} / ${number(liveLedger?.refunds?.failed || 0)}`} note="Processed vs failed refund count" /></div>
          <section className="surface endpoint-surface"><div className="surface-head"><div><span className="surface-kicker">PRODUCTION ENDPOINT</span><h3>Webhook destination</h3><p>Use this URL in the gateway dashboard or event emitter.</p></div><span className="endpoint-method">POST</span></div><div className="endpoint-copy"><code>{`${endpointOrigin}/webhooks/payments`}</code><button onClick={copyEndpoint}><Icon name={copied ? 'check' : 'copy'} size={14}/>{copied ? 'Copied' : 'Copy endpoint'}</button></div></section>
          <div className="webhook-detail-grid"><section className="surface controls-surface"><div className="surface-head"><div><span className="surface-kicker">BUILT-IN PROTECTIONS</span><h3>Integrity by design</h3><p>Events are not trusted merely because they arrive.</p></div></div><SecurityItem title="Raw-body HMAC validation" detail="The signature is verified against the exact request bytes."/><SecurityItem title="Timing-safe comparison" detail="Signature bytes are compared without early-exit timing leaks."/><SecurityItem title="Event identity enforcement" detail="The request header must match the event ID in the payload."/><SecurityItem title="Idempotent persistence" detail="A unique event key prevents duplicate deliveries from writing twice."/><SecurityItem title="Out-of-order protection" detail="Older event timestamps cannot overwrite a newer payment state."/></section>
            <section className="surface replay-surface"><div className="surface-head"><div><span className="surface-kicker">REPRODUCIBLE TEST</span><h3>Replay the supplied fixture</h3><p>Run the included emitter against your deployment.</p></div></div><pre><code>{`python3 scripts/webhook_emitter.py \\
  --url https://YOUR-DEPLOYMENT/webhooks/payments \\
  --secret "$WEBHOOK_SECRET"`}</code></pre><div className="replay-note"><Icon name="shield" size={15}/><span>The supplied replay includes duplicate deliveries, out-of-order events and a forged signature. The configured challenge secret is test-only; rotate it before connecting a real gateway account.</span></div></section></div>
          <section className="surface ledger-surface"><div className="surface-head"><div><span className="surface-kicker">EVENT AUDIT TRAIL</span><h3>Latest signed events</h3><p>Most recent entries persisted in the live webhook ledger.</p></div><button className="subtle-link" onClick={() => loadData()}>Refresh ledger <Icon name="refresh" size={13}/></button></div><EventTable rows={liveLedger?.latest || []}/></section>
        </>}

        <footer className="app-footer"><div><span className="footer-mark">P</span><strong>paytrace</strong><span className="footer-separator">·</span><span>Built for payment operations</span></div><span>{periodLabel} <i/> Next.js · PostgreSQL · Razorpay · Cashfree</span></footer>
      </div>
    </section>
  </main>;
}

function StatCard({ icon, tint, label: title, value, note, action, actionLabel }) {
  return <div className="stat-card"><div className="stat-top"><span className={`stat-icon ${tint}`}><Icon name={icon} size={17}/></span><span className="stat-context">{title}</span></div><strong className="stat-value">{value}</strong><div className="stat-bottom"><span>{note}</span>{action && <button onClick={action}>{actionLabel} <Icon name="arrow" size={12}/></button>}</div></div>;
}
function CashLegend({ color, label: title, value, percent }) {
  return <div className="cash-legend-item"><div><i className={`legend-dot ${color}`}/><span>{title}</span></div><strong>{money(value)}</strong><small>{percent.toFixed(1)}%</small></div>;
}
function Priority({ icon, tone, title, meta, value }) {
  return <div className="priority-item"><span className={`priority-icon ${tone}`}><Icon name={icon} size={16}/></span><div className="priority-copy"><strong>{title}</strong><small>{meta}</small></div><b>{money(value)}</b></div>;
}
function SecurityItem({ title, detail }) {
  return <div className="security-item"><span><Icon name="check" size={14}/></span><div><strong>{title}</strong><small>{detail}</small></div></div>;
}
function ExceptionTable({ rows }) {
  return <div className="table-scroll"><table className="data-table"><thead><tr><th>ISSUE TYPE</th><th>ORDER / REFERENCE</th><th>AMOUNT</th><th>EXPLANATION</th></tr></thead><tbody>{rows.map((row, i) => <tr key={`${row.issue_type}-${row.payment_id}-${i}`}><td><span className="issue-badge">{label(row.issue_type)}</span></td><td><strong className="order-id">{row.order_id || '—'}</strong><small className="payment-ref">{row.payment_id || 'No payment ID'}</small></td><td className="amount-value">{money(row.amount)}</td><td className="explanation-cell">{row.explanation}</td></tr>)}{!rows.length && <tr><td colSpan="4" className="empty-table">No matching exceptions. Try another search or issue type.</td></tr>}</tbody></table></div>;
}
function EventTable({ rows }) {
  return <div className="table-scroll"><table className="data-table"><thead><tr><th>EVENT</th><th>GATEWAY</th><th>PAYMENT REFERENCE</th><th>RECEIVED AT (IST)</th></tr></thead><tbody>{rows.map(row => <tr key={row.event_id}><td><span className="event-type-pill">{label(row.event_type)}</span></td><td><strong>{row.gateway}</strong></td><td><code className="table-mono">{row.payment_id}</code></td><td>{dateTime(row.received_at)}</td></tr>)}{!rows.length && <tr><td colSpan="4" className="empty-table">No signed gateway events have been received yet.</td></tr>}</tbody></table></div>;
}
function LoadingBlock() { return <div className="loading-block"><span/><span/><span/></div>; }

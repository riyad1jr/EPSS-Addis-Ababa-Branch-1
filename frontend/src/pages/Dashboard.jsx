import React, { useEffect, useState } from 'react';
import { api, currentMonth, num } from '../api.js';

function Bars({ rows, labelKey, valueKey }) {
  const max = Math.max(1, ...rows.map((r) => Number(r[valueKey] || 0)));
  if (!rows.length) return <div className="empty">No data for this selection.</div>;
  return rows.map((r, i) => (
    <div className="barrow" key={i}>
      <span className="name" title={r[labelKey] || '(blank)'}>{r[labelKey] || '(blank)'}</span>
      <div className="bar"><i style={{ width: `${(Number(r[valueKey] || 0) / max) * 100}%` }} /></div>
      <b>{num(r[valueKey])}</b>
    </div>
  ));
}

export default function Dashboard({ version }) {
  const [month, setMonth] = useState(currentMonth());
  const [status, setStatus] = useState('');
  const [q, setQ] = useState('');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    let params = new URLSearchParams();
    if (month) params.set('month', month);
    if (status) params.set('status', status);
    if (q.trim()) params.set('q', q.trim());
    api(`/api/refills/dashboard/?${params.toString()}`)
      .then(setData)
      .catch((e) => setError(e.message));
  }, [month, status, q, version]);

  return (
    <>
      <div className="panel">
        <h2>Refill Activity Dashboard</h2>
        <div className="toolbar">
          <div className="field small"><label>Reporting month</label>
            <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
          </div>
          <div className="field small"><label>Approval status</label>
            <select value={status} onChange={(e) => setStatus(e.target.value)}>
              <option value="">All statuses</option>
              <option value="PENDING">Pending</option>
              <option value="ACCEPTED">Accepted</option>
              <option value="REJECTED">Rejected</option>
            </select>
          </div>
          <div className="field grow"><label>Search item or transaction ID</label>
            <input placeholder="Type to filter..." value={q} onChange={(e) => setQ(e.target.value)} />
          </div>
          <button className="secondary" onClick={() => { setMonth(currentMonth()); setStatus(''); setQ(''); }}>Reset filters</button>
        </div>
        {error && <div className="alert error">{error}</div>}
      </div>

      {data && (
        <>
          <div className="cards seven">
            <div className="card"><span className="label">Refill transactions</span><strong>{num(data.total_refill_transactions, 0)}</strong><small>Separate recorded entries</small></div>
            <div className="card"><span className="label">Total quantity refilled</span><strong>{num(data.total_quantity_refilled)}</strong><small>Sum of refill quantities</small></div>
            <div className="card"><span className="label">Distinct items refilled</span><strong>{num(data.distinct_pharmaceutical_items_refilled, 0)}</strong><small>Unique catalogue items</small></div>
            <div className="card"><span className="label">Items with repeated refills</span><strong>{num(data.items_with_repeated_refill_transactions, 0)}</strong><small>Preserved as separate lots</small></div>
            <div className="card"><span className="label">Pending recommendations</span><strong>{num(data.pending_recommendations, 0)}</strong><small>Awaiting manager review</small></div>
            <div className="card"><span className="label">Accepted transactions</span><strong>{num(data.accepted_transactions, 0)}</strong><small>Manager approved</small></div>
            <div className="card"><span className="label">Rejected transactions</span><strong>{num(data.rejected_transactions, 0)}</strong><small>Manager rejected</small></div>
          </div>

          <div className="two">
            <div className="panel">
              <h2>Refill quantity by product type</h2>
              <Bars rows={data.by_product_type || []} labelKey="type_name" valueKey="total_quantity" />
            </div>
            <div className="panel">
              <h2>Approval status</h2>
              <Bars rows={(data.by_status || []).map((s) => ({ name: s.label, count: s.count }))} labelKey="name" valueKey="count" />
            </div>
          </div>

          <div className="panel">
            <h2>Latest refill entries</h2>
            <div className="tablewrap">
              <table>
                <thead><tr>
                  <th>Transaction ID</th><th>Refill date</th><th>Item</th>
                  <th className="num">SOH</th><th className="num">Refill qty</th><th>Expiry date</th>
                  <th>Recommendation</th><th>Status</th>
                </tr></thead>
                <tbody>
                  {(data.recent_transactions || []).map((t) => (
                    <tr key={t.id}>
                      <td>{t.transaction_id}</td><td>{t.refill_date}</td><td>{t.item?.description}</td>
                      <td className="num">{num(t.soh)}</td><td className="num">{num(t.refill_quantity)}</td>
                      <td>{t.expiry_date}</td><td>{t.recommendation_display}</td>
                      <td><span className={`pill ${t.status.toLowerCase()}`}>{t.status_display}</span></td>
                    </tr>
                  ))}
                  {!(data.recent_transactions || []).length && <tr><td colSpan="8" className="empty">No refill records for this selection.</td></tr>}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </>
  );
}

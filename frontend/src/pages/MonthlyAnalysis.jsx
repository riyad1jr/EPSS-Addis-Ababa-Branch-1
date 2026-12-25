import React, { useEffect, useState } from 'react';
import { api, currentMonth, num } from '../api.js';

function BarList({ rows }) {
  const max = Math.max(1, ...rows.map((r) => Number(r.quantity || 0)));
  if (!rows.length) return <div className="empty">No data.</div>;
  return rows.map((r, i) => (
    <div className="barrow" key={i}>
      <span className="name" title={r.label}>{r.label}</span>
      <div className="bar"><i style={{ width: `${(Number(r.quantity || 0) / max) * 100}%` }} /></div>
      <b>{num(r.quantity)}</b>
    </div>
  ));
}

export default function MonthlyAnalysis({ version }) {
  const [month, setMonth] = useState(currentMonth());
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [expanded, setExpanded] = useState({});
  const [section, setSection] = useState('overall');

  useEffect(() => {
    setError('');
    api(`/api/refills/analysis/?month=${encodeURIComponent(month)}`)
      .then(setData)
      .catch((e) => setError(e.message));
  }, [month, version]);

  const o = data?.overall;
  const exp = data?.expiry_date_analysis;

  return (
    <>
      <div className="panel">
        <h2>Monthly Refill Analysis</h2>
        <div className="toolbar" style={{ marginBottom: 0 }}>
          <div className="field small"><label>Reporting month</label>
            <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
          </div>
          <span className="hint" style={{ margin: '0 0 8px 8px' }}>
            Expiry categories are calculated from the actual reporting date: <b>{o?.reporting_date}</b>
          </span>
        </div>
        {error && <div className="alert error" style={{ marginTop: 12 }}>{error}</div>}
      </div>

      {data && (
        <>
          <div className="subtabs">
            {[
              ['overall', 'A. Overall'],
              ['item', 'B. Item-level'],
              ['repeated', 'C. Repeated refills'],
              ['expiry', 'D. Expiry analysis'],
            ].map(([k, label]) => (
              <button key={k} className={section === k ? 'active' : ''} onClick={() => setSection(k)}>{label}</button>
            ))}
          </div>

          {section === 'overall' && (
            <div className="panel">
              <h2>A. Overall Monthly Analysis &mdash; {month}</h2>
              <div className="cards seven">
                <div className="card"><span className="label">Refill transactions</span><strong>{num(o.total_refill_transactions, 0)}</strong></div>
                <div className="card"><span className="label">Total quantity refilled</span><strong>{num(o.total_quantity_refilled)}</strong></div>
                <div className="card"><span className="label">Distinct items</span><strong>{num(o.distinct_pharmaceutical_items, 0)}</strong></div>
                <div className="card"><span className="label">Repeated items</span><strong>{num(o.repeated_pharmaceutical_items, 0)}</strong></div>
                <div className="card"><span className="label">Accepted</span><strong>{num(o.accepted_transactions, 0)}</strong></div>
                <div className="card"><span className="label">Rejected</span><strong>{num(o.rejected_transactions, 0)}</strong></div>
                <div className="card"><span className="label">Pending</span><strong>{num(o.pending_transactions, 0)}</strong></div>
              </div>
              <h3>Approval status summary</h3>
              <BarList rows={data.approval_status_summary.map((s) => ({ label: s.status, quantity: s.transactions }))} />
            </div>
          )}

          {section === 'item' && (
            <div className="panel">
              <h2>B. Item-Level Refill Analysis ({data.item_level_analysis.length} items)</h2>
              <p className="hint" style={{ marginTop: 0 }}>
                Click an item to view its individual transactions, refill dates, expiry dates and quantity by expiry date.
              </p>
              <div className="tablewrap">
                <table>
                  <thead><tr>
                    <th>Item</th><th className="num">Annual</th><th className="num">Quarter</th><th className="num">AMC</th>
                    <th className="num">Txns</th><th className="num">Total refill qty</th><th>Refill dates</th>
                    <th>Qty by expiry date</th><th>Statuses</th>
                  </tr></thead>
                  <tbody>
                    {data.item_level_analysis.map((it, idx) => (
                      <React.Fragment key={it.item_code}>
                        <tr style={{ cursor: 'pointer' }} onClick={() => setExpanded((e) => ({ ...e, [idx]: !e[idx] }))}>
                          <td><b>{expanded[idx] ? '▾' : '▸'}</b> {it.pharmaceutical_description}
                            <div style={{ color: 'var(--muted)', fontSize: 11 }}>{it.item_code} &middot; {it.product_type}</div>
                          </td>
                          <td className="num">{num(it.annual_quantity)}</td>
                          <td className="num">{num(it.quarter_quantity)}</td>
                          <td className="num">{num(it.amc)}</td>
                          <td className="num">{it.total_transactions}</td>
                          <td className="num"><b>{num(it.total_refill_quantity)}</b></td>
                          <td>{it.individual_refill_dates.join(', ')}</td>
                          <td>{it.quantity_by_expiry_date.map((x) => `${x.expiry_date}: ${num(x.quantity)}`).join('; ')}</td>
                          <td>{[...new Set(it.statuses)].map((s) => <span key={s} className={`pill ${s.toLowerCase()}`}>{s}</span>).join(' ')}</td>
                        </tr>
                        {expanded[idx] && (
                          <tr><td colSpan="9" style={{ background: 'var(--soft)' }}>
                            <b>Individual transactions for {it.pharmaceutical_description}</b>
                            <table style={{ minWidth: 700, marginTop: 8 }}>
                              <thead><tr>
                                <th>Transaction ID</th><th>Refill date</th><th className="num">SOH</th>
                                <th className="num">Refill qty</th><th>Expiry date</th>
                                <th>Recommendation</th><th>Status</th><th>Reviewer / remark</th>
                              </tr></thead>
                              <tbody>{it.transactions.map((t) => (
                                <tr key={t.transaction_id}>
                                  <td>{t.transaction_id}</td><td>{t.refill_date}</td><td className="num">{num(t.soh)}</td>
                                  <td className="num">{num(t.refill_quantity)}</td><td>{t.expiry_date}</td>
                                  <td>{t.recommendation_display}</td>
                                  <td><span className={`pill ${t.status.toLowerCase()}`}>{t.status_display}</span></td>
                                  <td>{t.reviewed_by || '-'}{t.decision_remark ? ` — ${t.decision_remark}` : ''}</td>
                                </tr>
                              ))}</tbody>
                            </table>
                          </td></tr>
                        )}
                      </React.Fragment>
                    ))}
                    {!data.item_level_analysis.length && <tr><td colSpan="9" className="empty">No transactions for this month.</td></tr>}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'repeated' && (
            <div className="panel">
              <h2>C. Repeated Refill Analysis</h2>
              <p className="hint" style={{ marginTop: 0 }}>
                Items refilled more than once during {month}. Individual transaction and expiry details are never merged.
              </p>
              <div className="tablewrap">
                <table>
                  <thead><tr>
                    <th>Item</th><th className="num">Number of transactions</th>
                    <th className="num">Total refill quantity</th><th className="num">Number of expiry dates</th>
                    <th>Identical expiry dates</th><th>Different expiry dates</th>
                  </tr></thead>
                  <tbody>
                    {data.repeated_refill_analysis.map((r) => (
                      <tr key={r.item_code}>
                        <td>{r.pharmaceutical_description}<div style={{ color: 'var(--muted)', fontSize: 11 }}>{r.item_code}</div></td>
                        <td className="num"><b>{r.number_of_transactions}</b></td>
                        <td className="num">{num(r.total_refill_quantity)}</td>
                        <td className="num">{r.number_of_expiry_dates}</td>
                        <td>{r.identical_expiry_dates ? 'Yes' : 'No'}</td>
                        <td>{r.different_expiry_dates ? 'Yes' : 'No'}</td>
                      </tr>
                    ))}
                    {!data.repeated_refill_analysis.length && <tr><td colSpan="6" className="empty">No repeated items in this month.</td></tr>}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {section === 'expiry' && (
            <>
              <div className="panel">
                <h2>D. Expiry-Date Analysis</h2>
                <h3>By monitoring category (reporting date: {exp.reference_date})</h3>
                <BarList rows={(exp.by_category || []).map((c) => ({ label: c.category, quantity: c.quantity }))} />
                <div className="tablewrap" style={{ marginTop: 14 }}>
                  <table style={{ minWidth: 650 }}>
                    <thead><tr><th>Category</th><th className="num">Quantity</th><th className="num">Transactions</th><th className="num">Distinct items</th></tr></thead>
                    <tbody>{(exp.by_category || []).map((c) => (
                      <tr key={c.category}><td>{c.category}</td><td className="num">{num(c.quantity)}</td><td className="num">{c.transactions}</td><td className="num">{c.distinct_items}</td></tr>
                    ))}</tbody>
                  </table>
                </div>
                <h3>Total quantity associated with each expiry date</h3>
                <div className="tablewrap">
                  <table style={{ minWidth: 650 }}>
                    <thead><tr><th>Expiry date</th><th>Category</th><th className="num">Total quantity</th><th className="num">Transactions</th><th className="num">Distinct items</th></tr></thead>
                    <tbody>{(exp.by_expiry_date || []).map((e) => (
                      <tr key={e.expiry_date}>
                        <td>{e.expiry_date}</td><td><span className="pill">{e.category}</span></td>
                        <td className="num">{num(e.quantity)}</td><td className="num">{e.transactions}</td><td className="num">{e.distinct_items}</td>
                      </tr>
                    ))}
                    {!(exp.by_expiry_date || []).length && <tr><td colSpan="5" className="empty">No expiry dates recorded.</td></tr>}
                    </tbody>
                  </table>
                </div>
              </div>
              <div className="two">
                <div className="panel">
                  <h3>Items with identical expiry dates across multiple transactions</h3>
                  <div className="tablewrap">
                    <table style={{ minWidth: 400 }}>
                      <thead><tr><th>Item</th><th className="num">Expiry dates</th></tr></thead>
                      <tbody>{(exp.items_with_identical_expiry_across_multiple_transactions || []).map((x) => (
                        <tr key={x.item_code}><td>{x.pharmaceutical_description}</td><td>{x.expiry_dates.join(', ')}</td></tr>
                      ))}
                      {!(exp.items_with_identical_expiry_across_multiple_transactions || []).length && <tr><td colSpan="2" className="empty">None</td></tr>}
                      </tbody>
                    </table>
                  </div>
                </div>
                <div className="panel">
                  <h3>Items with different expiry dates</h3>
                  <div className="tablewrap">
                    <table style={{ minWidth: 400 }}>
                      <thead><tr><th>Item</th><th className="num">Expiry dates</th></tr></thead>
                      <tbody>{(exp.items_with_different_expiry_dates || []).map((x) => (
                        <tr key={x.item_code}><td>{x.pharmaceutical_description}</td><td>{x.expiry_dates.join(', ')}</td></tr>
                      ))}
                      {!(exp.items_with_different_expiry_dates || []).length && <tr><td colSpan="2" className="empty">None</td></tr>}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </>
          )}
        </>
      )}
    </>
  );
}

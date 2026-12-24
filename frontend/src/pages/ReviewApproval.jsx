import React, { useEffect, useState } from 'react';
import { api, num } from '../api.js';

export default function ReviewApproval({ notify, refresh, version }) {
  const [view, setView] = useState('PENDING');
  const [month, setMonth] = useState('');
  const [q, setQ] = useState('');
  const [rows, setRows] = useState([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [active, setActive] = useState(null);
  const [remark, setRemark] = useState('');
  const [decision, setDecision] = useState('ACCEPTED');

  const load = () => {
    const params = new URLSearchParams({ page_size: '200', ordering: 'refill_date' });
    if (view === 'PENDING') params.set('status', 'PENDING');
    if (month) params.set('month', month);
    if (q.trim()) params.set('q', q.trim());
    setError('');
    api(`/api/refills/transactions/?${params.toString()}`)
      .then((d) => setRows(d.results || []))
      .catch((e) => setError(e.message));
  };

  useEffect(load, [view, month, q, version]);

  const openDecision = (row, dec) => {
    setActive(row);
    setDecision(dec);
    setRemark('');
  };

  const submitDecision = async (e) => {
    e.preventDefault();
    if (!remark.trim()) return setError('A decision remark is required.');
    setBusy(true);
    setError('');
    try {
      const res = await api(`/api/refills/transactions/${active.id}/review/`, {
        method: 'POST', body: { decision, remark: remark.trim() }
      });
      notify(`${res.transaction_id} has been ${res.status.toLowerCase()}.`);
      setActive(null);
      refresh();
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel">
      <h2>Review &amp; Approval of Refill Recommendations</h2>
      <p className="hint" style={{ marginTop: 0 }}>
        Each transaction is reviewed independently. A decision remark is required for both acceptance and rejection.
        Original refill quantities and expiry dates cannot be modified during review.
      </p>
      <div className="subtabs">
        <button className={view === 'PENDING' ? 'active' : ''} onClick={() => setView('PENDING')}>Pending review</button>
        <button className={view === 'ALL' ? 'active' : ''} onClick={() => setView('ALL')}>All reviewed / history</button>
      </div>
      <div className="toolbar">
        <div className="field grow"><label>Search item or transaction ID</label>
          <input placeholder="Search..." value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <div className="field small"><label>Month</label>
          <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
        </div>
        <button className="secondary" onClick={load}>Refresh</button>
      </div>
      {error && <div className="alert error">{error}</div>}
      <div className="tablewrap">
        <table>
          <thead><tr>
            <th>Transaction ID</th><th>Refill date</th><th>Item / description</th>
            <th className="num">SOH</th><th className="num">Refill qty</th><th>Expiry date</th>
            <th>Demand Officer recommendation</th><th>Submitted by</th><th>Status</th><th>Decision</th>
          </tr></thead>
          <tbody>
            {rows.map((t) => (
              <tr key={t.id}>
                <td>{t.transaction_id}</td><td>{t.refill_date}</td><td>{t.item_description}</td>
                <td className="num">{num(t.soh)}</td><td className="num"><b>{num(t.refill_quantity)}</b></td>
                <td>{t.expiry_date}</td>
                <td>{t.recommendation_display}{t.recommendation_note && <div style={{ color: 'var(--muted)', fontSize: 11 }}>{t.recommendation_note}</div>}</td>
                <td>{t.submitted_by_username}</td>
                <td><span className={`pill ${t.status.toLowerCase()}`}>{t.status_display}</span>
                  {t.decision_remark && <div style={{ color: 'var(--muted)', fontSize: 11 }}>{t.decision_remark}</div>}
                </td>
                <td>
                  {t.status === 'PENDING' ? (
                    <div className="reviewactions" style={{ display: 'flex', gap: 6 }}>
                      <button className="success" onClick={() => openDecision(t, 'ACCEPTED')}>Accept</button>
                      <button className="danger" onClick={() => openDecision(t, 'REJECTED')}>Reject</button>
                    </div>
                  ) : <span className="muted">{t.reviewed_by_username || '-'}</span>}
                </td>
              </tr>
            ))}
            {!rows.length && <tr><td colSpan="10" className="empty">No transactions in this view.</td></tr>}
          </tbody>
        </table>
      </div>

      {active && (
        <div className="modal-backdrop" onClick={() => setActive(null)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={submitDecision}>
            <h2>{decision === 'ACCEPTED' ? 'Accept' : 'Reject'} recommendation &mdash; {active.transaction_id}</h2>
            <dl className="kv" style={{ marginBottom: 16 }}>
              <dt>Pharmaceutical item</dt><dd>{active.item_description}</dd>
              <dt>Annual / Quarter / AMC</dt><dd>{num(active.annual_quantity)} / {num(active.quarter_quantity)} / {num(active.amc)}</dd>
              <dt>SOH</dt><dd>{num(active.soh)}</dd>
              <dt>Refill quantity / date</dt><dd>{num(active.refill_quantity)} on {active.refill_date}</dd>
              <dt>Expiry date</dt><dd>{active.expiry_date}</dd>
              <dt>Demand Officer recommendation</dt><dd>{active.recommendation_display}</dd>
              <dt>Justification</dt><dd>{active.recommendation_note || '-'}</dd>
            </dl>
            <div className="field"><label>Decision remark *</label>
              <textarea rows="3" required value={remark} onChange={(e) => setRemark(e.target.value)}
                        placeholder="Record the reason for this decision..." />
            </div>
            <div className="form-actions">
              <button className={decision === 'ACCEPTED' ? 'primary' : 'danger'} disabled={busy}>
                {busy ? 'Saving...' : (decision === 'ACCEPTED' ? 'Confirm acceptance' : 'Confirm rejection')}
              </button>
              <button type="button" className="secondary" onClick={() => setActive(null)}>Cancel</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

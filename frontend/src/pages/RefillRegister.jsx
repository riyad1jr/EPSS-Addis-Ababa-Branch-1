import React, { useEffect, useState } from 'react';
import { api, currentMonth, num } from '../api.js';

function csvCell(v) {
  const s = String(v ?? '');
  return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s;
}

export default function RefillRegister({ version }) {
  const [month, setMonth] = useState('');
  const [status, setStatus] = useState('');
  const [q, setQ] = useState('');
  const [ordering, setOrdering] = useState('-refill_date');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ results: [], count: 0, next: null, previous: null });
  const [error, setError] = useState('');
  const [allRows, setAllRows] = useState([]);
  const [detail, setDetail] = useState(null);

  useEffect(() => {
    const params = new URLSearchParams({ page: String(page), page_size: '50', ordering });
    if (month) params.set('month', month);
    if (status) params.set('status', status);
    if (q.trim()) params.set('q', q.trim());
    setError('');
    api(`/api/refills/transactions/?${params.toString()}`).then(setData).catch((e) => setError(e.message));
  }, [month, status, q, ordering, page, version]);

  // Load all matching rows for CSV export (preserving every transaction)
  useEffect(() => {
    const params = new URLSearchParams({ page_size: '200', ordering });
    if (month) params.set('month', month);
    if (status) params.set('status', status);
    if (q.trim()) params.set('q', q.trim());
    api(`/api/refills/transactions/?${params.toString()}`)
      .then((d) => setAllRows(d.results || []))
      .catch(() => {});
  }, [month, status, q, ordering, version]);

  const exportCsv = () => {
    const headers = [
      'Transaction ID', 'Item code', 'Pharmaceutical description', 'Product type', 'Unit',
      'Annual qty', 'Quarter qty', 'AMC', 'SOH', 'Refill date', 'Refill qty', 'Expiry date',
      'Recommendation', 'Recommendation note', 'Approval status', 'Submitted by', 'Submitted at',
      'Reviewed by', 'Reviewed at', 'Decision remark'
    ];
    const lines = [headers.map(csvCell).join(',')];
    allRows.forEach((t) => lines.push([
      t.transaction_id, t.item_code, t.item_description, t.product_type, t.unit,
      t.annual_quantity, t.quarter_quantity, t.amc, t.soh, t.refill_date,
      t.refill_quantity, t.expiry_date, t.recommendation_display, t.recommendation_note,
      t.status_display, t.submitted_by_username, t.submitted_at,
      t.reviewed_by_username, t.reviewed_at, t.decision_remark
    ].map(csvCell).join(',')));
    const blob = new Blob(['\uFEFF' + lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `EPSS_AA01_Refill_Register_${month || 'all'}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  };

  const openDetail = async (row) => {
    try {
      setDetail(await api(`/api/refills/transactions/${row.id}/`));
    } catch (e) {
      setError(e.message);
    }
  };

  return (
    <>
      <div className="panel">
        <h2>Refill Register &amp; Historical Records</h2>
        <div className="toolbar">
          <div className="field grow"><label>Search item, description, type or transaction ID</label>
            <input placeholder="Search..." value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
          </div>
          <div className="field small"><label>Reporting month</label>
            <input type="month" value={month} onChange={(e) => { setMonth(e.target.value); setPage(1); }} />
          </div>
          <div className="field small"><label>Approval status</label>
            <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
              <option value="">All statuses</option>
              <option value="PENDING">Pending</option>
              <option value="ACCEPTED">Accepted</option>
              <option value="REJECTED">Rejected</option>
            </select>
          </div>
          <div className="field small"><label>Sort by</label>
            <select value={ordering} onChange={(e) => { setOrdering(e.target.value); setPage(1); }}>
              <option value="-refill_date">Refill date (newest)</option>
              <option value="refill_date">Refill date (oldest)</option>
              <option value="-expiry_date">Expiry date (latest)</option>
              <option value="expiry_date">Expiry date (earliest)</option>
              <option value="-refill_quantity">Refill qty (highest)</option>
            </select>
          </div>
          <button className="secondary" onClick={exportCsv}>Export CSV</button>
          <button className="secondary" onClick={() => { setMonth(''); setStatus(''); setQ(''); setPage(1); setOrdering('-refill_date'); }}>Reset</button>
        </div>
        {error && <div className="alert error">{error}</div>}
        <p className="hint" style={{ marginTop: 0 }}>
          <b>{num(data.count, 0)}</b> individual transactions &middot; historical records are never automatically deleted.
        </p>
        <div className="tablewrap">
          <table>
            <thead><tr>
              <th>Transaction ID</th><th>Refill date</th><th>Item / description</th>
              <th className="num">Annual</th><th className="num">Quarter</th><th className="num">AMC</th>
              <th className="num">SOH</th><th className="num">Refill qty</th><th>Expiry date</th>
              <th>Recommendation</th><th>Status</th><th>Action</th>
            </tr></thead>
            <tbody>
              {(data.results || []).map((t) => (
                <tr key={t.id}>
                  <td>{t.transaction_id}</td>
                  <td>{t.refill_date}</td>
                  <td>{t.item_description}<div style={{ color: 'var(--muted)', fontSize: 11 }}>{t.item_code} &middot; {t.product_type}</div></td>
                  <td className="num">{num(t.annual_quantity)}</td>
                  <td className="num">{num(t.quarter_quantity)}</td>
                  <td className="num">{num(t.amc)}</td>
                  <td className="num">{num(t.soh)}</td>
                  <td className="num"><b>{num(t.refill_quantity)}</b></td>
                  <td>{t.expiry_date}</td>
                  <td>{t.recommendation_display}</td>
                  <td><span className={`pill ${t.status.toLowerCase()}`}>{t.status_display}</span></td>
                  <td><button className="secondary" onClick={() => openDetail(t)}>Details</button></td>
                </tr>
              ))}
              {!(data.results || []).length && <tr><td colSpan="12" className="empty">No refill transactions found.</td></tr>}
            </tbody>
          </table>
        </div>
        <div className="toolbar" style={{ marginTop: 14, marginBottom: 0 }}>
          <button className="secondary" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</button>
          <span style={{ fontSize: 12, color: 'var(--muted)' }}>Page {page} of {Math.max(1, Math.ceil(data.count / 50))}</span>
          <button className="secondary" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</button>
        </div>
      </div>

      {detail && (
        <div className="modal-backdrop" onClick={() => setDetail(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h2>Transaction Details &mdash; {detail.transaction_id}</h2>
            <dl className="kv">
              <dt>Pharmaceutical item</dt><dd>{detail.item?.description}</dd>
              <dt>Item code / type</dt><dd>{detail.item?.item_code} &middot; {detail.item?.product_type}</dd>
              <dt>Annual / Quarter / AMC</dt><dd>{num(detail.item?.annual_quantity)} / {num(detail.item?.quarter_quantity)} / {num(detail.item?.amc)}</dd>
              <dt>SOH</dt><dd>{num(detail.soh)}</dd>
              <dt>Refill quantity</dt><dd>{num(detail.refill_quantity)}</dd>
              <dt>Refill date</dt><dd>{detail.refill_date}</dd>
              <dt>Expiry date</dt><dd>{detail.expiry_date}</dd>
              <dt>Recommendation</dt><dd>{detail.recommendation_display}</dd>
              <dt>Justification</dt><dd>{detail.recommendation_note || '-'}</dd>
              <dt>Approval status</dt><dd><span className={`pill ${detail.status.toLowerCase()}`}>{detail.status_display}</span></dd>
              <dt>Submitted by</dt><dd>{detail.submitted_by_username} at {detail.submitted_at}</dd>
              <dt>Reviewed by</dt><dd>{detail.reviewed_by_username || '-'} {detail.reviewed_at ? `at ${detail.reviewed_at}` : ''}</dd>
              <dt>Decision remark</dt><dd>{detail.decision_remark || '-'}</dd>
            </dl>
            {!!detail.review_records?.length && (
              <>
                <h3>Review history</h3>
                <div className="tablewrap" style={{ maxHeight: 180 }}>
                  <table style={{ minWidth: 400 }}>
                    <thead><tr><th>Decision</th><th>Remark</th><th>Reviewed by</th><th>Date</th></tr></thead>
                    <tbody>{detail.review_records.map((r) => (
                      <tr key={r.id}><td>{r.decision}</td><td>{r.remark}</td><td>{r.reviewed_by_username}</td><td>{r.reviewed_at}</td></tr>
                    ))}</tbody>
                  </table>
                </div>
              </>
            )}
            <div className="form-actions">
              <button className="secondary" onClick={() => setDetail(null)}>Close</button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

import React, { useEffect, useState } from 'react';
import { api, currentMonth, downloadReport, num } from '../api.js';

export default function Reports({ notify }) {
  const [month, setMonth] = useState(currentMonth());
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState('');

  useEffect(() => {
    api(`/api/refills/analysis/?month=${encodeURIComponent(month)}`)
      .then(setData)
      .catch(() => setData(null));
  }, [month]);

  const download = async (fmt) => {
    setBusy(fmt);
    try {
      await downloadReport(fmt, month);
      notify(`${fmt.toUpperCase()} monthly report downloaded for ${month}.`);
    } catch (e) {
      notify(e.message, 'error');
    } finally {
      setBusy('');
    }
  };

  const o = data?.overall;

  return (
    <div className="panel">
      <h2>Monthly Reports &amp; Downloads</h2>
      <p className="hint" style={{ marginTop: 0 }}>
        Reports contain the overall refill summary, item-level analysis, repeated refill analysis,
        expiry-date analysis, approval status summary, and every individual refill transaction
        (never merged simply because descriptions match).
      </p>
      <div className="toolbar">
        <div className="field small"><label>Reporting month</label>
          <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} />
        </div>
        <button className="primary" disabled={!!busy} onClick={() => download('xlsx')}>
          {busy === 'xlsx' ? 'Generating...' : 'Download Excel (.xlsx)'}
        </button>
        <button className="secondary" disabled={!!busy} onClick={() => download('pdf')}>
          {busy === 'pdf' ? 'Generating...' : 'Download PDF'}
        </button>
      </div>

      {o && (
        <>
          <h3>Preview &mdash; {month}</h3>
          <div className="cards seven">
            <div className="card"><span className="label">Transactions</span><strong>{num(o.total_refill_transactions, 0)}</strong></div>
            <div className="card"><span className="label">Total quantity</span><strong>{num(o.total_quantity_refilled)}</strong></div>
            <div className="card"><span className="label">Distinct items</span><strong>{num(o.distinct_pharmaceutical_items, 0)}</strong></div>
            <div className="card"><span className="label">Repeated items</span><strong>{num(o.repeated_pharmaceutical_items, 0)}</strong></div>
            <div className="card"><span className="label">Accepted</span><strong>{num(o.accepted_transactions, 0)}</strong></div>
            <div className="card"><span className="label">Rejected</span><strong>{num(o.rejected_transactions, 0)}</strong></div>
            <div className="card"><span className="label">Pending</span><strong>{num(o.pending_transactions, 0)}</strong></div>
          </div>
          <h3>Report sheets / sections</h3>
          <ol>
            <li>Overall refill summary &amp; approval status</li>
            <li>Item-level refill analysis ({data.item_level_analysis.length} items)</li>
            <li>Repeated refill transaction analysis ({data.repeated_refill_analysis.length} items)</li>
            <li>Expiry-date analysis by category and date (reporting date: {o.reporting_date})</li>
            <li>Individual transactions ({data.individual_transactions.length} records, preserved separately)</li>
          </ol>
        </>
      )}
    </div>
  );
}

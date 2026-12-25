import React, { useEffect, useRef, useState } from 'react';
import { api, num } from '../api.js';

const RECOMMENDATIONS = [
  ['ACCEPT', 'Accept'],
  ['ACCEPT_PARTIALLY', 'Accept partially'],
  ['DO_NOT_ACCEPT', 'Do not accept'],
  ['REDISTRIBUTE_REVIEW_EXPIRY', 'Redistribute / review expiry'],
];

const INITIAL = {
  soh: '', expiry_date: '', refill_quantity: '', refill_date: '',
  recommendation: 'ACCEPT', recommendation_note: '',
};

export default function AddRefill({ notify, onSaved }) {
  const [query, setQuery] = useState('');
  const [options, setOptions] = useState([]);
  const [selected, setSelected] = useState(null);
  const [showList, setShowList] = useState(false);
  const [form, setForm] = useState(INITIAL);
  const [confirmDuplicate, setConfirmDuplicate] = useState(false);
  const [warning, setWarning] = useState(null);
  const [repeatInfo, setRepeatInfo] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const boxRef = useRef(null);

  useEffect(() => {
    const fn = (e) => { if (boxRef.current && !boxRef.current.contains(e.target)) setShowList(false); };
    document.addEventListener('mousedown', fn);
    return () => document.removeEventListener('mousedown', fn);
  }, []);

  useEffect(() => {
    let alive = true;
    const t = setTimeout(() => {
      api(`/api/master-data/items/?q=${encodeURIComponent(query.trim())}&page_size=25`)
        .then((d) => alive && setOptions(d.results || []))
        .catch(() => alive && setOptions([]));
    }, 200);
    return () => { alive = false; clearTimeout(t); };
  }, [query]);

  const choose = (item) => {
    setSelected(item);
    setQuery(item.description);
    setShowList(false);
    setWarning(null);
    setRepeatInfo(null);
  };

  const submit = async (e, forceConfirm = false) => {
    e.preventDefault();
    setError('');
    if (!selected) return setError('Select a pharmaceutical item from the master catalogue.');
    setBusy(true);
    try {
      const body = {
        pharmaceutical_item_id: selected.id,
        soh: form.soh,
        expiry_date: form.expiry_date,
        refill_quantity: form.refill_quantity,
        refill_date: form.refill_date,
        recommendation: form.recommendation,
        recommendation_note: form.recommendation_note,
        confirm_duplicate: forceConfirm || confirmDuplicate,
      };
      const res = await api('/api/refills/transactions/', { method: 'POST', body });
      notify(`Refill ${res.transaction_id} submitted as PENDING REVIEW. ${res.repeat_info?.message || ''}`);
      onSaved();
    } catch (err) {
      if (err.status === 409 && err.data?.duplicate_warning) {
        setWarning(err.data);
      } else {
        setError(err.message);
      }
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="panel">
      <h2>Record a Refill from EPSS Head Office</h2>
      <p className="hint" style={{ marginTop: 0 }}>
        Master data (annual quantity, quarter quantity, AMC) is retrieved automatically and is read-only.
        Enter only the five required transaction variables. Each delivery/lot is recorded as a separate entry;
        repeated items and identical or different expiry dates are always preserved.
      </p>

      <form onSubmit={submit}>
        <div className="formgrid">
          <div className="field full" ref={boxRef} style={{ position: 'relative' }}>
            <label>Pharmaceutical description (master data) *</label>
            <input
              value={query}
              placeholder="Search and select one of the 1,014 catalogue items..."
              onChange={(e) => {
                setQuery(e.target.value);
                setSelected(null);
                setShowList(true);
                setWarning(null);
                setRepeatInfo(null);
              }}
              onFocus={() => setShowList(true)}
              autoComplete="off"
              required
            />
            {showList && (
              <div style={{
                position: 'absolute', zIndex: 20, background: 'var(--surface)', border: '1px solid var(--input-line)',
                borderRadius: 8, maxHeight: 260, overflow: 'auto', width: 'min(760px, 100%)',
                boxShadow: '0 8px 24px #17324a22'
              }}>
                {(options || []).length ? options.map((x) => (
                  <div key={x.id} onMouseDown={() => choose(x)}
                       style={{ padding: '8px 10px', cursor: 'pointer', borderBottom: '1px solid var(--row-line)', fontSize: 12 }}>
                    <b>{x.item_code}</b> &nbsp; {x.description}
                    <span style={{ color: 'var(--muted)', marginLeft: 8 }}>[{x.product_type}]</span>
                  </div>
                )) : <div className="empty" style={{ padding: 14 }}>No matching items</div>}
              </div>
            )}
          </div>

          <div className="field"><label>Annual quantity (master data)</label>
            <input readOnly value={selected ? num(selected.annual_qty) : ''} placeholder="Auto-filled" />
          </div>
          <div className="field"><label>Quarter quantity (master data)</label>
            <input readOnly value={selected ? num(selected.quarter_qty) : ''} placeholder="Auto-filled" />
          </div>
          <div className="field"><label>Average Monthly Consumption / AMC</label>
            <input readOnly value={selected ? num(selected.amc) : ''} placeholder="Auto-filled" />
          </div>
          <div className="field"><label>Unit (master data)</label>
            <input readOnly value={selected ? selected.unit || '' : ''} placeholder="Auto-filled" />
          </div>

          <div className="field"><label>1. SOH (Stock on hand) *</label>
            <input type="number" step="any" min="0" required value={form.soh}
                   onChange={(e) => setForm({ ...form, soh: e.target.value })} />
          </div>
          <div className="field"><label>2. Expiry date (of this lot) *</label>
            <input type="date" required value={form.expiry_date}
                   onChange={(e) => setForm({ ...form, expiry_date: e.target.value })} />
          </div>
          <div className="field"><label>3. Refill quantity *</label>
            <input type="number" step="any" min="0.0001" required value={form.refill_quantity}
                   onChange={(e) => setForm({ ...form, refill_quantity: e.target.value })} />
          </div>
          <div className="field"><label>4. Refill date *</label>
            <input type="date" required value={form.refill_date}
                   onChange={(e) => setForm({ ...form, refill_date: e.target.value })} />
          </div>

          <div className="field wide"><label>5. Recommendation *</label>
            <select required value={form.recommendation}
                    onChange={(e) => setForm({ ...form, recommendation: e.target.value })}>
              {RECOMMENDATIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </div>
          <div className="field wide"><label>Justification / explanation (optional)</label>
            <textarea rows="2" value={form.recommendation_note}
                      onChange={(e) => setForm({ ...form, recommendation_note: e.target.value })}
                      placeholder="Reason for recommendation, expiry concerns, etc." />
          </div>
        </div>

        {error && <div className="alert error" style={{ marginTop: 14 }}>{error}</div>}

        {warning && (
          <div className="alert warn" style={{ marginTop: 14 }}>
            <b>Possible accidental duplicate:</b> {warning.detail}
            <div style={{ marginTop: 10 }}>
              <button type="button" className="primary" disabled={busy}
                      onClick={(e) => submit(e, true)}>Confirm and record as separate refill</button>{' '}
              <button type="button" className="secondary" onClick={() => setWarning(null)}>Review entry instead</button>
            </div>
          </div>
        )}

        {repeatInfo && <div className="alert info" style={{ marginTop: 14 }}>{repeatInfo.message}</div>}

        <div className="form-actions">
          <button className="primary" disabled={busy || !!warning}>{busy ? 'Submitting...' : 'Submit for review'}</button>
          <button type="button" className="secondary"
                  onClick={() => { setForm(INITIAL); setSelected(null); setQuery(''); setWarning(null); setError(''); setRepeatInfo(null); }}>
            Clear form
          </button>
          <span className="hint" style={{ margin: 0 }}>Status on submission: <span className="pill pending">PENDING REVIEW</span></span>
        </div>
      </form>
    </div>
  );
}

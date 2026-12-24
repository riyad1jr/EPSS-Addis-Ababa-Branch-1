import React, { useEffect, useState } from 'react';
import { api, num } from '../api.js';

export default function MasterData({ me, notify, version }) {
  const [q, setQ] = useState('');
  const [type, setType] = useState('');
  const [page, setPage] = useState(1);
  const [meta, setMeta] = useState({ product_types: [], total: 0, active: 0 });
  const [data, setData] = useState({ results: [], count: 0, next: null, previous: null });
  const [error, setError] = useState('');
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState({});
  const [file, setFile] = useState(null);
  const [importing, setImporting] = useState(false);
  const isAdmin = me.role === 'ADMIN' || me.is_superuser;

  useEffect(() => {
    api('/api/master-data/items/meta/').then(setMeta).catch(() => {});
  }, [version]);

  useEffect(() => {
    const params = new URLSearchParams({ page: String(page), page_size: '50' });
    if (q.trim()) params.set('q', q.trim());
    if (type) params.set('product_type', type);
    setError('');
    api(`/api/master-data/items/?${params.toString()}`).then(setData).catch((e) => setError(e.message));
  }, [q, type, page, version]);

  const openEdit = (item) => {
    setEditing(item);
    setForm({
      annual_quantity: item.annual_quantity ?? '',
      quarter_quantity: item.quarter_quantity ?? '',
      amc: item.amc ?? '',
    });
  };

  const saveEdit = async (e) => {
    e.preventDefault();
    try {
      await api(`/api/master-data/items/${editing.id}/`, { method: 'PATCH', body: form });
      notify('Master data updated. Historical refill records are unchanged.');
      setEditing(null);
      setPage(1);
    } catch (err) {
      notify(err.message, 'error');
    }
  };

  const doImport = async () => {
    if (!file) return notify('Choose an Excel (.xlsx) file first.', 'error');
    setImporting(true);
    try {
      const fd = new FormData();
      fd.append('file', file);
      const res = await api('/api/master-data/import/', { method: 'POST', body: fd, isForm: true });
      notify(`Master data imported from ${res.sheet}: ${res.created} created, ${res.updated} updated. Total active: ${res.total_active}.` +
        (res.invalid_values ? ` ${res.invalid_values} invalid value(s) ignored: ${res.invalid_examples.join(', ')}.` : ''));
      setFile(null);
      setPage(1);
    } catch (err) {
      notify(err.message, 'error');
    } finally {
      setImporting(false);
    }
  };

  return (
    <>
      <div className="panel">
        <h2>Pharmaceutical Master Catalogue</h2>
        <div className="toolbar">
          <div className="field grow"><label>Search description or item code</label>
            <input placeholder="Search the catalogue..." value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
          </div>
          <div className="field small"><label>Product type</label>
            <select value={type} onChange={(e) => { setType(e.target.value); setPage(1); }}>
              <option value="">All types</option>
              {(meta.product_types || []).map((t) => <option key={t} value={t}>{t}</option>)}
            </select>
          </div>
          <span style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--muted)' }}>
            {num(meta.active, 0)} of {num(meta.total, 0)} active items &middot; {num(data.count, 0)} matching
          </span>
        </div>
        {error && <div className="alert error">{error}</div>}
        <div className="tablewrap">
          <table>
            <thead><tr>
              <th>Item code</th><th>Pharmaceutical description</th><th>Unit</th><th>Product type</th>
              <th className="num">Annual qty</th><th className="num">Quarter qty</th><th className="num">AMC</th>
              {isAdmin && <th>Action</th>}
            </tr></thead>
            <tbody>
              {(data.results || []).map((x) => (
                <tr key={x.id}>
                  <td>{x.item_code}</td><td>{x.description}</td><td>{x.unit}</td><td>{x.product_type}</td>
                  <td className="num">{num(x.annual_quantity)}</td>
                  <td className="num">{num(x.quarter_quantity)}</td>
                  <td className="num">{num(x.amc)}</td>
                  {isAdmin && <td><button className="secondary" onClick={() => openEdit(x)}>Edit</button></td>}
                </tr>
              ))}
              {!(data.results || []).length && <tr><td colSpan={isAdmin ? 8 : 7} className="empty">No items found.</td></tr>}
            </tbody>
          </table>
        </div>
        <div className="toolbar" style={{ marginTop: 14, marginBottom: 0 }}>
          <button className="secondary" disabled={!data.previous} onClick={() => setPage((p) => p - 1)}>Previous</button>
          <span style={{ fontSize: 12, color: 'var(--muted)' }}>Page {page} of {Math.max(1, Math.ceil(data.count / 50))}</span>
          <button className="secondary" disabled={!data.next} onClick={() => setPage((p) => p + 1)}>Next</button>
        </div>
      </div>

      {isAdmin && (
        <div className="panel">
          <h2>Authorized Master Data Management</h2>
          <p className="hint" style={{ marginTop: 0 }}>
            Upload an official updated Excel workbook to add/update the catalogue. Existing items are matched by
            description so their item codes and all historical refill transactions are preserved.
          </p>
          <div className="toolbar" style={{ marginBottom: 0 }}>
            <div className="field grow"><label>Official Excel workbook (.xlsx)</label>
              <input type="file" accept=".xlsx" onChange={(e) => setFile(e.target.files?.[0] || null)} />
            </div>
            <button className="primary" disabled={importing} onClick={doImport}>{importing ? 'Importing...' : 'Import master data'}</button>
          </div>
        </div>
      )}

      {editing && (
        <div className="modal-backdrop" onClick={() => setEditing(null)}>
          <form className="modal" onClick={(e) => e.stopPropagation()} onSubmit={saveEdit}>
            <h2>Edit Master Data &mdash; {editing.item_code}</h2>
            <p className="hint">{editing.description}</p>
            <div className="kv" style={{ marginBottom: 16 }}>
              <dt>Unit</dt><dd>{editing.unit || '-'}</dd>
              <dt>Product type</dt><dd>{editing.product_type || '-'}</dd>
            </div>
            <div className="formgrid" style={{ gridTemplateColumns: 'repeat(3, 1fr)' }}>
              <div className="field"><label>Annual quantity</label>
                <input type="number" step="any" value={form.annual_quantity} onChange={(e) => setForm({ ...form, annual_quantity: e.target.value })} />
              </div>
              <div className="field"><label>Quarter quantity</label>
                <input type="number" step="any" value={form.quarter_quantity} onChange={(e) => setForm({ ...form, quarter_quantity: e.target.value })} />
              </div>
              <div className="field"><label>AMC</label>
                <input type="number" step="any" value={form.amc} onChange={(e) => setForm({ ...form, amc: e.target.value })} />
              </div>
            </div>
            <div className="form-actions">
              <button className="primary" type="submit">Save changes</button>
              <button type="button" className="secondary" onClick={() => setEditing(null)}>Cancel</button>
            </div>
          </form>
        </div>
      )}
    </>
  );
}

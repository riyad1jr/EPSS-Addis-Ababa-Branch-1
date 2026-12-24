import React, { useEffect, useState } from 'react';
import { api } from '../api.js';

const ROLES = [
  ['DEMAND_OFFICER', 'Demand Officer'],
  ['STORE_MANAGER_LEADER', 'Store Manager Leader'],
  ['ADMIN', 'Administrator'],
];

const EMPTY = { username: '', full_name: '', email: '', role: 'DEMAND_OFFICER', password: '', is_active: true };

export default function UserManagement({ notify, version }) {
  const [users, setUsers] = useState([]);
  const [logs, setLogs] = useState([]);
  const [tab, setTab] = useState('users');
  const [form, setForm] = useState(EMPTY);
  const [editingId, setEditingId] = useState(null);
  const [error, setError] = useState('');

  const load = () => {
    api('/api/auth/users/?page_size=200').then((d) => setUsers(d.results || [])).catch((e) => setError(e.message));
    api('/api/audit/logs/?page_size=50').then((d) => setLogs(d.results || [])).catch(() => {});
  };
  useEffect(load, [version]);

  const save = async (e) => {
    e.preventDefault();
    setError('');
    try {
      if (editingId) {
        const body = { ...form };
        if (!body.password) delete body.password;
        await api(`/api/auth/users/${editingId}/`, { method: 'PATCH', body });
      } else {
        await api('/api/auth/users/', { method: 'POST', body: form });
      }
      notify(editingId ? 'User updated.' : 'User created.');
      setForm(EMPTY);
      setEditingId(null);
      load();
    } catch (err) {
      setError(err.message);
    }
  };

  const edit = (u) => {
    setEditingId(u.id);
    setForm({ username: u.username, full_name: u.full_name || '', email: u.email || '', role: u.role, password: '', is_active: u.is_active });
  };

  return (
    <>
      <div className="panel">
        <h2>User Management &amp; Audit Trail</h2>
        <div className="subtabs">
          <button className={tab === 'users' ? 'active' : ''} onClick={() => setTab('users')}>User accounts</button>
          <button className={tab === 'audit' ? 'active' : ''} onClick={() => setTab('audit')}>Audit log</button>
        </div>
        {error && <div className="alert error">{error}</div>}

        {tab === 'users' && (
          <>
            <form onSubmit={save}>
              <h3>{editingId ? `Edit user: ${form.username}` : 'Create user account'}</h3>
              <div className="formgrid">
                <div className="field"><label>Username *</label>
                  <input required value={form.username} disabled={!!editingId} onChange={(e) => setForm({ ...form, username: e.target.value })} />
                </div>
                <div className="field"><label>Full name</label>
                  <input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
                </div>
                <div className="field"><label>Email</label>
                  <input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
                </div>
                <div className="field"><label>Role *</label>
                  <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                    {ROLES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                </div>
                <div className="field"><label>{editingId ? 'New password (leave blank to keep)' : 'Password *'}</label>
                  <input type="password" minLength="8" required={!editingId} value={form.password}
                         onChange={(e) => setForm({ ...form, password: e.target.value })} />
                </div>
                <div className="field"><label>Active</label>
                  <select value={String(form.is_active)} onChange={(e) => setForm({ ...form, is_active: e.target.value === 'true' })}>
                    <option value="true">Active</option>
                    <option value="false">Inactive</option>
                  </select>
                </div>
              </div>
              <div className="form-actions">
                <button className="primary" type="submit">{editingId ? 'Save user' : 'Create user'}</button>
                {editingId && <button type="button" className="secondary" onClick={() => { setEditingId(null); setForm(EMPTY); }}>Cancel</button>}
              </div>
            </form>

            <h3>Accounts</h3>
            <div className="tablewrap">
              <table style={{ minWidth: 700 }}>
                <thead><tr><th>Username</th><th>Full name</th><th>Role</th><th>Active</th><th>Action</th></tr></thead>
                <tbody>{users.map((u) => (
                  <tr key={u.id}>
                    <td>{u.username}</td><td>{u.full_name || '-'}</td><td>{u.role_display}</td>
                    <td>{u.is_active ? 'Yes' : 'No'}</td>
                    <td><button className="secondary" onClick={() => edit(u)}>Edit</button></td>
                  </tr>
                ))}</tbody>
              </table>
            </div>
          </>
        )}

        {tab === 'audit' && (
          <div className="tablewrap">
            <table style={{ minWidth: 800 }}>
              <thead><tr><th>Date / time</th><th>User</th><th>Action</th><th>Entity</th><th>Details</th><th>IP</th></tr></thead>
              <tbody>{logs.map((l) => (
                <tr key={l.id}>
                  <td>{l.created_at}</td>
                  <td>{l.username || '-'}</td>
                  <td>{l.action}</td>
                  <td>{l.entity_type} {l.entity_id ? `#${l.entity_id}` : ''}</td>
                  <td style={{ maxWidth: 380, wordBreak: 'break-word' }}>{JSON.stringify(l.details || {})}</td>
                  <td>{l.ip_address || '-'}</td>
                </tr>
              ))}
              {!logs.length && <tr><td colSpan="6" className="empty">No audit entries yet.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </>
  );
}

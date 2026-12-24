import React, { useEffect, useState } from 'react';
import { api, login, clearTokens, getToken } from './api.js';
import Dashboard from './pages/Dashboard.jsx';
import MasterData from './pages/MasterData.jsx';
import AddRefill from './pages/AddRefill.jsx';
import RefillRegister from './pages/RefillRegister.jsx';
import ReviewApproval from './pages/ReviewApproval.jsx';
import MonthlyAnalysis from './pages/MonthlyAnalysis.jsx';
import Reports from './pages/Reports.jsx';
import UserManagement from './pages/UserManagement.jsx';

const NAV = [
  { key: 'dashboard', label: 'Dashboard', roles: ['*'] },
  { key: 'master', label: 'Master Data', roles: ['*'] },
  { key: 'add', label: 'Add Refill Entry', roles: ['DEMAND_OFFICER', 'ADMIN'] },
  { key: 'register', label: 'Refill Register', roles: ['*'] },
  { key: 'review', label: 'Review & Approval', roles: ['STORE_MANAGER_LEADER', 'ADMIN'] },
  { key: 'analysis', label: 'Monthly Analysis', roles: ['*'] },
  { key: 'reports', label: 'Reports', roles: ['*'] },
  { key: 'users', label: 'User Management', roles: ['ADMIN'] },
];

function Login({ onLogin }) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setError('');
    setBusy(true);
    try {
      await login(username.trim(), password);
      await onLogin();
    } catch (err) {
      setError(err.message || 'Invalid username or password.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login-wrap">
      <form className="login-card" onSubmit={submit}>
        <div className="login-head">
          <div className="login-logo">AA01</div>
          <div>
            <h1>EPSS Addis Ababa Branch 1</h1>
            <p>Refill Monitoring, Management &amp; Analysis System</p>
          </div>
        </div>
        <div className="field">
          <label>Username</label>
          <input value={username} onChange={(e) => setUsername(e.target.value)} required autoFocus autoComplete="username" />
        </div>
        <div className="field">
          <label>Password</label>
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" />
        </div>
        {error && <div className="alert error">{error}</div>}
        <button className="primary" disabled={busy}>{busy ? 'Signing in...' : 'Sign in'}</button>
        <div className="login-hint">
          Initial accounts (change before deployment): <b>demand_officer</b>, <b>store_manager</b>, <b>admin</b>.
          Passwords are listed in README.md.
        </div>
      </form>
    </div>
  );
}

export default function App() {
  const [me, setMe] = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab, setTab] = useState('dashboard');
  const [message, setMessage] = useState(null);
  const [version, setVersion] = useState(0);

  const notify = (text, kind = 'success') => {
    setMessage({ text, kind });
    setTimeout(() => setMessage(null), 6000);
  };
  const refresh = () => setVersion((v) => v + 1);

  const loadMe = async () => {
    if (!getToken()) {
      setMe(null);
      setLoading(false);
      return;
    }
    try {
      setMe(await api('/api/auth/me/'));
    } catch {
      clearTokens();
      setMe(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadMe(); }, []);

  if (loading) return <div className="loading">Loading EPSS AA01 system...</div>;
  if (!me) return <Login onLogin={loadMe} />;

  const role = me.role;
  const allowed = NAV.filter((n) => n.roles.includes('*') || n.roles.includes(role));
  const activeTab = allowed.some((n) => n.key === tab) ? tab : allowed[0].key;
  const common = { me, notify, refresh, version };

  const page = {
    dashboard: <Dashboard {...common} />,
    master: <MasterData {...common} />,
    add: <AddRefill {...common} onSaved={() => { refresh(); setTab('register'); }} />,
    register: <RefillRegister {...common} />,
    review: <ReviewApproval {...common} />,
    analysis: <MonthlyAnalysis {...common} />,
    reports: <Reports {...common} />,
    users: <UserManagement {...common} />,
  }[activeTab];

  return (
    <>
      <header>
        <div className="brand">
          <div className="logo">AA01</div>
          <div>
            <h1>EPSS Addis Ababa Branch 1</h1>
            <p>Head Office Refill Monitoring, Management &amp; Analysis System</p>
          </div>
        </div>
        <div className="top-right">
          <span className="role-badge">{me.full_name || me.username} &nbsp;|&nbsp; <b>{me.role_display}</b></span>
          <button onClick={() => { clearTokens(); setMe(null); }}>Sign out</button>
        </div>
      </header>
      <nav className="tabs">
        {allowed.map((n) => (
          <button key={n.key} className={activeTab === n.key ? 'active' : ''} onClick={() => setTab(n.key)}>
            {n.label}
          </button>
        ))}
      </nav>
      <main>
        {message && <div className={`alert ${message.kind}`}>{message.text}</div>}
        {page}
        <div style={{ textAlign: 'center', color: 'var(--muted)', fontSize: 11, padding: '10px 0' }}>
          EPSS AA01 Refill Monitoring System &middot; All refill transactions are stored independently with individual expiry dates
        </div>
      </main>
    </>
  );
}

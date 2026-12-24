const API_BASE = import.meta.env.VITE_API_BASE || '';
const TOKEN_KEY = 'epss_aa01_access';
const REFRESH_KEY = 'epss_aa01_refresh';

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setTokens(access, refresh) {
  localStorage.setItem(TOKEN_KEY, access);
  if (refresh) localStorage.setItem(REFRESH_KEY, refresh);
}

export function clearTokens() {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

async function refreshAccessToken() {
  const refresh = localStorage.getItem(REFRESH_KEY);
  if (!refresh) return null;
  const res = await fetch(`${API_BASE}/api/auth/token/refresh/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh }),
  });
  if (!res.ok) return null;
  const data = await res.json();
  setTokens(data.access);
  return data.access;
}

export async function api(path, { method = 'GET', body, isForm = false, raw = false } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body && !isForm) headers['Content-Type'] = 'application/json';

  let res = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
  });

  if (res.status === 401 && localStorage.getItem(REFRESH_KEY)) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      headers.Authorization = `Bearer ${newToken}`;
      res = await fetch(`${API_BASE}${path}`, {
        method,
        headers,
        body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
      });
    }
  }

  if (raw) {
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || 'Download failed');
    return res;
  }

  const text = await res.text();
  let data = {};
  try { data = text ? JSON.parse(text) : {}; } catch { data = {}; }
  if (!res.ok) {
    let detail = data.detail;
    if (!detail && Object.keys(data).length) {
      detail = Object.values(data).flat().join(', ');
    }
    if (!detail) {
      detail = res.status === 500 && !text.trim()
        ? 'Cannot reach the Django backend on port 8000. Start it in a second terminal with "npm run dev:backend" and wait until it says "Starting development server", then try again.'
        : res.status === 500
          ? 'Server error (500). Check the Django terminal for the traceback and refresh.'
          : `Request failed (${res.status})`;
    }
    const err = new Error(detail);
    err.status = res.status;
    err.data = data;
    throw err;
  }
  return data;
}

export async function login(username, password) {
  const data = await api('/api/auth/token/', { method: 'POST', body: { username, password } });
  setTokens(data.access, data.refresh);
  return data;
}

export async function downloadReport(fmt, month) {
  const res = await api(`/api/refills/reports/${fmt}/?month=${encodeURIComponent(month)}`, { raw: true });
  const blob = await res.blob();
  const cd = res.headers.get('Content-Disposition') || '';
  const match = cd.match(/filename="?([^";]+)"?/);
  const filename = match ? match[1] : `EPSS_AA01_Refill_Report_${month}.${fmt}`;
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export function currentMonth() {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}`;
}

export function num(v, digits = 2) {
  if (v === null || v === undefined || v === '') return '';
  const n = Number(v);
  if (Number.isNaN(n)) return String(v);
  return n.toLocaleString(undefined, { maximumFractionDigits: digits });
}

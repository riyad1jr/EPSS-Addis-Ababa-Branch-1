import React, { useState } from 'react';

const THEMES = [['light', 'Light'], ['dark', 'Dark'], ['green', 'Green'], ['purple', 'Purple']];
const KEY = 'epss_theme';

function savedTheme() {
  try {
    const t = localStorage.getItem(KEY);
    if (THEMES.some(([id]) => id === t)) return t;
  } catch { /* storage unavailable */ }
  return window.matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
}

// Apply before the first render to avoid a flash of the wrong theme.
document.documentElement.dataset.theme = savedTheme();

export default function ThemeSelect() {
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme);
  const change = (e) => {
    const next = e.target.value;
    document.documentElement.dataset.theme = next;
    try { localStorage.setItem(KEY, next); } catch { /* keep for this visit */ }
    setTheme(next);
  };
  return (
    <select className="theme-select" aria-label="Theme" value={theme} onChange={change}>
      {THEMES.map(([id, name]) => <option key={id} value={id}>{name} theme</option>)}
    </select>
  );
}

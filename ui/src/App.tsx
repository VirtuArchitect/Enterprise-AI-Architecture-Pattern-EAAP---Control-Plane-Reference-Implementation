import React, { useState } from 'react';
import { BrowserRouter, Routes, Route, NavLink, useLocation } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import {
  LayoutDashboard, Send, CheckSquare, ScrollText,
  Shield, ChevronRight, Activity, Menu, Sun, Moon
} from 'lucide-react';
import clsx from 'clsx';

import { DashboardPage } from './pages/DashboardPage';
import { RequestPage } from './pages/RequestPage';
import { ApprovalsPage } from './pages/ApprovalsPage';
import { AuditPage } from './pages/AuditPage';

const qc = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 10_000 } },
});

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, exact: true },
  { to: '/request', label: 'New Request', icon: Send },
  { to: '/approvals', label: 'Approvals', icon: CheckSquare },
  { to: '/audit', label: 'Audit Log', icon: ScrollText },
];

type ThemeMode = 'light' | 'dark';

function Sidebar({
  collapsed,
  onToggle,
  theme,
  onThemeToggle,
}: {
  collapsed: boolean;
  onToggle: () => void;
  theme: ThemeMode;
  onThemeToggle: () => void;
}) {
  const location = useLocation();
  const isDark = theme === 'dark';

  return (
    <aside className={clsx(
      'fixed left-0 top-0 h-full bg-[#0a0d14] border-r border-slate-800 flex flex-col z-30 transition-all duration-200',
      collapsed ? 'w-16' : 'w-56'
    )}>
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 py-5 border-b border-slate-800">
        <div className="w-8 h-8 rounded-lg bg-blue-600 flex items-center justify-center flex-shrink-0">
          <Shield className="w-4 h-4 text-white" />
        </div>
        {!collapsed && (
          <div className="min-w-0">
            <p className="text-sm font-semibold text-white leading-tight">EAAP</p>
            <p className="text-[10px] text-slate-500 leading-tight">Control Plane</p>
          </div>
        )}
        <button
          onClick={onToggle}
          className="ml-auto text-slate-500 hover:text-slate-300 transition-colors flex-shrink-0"
        >
          {collapsed ? <ChevronRight className="w-4 h-4" /> : <Menu className="w-4 h-4" />}
        </button>
      </div>

      {/* Nav */}
      <nav className="flex-1 p-2 space-y-0.5">
        {NAV_ITEMS.map(({ to, label, icon: Icon, exact }) => {
          const active = exact
            ? location.pathname === to
            : location.pathname.startsWith(to);
          return (
            <NavLink
              key={to}
              to={to}
              className={clsx(
                'flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-150 group',
                active
                  ? 'bg-blue-600/20 text-blue-400'
                  : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200'
              )}
            >
              <Icon className={clsx('w-4 h-4 flex-shrink-0', active && 'text-blue-400')} />
              {!collapsed && (
                <span className="text-sm font-medium truncate">{label}</span>
              )}
              {active && !collapsed && (
                <div className="ml-auto w-1.5 h-1.5 rounded-full bg-blue-400" />
              )}
            </NavLink>
          );
        })}
      </nav>

      {/* Footer */}
      {!collapsed && (
        <div className="p-4 border-t border-slate-800">
          <button
            type="button"
            onClick={onThemeToggle}
            className="mb-4 flex w-full items-center justify-between rounded-lg border border-slate-800 bg-[#151820] px-3 py-2 text-left text-xs font-semibold text-slate-300 transition-colors hover:bg-slate-800/60"
            aria-label={`Switch to ${isDark ? 'light' : 'dark'} mode`}
            aria-pressed={!isDark}
            title={`Switch to ${isDark ? 'light' : 'dark'} mode`}
          >
            <span>{isDark ? 'Dark mode' : 'Light mode'}</span>
            {isDark ? (
              <Moon className="h-3.5 w-3.5 text-blue-400" />
            ) : (
              <Sun className="h-3.5 w-3.5 text-amber-500" />
            )}
          </button>
          <div className="flex items-center gap-2">
            <Activity className="w-3 h-3 text-green-400 flex-shrink-0" />
            <span className="text-[10px] text-slate-500">GR-001 – GR-011 active</span>
          </div>
          <p className="text-[10px] text-slate-600 mt-1">EAAP v1.0 · AMD-001 v1.3</p>
        </div>
      )}
    </aside>
  );
}

function Layout() {
  const [collapsed, setCollapsed] = useState(false);
  const [theme, setTheme] = useState<ThemeMode>(() => {
    const saved = localStorage.getItem('eaap_theme');
    if (saved === 'light' || saved === 'dark') return saved;
    return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
  });
  const sidebarWidth = collapsed ? 64 : 224;

  React.useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.style.colorScheme = theme;
    localStorage.setItem('eaap_theme', theme);
  }, [theme]);

  return (
    <div className="min-h-screen bg-[#0f1117]">
      <Sidebar
        collapsed={collapsed}
        onToggle={() => setCollapsed(c => !c)}
        theme={theme}
        onThemeToggle={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}
      />
      <main
        className="min-h-screen transition-all duration-200"
        style={{ marginLeft: sidebarWidth }}
      >
        <Routes>
          <Route path="/" element={<DashboardPage />} />
          <Route path="/request" element={<RequestPage />} />
          <Route path="/approvals" element={<ApprovalsPage />} />
          <Route path="/audit" element={<AuditPage />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={qc}>
      <BrowserRouter>
        <Layout />
      </BrowserRouter>
    </QueryClientProvider>
  );
}

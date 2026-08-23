import { useEffect, useMemo, useState, type FormEvent } from 'react';
import { BrowserRouter, NavLink, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query';
import {
  Activity,
  Bell,
  CheckSquare,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  LayoutDashboard,
  LockKeyhole,
  Menu,
  ShieldCheck,
  ScrollText,
  Search,
  Send,
  Settings,
} from 'lucide-react';
import clsx from 'clsx';

import { ApprovalsPage } from './pages/ApprovalsPage';
import { AuditPage } from './pages/AuditPage';
import { DashboardPage } from './pages/DashboardPage';
import { HistoryPage } from './pages/HistoryPage';
import { RequestPage } from './pages/RequestPage';
import { SettingsPage } from './pages/SettingsPage';
import { ReadinessPage } from './pages/ReadinessPage';
import { getOrchestratorHealth } from './api/client';
import { isDemoMode } from './api/demoData';

const IDENTITY_UPDATED_EVENT = 'eaap-identity-updated';

const qc = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 10_000,
      refetchOnWindowFocus: false,
    },
  },
});

const NAV_ITEMS = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, exact: true },
  { to: '/request', label: 'Request Intake', icon: Send },
  { to: '/history', label: 'History Search', icon: Search },
  { to: '/approvals', label: 'Approval Queue', icon: CheckSquare },
  { to: '/audit', label: 'Audit Explorer', icon: ScrollText },
  { to: '/readiness', label: 'Readiness', icon: ShieldCheck },
  { to: '/settings', label: 'Settings', icon: Settings },
];

const PAGE_TITLES: Record<string, { title: string; eyebrow: string }> = {
  '/': { title: 'Control Plane Overview', eyebrow: 'EAAP operations' },
  '/request': { title: 'Request Intake', eyebrow: 'Plan and govern' },
  '/history': { title: 'History Search', eyebrow: 'Operational memory' },
  '/approvals': { title: 'Approval Queue', eyebrow: 'Human control points' },
  '/audit': { title: 'Audit Explorer', eyebrow: 'Immutable traceability' },
  '/readiness': { title: 'Production Readiness', eyebrow: 'Trust and release' },
  '/settings': { title: 'Settings', eyebrow: 'Configuration' },
};

function getStored(key: string, fallback: string) {
  if (typeof window === 'undefined') return fallback;
  return localStorage.getItem(key) ?? fallback;
}

function useIsDesktop() {
  const [isDesktop, setIsDesktop] = useState(() =>
    typeof window === 'undefined' ? true : window.matchMedia('(min-width: 768px)').matches,
  );

  useEffect(() => {
    const query = window.matchMedia('(min-width: 768px)');
    const update = () => setIsDesktop(query.matches);
    update();
    query.addEventListener('change', update);
    return () => query.removeEventListener('change', update);
  }, []);

  return isDesktop;
}

function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const location = useLocation();
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: getOrchestratorHealth,
    refetchInterval: 30_000,
  });
  const framework = health?.eaap_framework_version
    ? `EAAP v${health.eaap_framework_version}`
    : 'EAAP v1.0';
  const boundary = health?.eaap_trust_boundary_model ?? 'AMD-001 v1.3';

  return (
    <aside
      className={clsx(
        'fixed inset-y-0 left-0 z-40 hidden flex-col border-r border-slate-900 bg-slate-950 text-slate-300 shadow-xl transition-[width] duration-200 md:flex',
        collapsed ? 'w-18' : 'w-64',
      )}
    >
      <div className="flex h-16 items-center gap-3 border-b border-slate-800 px-4">
        <img
          src="/eaap-mark.svg"
          alt="EAAP"
          className="h-9 w-9 shrink-0 rounded"
        />
        {!collapsed && (
          <div className="min-w-0">
            <div className="text-sm font-semibold text-white">EAAP Orchestrator</div>
            <div className="text-xs text-slate-500">Governed AI operations</div>
          </div>
        )}
        <button
          type="button"
          onClick={onToggle}
          className="ml-auto grid h-8 w-8 place-items-center rounded text-slate-500 hover:bg-slate-900 hover:text-slate-200"
          aria-label={collapsed ? 'Expand navigation' : 'Collapse navigation'}
          title={collapsed ? 'Expand navigation' : 'Collapse navigation'}
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      <nav className="flex-1 space-y-1 px-2 py-4">
        {NAV_ITEMS.map(({ to, label, icon: Icon, exact }) => {
          const active = exact ? location.pathname === to : location.pathname.startsWith(to);
          return (
            <NavLink
              key={to}
              to={to}
              title={collapsed ? label : undefined}
              className={clsx(
                'flex h-10 items-center gap-3 rounded px-3 text-sm font-medium transition-colors',
                active
                  ? 'bg-cyan-400 text-slate-950'
                  : 'text-slate-400 hover:bg-slate-900 hover:text-slate-100',
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </NavLink>
          );
        })}
      </nav>

      <div className={clsx('border-t border-slate-800 px-4 py-4', collapsed && 'px-3')}>
        <div className={clsx('flex items-center gap-2', collapsed && 'justify-center')}>
          <span className="h-2 w-2 rounded-full bg-emerald-400" />
          {!collapsed && <span className="text-xs text-slate-500">GR-001 to GR-011 active</span>}
        </div>
        {!collapsed && (
          <div className="mt-3 grid grid-cols-2 gap-2 text-xs">
            <div className="rounded border border-slate-800 px-2 py-1.5">
              <div className="text-slate-500">Framework</div>
              <div className="font-semibold text-slate-200">{framework}</div>
            </div>
            <div className="rounded border border-slate-800 px-2 py-1.5">
              <div className="text-slate-500">Boundary</div>
              <div className="font-semibold text-slate-200">{boundary}</div>
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}

function TopBar() {
  const location = useLocation();
  const navigate = useNavigate();
  const page = PAGE_TITLES[location.pathname] ?? PAGE_TITLES['/'];
  const [tenant, setTenant] = useState(() => getStored('eaap_tenant', 'tenant-default'));
  const [user, setUser] = useState(() => getStored('eaap_user', 'operator@enterprise.com'));
  const [roles, setRoles] = useState(() => getStored('eaap_roles', 'orchestrator-user'));
  const [searchText, setSearchText] = useState('');

  useEffect(() => {
    function refreshIdentity() {
      setTenant(getStored('eaap_tenant', 'tenant-default'));
      setUser(getStored('eaap_user', 'operator@enterprise.com'));
      setRoles(getStored('eaap_roles', 'orchestrator-user'));
    }

    window.addEventListener(IDENTITY_UPDATED_EVENT, refreshIdentity);
    window.addEventListener('storage', refreshIdentity);
    return () => {
      window.removeEventListener(IDENTITY_UPDATED_EVENT, refreshIdentity);
      window.removeEventListener('storage', refreshIdentity);
    };
  }, []);

  const initials = useMemo(() => {
    const name = user.split('@')[0] || 'operator';
    return name
      .split(/[._-]/)
      .slice(0, 2)
      .map((part) => part.charAt(0).toUpperCase())
      .join('');
  }, [user]);

  function persistTenant(value: string) {
    setTenant(value);
    localStorage.setItem('eaap_tenant', value);
    window.dispatchEvent(new Event(IDENTITY_UPDATED_EVENT));
  }

  function persistUser(value: string) {
    setUser(value);
    localStorage.setItem('eaap_user', value);
    window.dispatchEvent(new Event(IDENTITY_UPDATED_EVENT));
  }

  function persistRoles(value: string) {
    setRoles(value);
    localStorage.setItem('eaap_roles', value);
    window.dispatchEvent(new Event(IDENTITY_UPDATED_EVENT));
  }

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    const q = searchText.trim();
    navigate(q ? `/history?q=${encodeURIComponent(q)}` : '/history');
  }

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="flex h-16 items-center gap-3 px-4 md:gap-4 md:px-6">
        <div className="min-w-0 flex-1">
          <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{page.eyebrow}</div>
          <h1 className="truncate text-base font-semibold text-slate-950 md:text-lg">{page.title}</h1>
        </div>

        <form
          onSubmit={submitSearch}
          className="hidden h-9 w-72 items-center gap-2 rounded border border-slate-200 bg-slate-50 px-3 text-sm text-slate-500 lg:flex"
        >
          <Search className="h-4 w-4" />
          <input
            className="min-w-0 flex-1 bg-transparent text-sm text-slate-900 outline-none placeholder:text-slate-500"
            value={searchText}
            onChange={(event) => setSearchText(event.target.value)}
            placeholder="Search correlation ID, change..."
          />
        </form>

        <label className="hidden items-center gap-2 text-xs text-slate-500 xl:flex">
          Tenant
          <input
            className="h-9 w-40 rounded border border-slate-200 bg-white px-2 text-sm text-slate-900 outline-none focus:border-cyan-500 focus:ring-2 focus:ring-cyan-100"
            value={tenant}
            onChange={(event) => persistTenant(event.target.value)}
          />
        </label>

        <label className="hidden items-center gap-2 text-xs text-slate-500 xl:flex">
          User
          <input
            className="h-9 w-56 rounded border border-slate-200 bg-white px-2 text-sm text-slate-900 outline-none focus:border-cyan-500 focus:ring-2 focus:ring-cyan-100"
            value={user}
            onChange={(event) => persistUser(event.target.value)}
          />
        </label>

        <label className="hidden items-center gap-2 text-xs text-slate-500 2xl:flex">
          Roles
          <input
            className="h-9 w-48 rounded border border-slate-200 bg-white px-2 text-sm text-slate-900 outline-none focus:border-cyan-500 focus:ring-2 focus:ring-cyan-100"
            value={roles}
            onChange={(event) => persistRoles(event.target.value)}
          />
        </label>

        <button
          type="button"
          className="grid h-9 w-9 place-items-center rounded border border-slate-200 text-slate-500 hover:bg-slate-50 hover:text-slate-900"
          aria-label="Notifications"
          title="Notifications"
        >
          <Bell className="h-4 w-4" />
        </button>

        <div className="grid h-9 w-9 place-items-center rounded bg-slate-900 text-sm font-semibold text-white">
          {initials || 'OP'}
        </div>
      </div>
    </header>
  );
}

function MobileNav() {
  const location = useLocation();
  return (
    <nav className="sticky top-16 z-20 flex gap-2 overflow-x-auto border-b border-slate-200 bg-white px-3 py-2 scrollbar-thin md:hidden">
      {NAV_ITEMS.map(({ to, label, icon: Icon, exact }) => {
        const active = exact ? location.pathname === to : location.pathname.startsWith(to);
        return (
          <NavLink
            key={to}
            to={to}
            className={clsx(
              'inline-flex h-9 shrink-0 items-center gap-2 rounded border px-3 text-sm font-semibold',
              active
                ? 'border-cyan-500 bg-cyan-50 text-cyan-800'
                : 'border-slate-200 bg-white text-slate-600',
            )}
          >
            <Icon className="h-4 w-4" />
            {label}
          </NavLink>
        );
      })}
    </nav>
  );
}

function Layout() {
  const [collapsed, setCollapsed] = useState(false);
  const isDesktop = useIsDesktop();
  const sidebarWidth = isDesktop ? (collapsed ? 72 : 256) : 0;
  const demoMode = isDemoMode();

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed((value) => !value)} />
      <div className="min-h-screen transition-[margin] duration-200" style={{ marginLeft: sidebarWidth }}>
        {demoMode && (
          <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-sm font-semibold text-amber-950">
            Static demo mode: workflows use deterministic sample data. Live APIs require a hosted EAAP backend.
          </div>
        )}
        <TopBar />
        <MobileNav />
        <main className="px-3 py-4 md:px-6 md:py-6">
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/request" element={<RequestPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/approvals" element={<ApprovalsPage />} />
            <Route path="/audit" element={<AuditPage />} />
            <Route path="/readiness" element={<ReadinessPage />} />
            <Route path="/settings" element={<SettingsPage />} />
          </Routes>
        </main>
      </div>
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

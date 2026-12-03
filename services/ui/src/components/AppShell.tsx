import React, { useEffect, useState } from 'react';
import { Link, NavLink, useLocation } from 'react-router-dom';
import { clsx } from 'clsx';
import { Compass, FlaskConical, History, LayoutDashboard, LogOut, Menu, UserRound, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { PRESETS } from '../domain/verdict';
import { Logo } from './Logo';

const GROUPS = [
  {
    title: 'Workspace',
    links: [
      { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
      { to: '/validate', label: 'Validate', icon: FlaskConical },
      { to: '/discover', label: 'Discover', icon: Compass },
      { to: '/history', label: 'History', icon: History },
    ],
  },
  { title: 'Account', links: [{ to: '/profile', label: 'Profile', icon: UserRound }] },
];

const TITLES: Record<string, string> = Object.fromEntries(GROUPS.flatMap((g) => g.links.map((l) => [l.to, l.label])));

const SidebarContent: React.FC = () => {
  const { user, profile, logout } = useAuth();
  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center px-5">
        <Link to="/dashboard" aria-label="Idea Validator dashboard">
          <Logo />
        </Link>
      </div>

      <nav aria-label="Main" className="flex-1 space-y-6 px-3 py-4">
        {GROUPS.map((group) => (
          <div key={group.title}>
            <p className="px-3 pb-1.5 text-xs font-semibold text-muted">{group.title}</p>
            <ul className="space-y-0.5">
              {group.links.map(({ to, label, icon: Icon }) => (
                <li key={to}>
                  <NavLink
                    to={to}
                    className={({ isActive }) =>
                      clsx(
                        'flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-semibold transition-colors',
                        isActive ? 'bg-brand-soft text-brand-dark' : 'text-muted hover:bg-mist hover:text-ink',
                      )
                    }
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                    {label}
                  </NavLink>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </nav>

      <div className="border-t border-line p-3">
        <div className="flex items-center gap-3 rounded-lg p-2">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-brand text-sm font-semibold text-white">
            {(user?.email || 'U')[0].toUpperCase()}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-semibold">{user?.email || 'Signed in'}</p>
            <p className="text-xs text-muted">{PRESETS[profile?.goal || 'startup'].label} goal</p>
          </div>
          <button
            type="button"
            onClick={logout}
            className="rounded-lg p-2 text-muted hover:bg-mist hover:text-nogo"
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
};

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();
  const { pathname } = useLocation();
  const [open, setOpen] = useState(false);

  useEffect(() => setOpen(false), [pathname]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false);
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [open]);

  if (!isAuthenticated || pathname === '/login') return <>{children}</>;

  return (
    <div className="min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-line bg-sheet lg:block">
        <SidebarContent />
      </aside>

      {open && (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Menu">
          <button type="button" className="absolute inset-0 bg-ink/40" aria-label="Close menu" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 w-72 max-w-[85vw] bg-sheet shadow-xl">
            <button
              type="button"
              onClick={() => setOpen(false)}
              className="absolute right-3 top-3.5 rounded-lg p-2 text-muted hover:bg-mist"
              aria-label="Close menu"
            >
              <X className="h-5 w-5" />
            </button>
            <SidebarContent />
          </div>
        </div>
      )}

      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-sheet/90 px-4 backdrop-blur sm:px-8">
          <button
            type="button"
            onClick={() => setOpen(true)}
            className="-ml-2 rounded-lg p-2 text-muted hover:bg-mist lg:hidden"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <p className="text-sm">
            <span className="hidden text-muted sm:inline">Idea Validator / </span>
            <span className="font-semibold">{TITLES[pathname] ?? ''}</span>
          </p>
          <span
            className="badge ml-auto bg-pivot-soft text-pivot"
            title="Validate and Discover use example results until the agents are connected."
          >
            <span className="h-1.5 w-1.5 rounded-full bg-pivot-bright" aria-hidden="true" />
            Sample data
          </span>
          {pathname !== '/validate' && (
            <Link to="/validate" className="btn-primary hidden sm:inline-flex">
              New validation
            </Link>
          )}
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
};

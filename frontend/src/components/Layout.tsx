import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  CheckSquare,
  ClipboardList,
  LogOut,
  Menu,
  MessageSquareText,
  Search,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";

const navItems = [
  { to: "/", label: "Dashboard", icon: Activity },
  { to: "/patients", label: "Patients", icon: Users },
  { to: "/trials", label: "Trial Match", icon: Search },
  { to: "/eligibility", label: "Eligibility & RAG", icon: MessageSquareText },
  { to: "/referrals", label: "Referrals", icon: ClipboardList },
];

export const Layout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-600 text-white font-bold">
              TM
            </div>
            <div>
              <p className="text-sm font-bold leading-tight text-slate-900">TrialMatch</p>
              <p className="text-[11px] leading-tight text-slate-500">Clinical Pre-Screening</p>
            </div>
          </div>

          {/* Desktop Navigation */}
          <nav className="hidden items-center gap-1 md:flex">
            {navItems.map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium transition ${
                    isActive
                      ? "bg-teal-50 text-teal-700"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                {label}
              </NavLink>
            ))}
          </nav>

          {/* User badge & mobile toggle */}
          <div className="flex items-center gap-2">
            {user && (
              <div className="hidden items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 sm:flex">
                {user.role === "approver" ? (
                  <ShieldCheck className="h-4 w-4 text-teal-600" />
                ) : (
                  <CheckSquare className="h-4 w-4 text-slate-500" />
                )}
                <span className="text-xs font-medium text-slate-700">{user.full_name}</span>
                <span
                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                    user.role === "approver"
                      ? "bg-teal-100 text-teal-800"
                      : "bg-slate-200 text-slate-700"
                  }`}
                >
                  {user.role}
                </span>
              </div>
            )}
            <button
              onClick={handleLogout}
              className="hidden items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100 md:flex"
              title="Sign out"
            >
              <LogOut className="h-3.5 w-3.5" />
              Logout
            </button>
            <button
              onClick={() => setMenuOpen((o) => !o)}
              className="rounded-lg border border-slate-200 p-2 text-slate-600 md:hidden"
              aria-label="Toggle navigation menu"
            >
              {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </div>

        {/* Mobile Drawer Navigation (375px friendly) */}
        {menuOpen && (
          <div className="border-t border-slate-200 bg-white px-4 py-3 md:hidden">
            <nav className="flex flex-col gap-1">
              {navItems.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/"}
                  onClick={() => setMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2 rounded-lg px-3 py-2 text-sm font-medium ${
                      isActive ? "bg-teal-50 text-teal-700" : "text-slate-700"
                    }`
                  }
                >
                  <Icon className="h-4 w-4" />
                  {label}
                </NavLink>
              ))}
              <div className="mt-2 flex items-center justify-between border-t border-slate-100 pt-2">
                <span className="text-xs text-slate-500">
                  {user?.email} ({user?.role})
                </span>
                <button
                  onClick={handleLogout}
                  className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700"
                >
                  Logout
                </button>
              </div>
            </nav>
          </div>
        )}
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6">
        <Outlet />
      </main>

      <footer className="border-t border-slate-200 bg-white py-4 text-center text-xs text-slate-500">
        TrialMatch (UBI-EC27-01) · Synthetic patient data only · Human approval required before referral.
      </footer>
    </div>
  );
};

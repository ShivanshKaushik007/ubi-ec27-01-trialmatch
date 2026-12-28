import React, { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import {
  Activity,
  CheckSquare,
  ClipboardList,
  LogOut,
  Menu,
  MessageSquareText,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  ShieldCheck,
  Users,
} from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import { BrandMark } from "@/components/motion/BrandMark";
import { PageTransition } from "@/components/motion/PageTransition";
import { HealthIndicator } from "@/components/layout/HealthIndicator";
import { Badge } from "@/components/ui/Badge";
import { CommandPalette } from "@/components/ui/CommandPalette";
import { Drawer } from "@/components/ui/Drawer";
import { cn } from "@/lib/cn";
import { SPRING_INDICATOR } from "@/lib/motion";

const navItems = [
  { to: "/", label: "Dashboard", eyebrow: "Overview & DQ", icon: Activity },
  { to: "/patients", label: "Patients", eyebrow: "Synthetic Workspace", icon: Users },
  { to: "/trials", label: "Trial Match", eyebrow: "Ranked Search", icon: Search },
  {
    to: "/eligibility",
    label: "Eligibility & RAG",
    eyebrow: "Agent & Citations",
    icon: MessageSquareText,
  },
  {
    to: "/referrals",
    label: "Referrals",
    eyebrow: "Approval Gate",
    icon: ClipboardList,
  },
];

function getRouteMeta(pathname: string) {
  return navItems.find((item) =>
    item.to === "/" ? pathname === "/" : pathname.startsWith(item.to)
  ) ?? navItems[0];
}

export const Layout: React.FC = () => {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);

  const activeMeta = getRouteMeta(location.pathname);

  const handleLogout = () => {
    setMobileOpen(false);
    logout();
    navigate("/login");
  };

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      {/* Desktop collapsible sidebar rail */}
      <aside
        className={cn(
          "sticky top-0 hidden h-screen shrink-0 flex-col border-r border-rule bg-well/65 transition-[width] duration-200 lg:flex",
          collapsed ? "w-[72px]" : "w-[248px]"
        )}
      >
        <div
          className={cn(
            "flex h-[56px] items-center border-b border-rule-soft px-4",
            collapsed ? "justify-center px-0" : "justify-between"
          )}
        >
          <div className="flex items-center gap-2.5 overflow-hidden">
            <BrandMark size="sm" />
            {!collapsed && (
              <div className="min-w-0">
                <p className="truncate text-[14px] font-semibold leading-tight text-ink">
                  TrialMatch
                </p>
                <p className="eyebrow truncate text-[9px] text-ink-3">
                  UBI-EC27-01
                </p>
              </div>
            )}
          </div>
          {!collapsed && (
            <button
              type="button"
              onClick={() => setCollapsed(true)}
              aria-label="Collapse sidebar"
              className="rounded-md p-1.5 text-ink-3 transition-colors hover:bg-wash hover:text-ink"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          )}
        </div>

        <nav
          aria-label="Primary navigation"
          className="flex flex-1 flex-col gap-1 p-2.5"
        >
          {collapsed && (
            <button
              type="button"
              onClick={() => setCollapsed(false)}
              aria-label="Expand sidebar"
              className="mb-1 flex h-9 items-center justify-center rounded-lg text-ink-3 transition-colors hover:bg-wash hover:text-ink"
            >
              <PanelLeftOpen className="h-4 w-4" />
            </button>
          )}

          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              title={collapsed ? label : undefined}
              className={({ isActive }) =>
                cn(
                  "relative flex h-9 items-center gap-2.5 rounded-lg px-2.5 text-[13px] font-medium transition-colors duration-150",
                  collapsed && "justify-center px-0",
                  isActive
                    ? "text-clinical"
                    : "text-ink-2 hover:bg-wash/70 hover:text-ink"
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <motion.span
                      layoutId="nav-active-rail"
                      transition={SPRING_INDICATOR}
                      className="absolute inset-0 rounded-lg border border-clinical/15 bg-clinical-soft"
                    />
                  )}
                  <Icon className="relative z-10 h-4 w-4 shrink-0" />
                  {!collapsed && <span className="relative z-10 truncate">{label}</span>}
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="space-y-2.5 border-t border-rule-soft p-2.5">
          <HealthIndicator collapsed={collapsed} />

          {user && (
            <div
              className={cn(
                "rounded-lg border border-rule-soft bg-surface p-2.5",
                collapsed && "flex flex-col items-center p-2"
              )}
            >
              <div className="flex items-center gap-2">
                <div
                  className={cn(
                    "flex h-7 w-7 shrink-0 items-center justify-center rounded-full border",
                    user.role === "approver"
                      ? "border-clinical/20 bg-clinical-soft text-clinical"
                      : "border-rule bg-well text-ink-2"
                  )}
                >
                  {user.role === "approver" ? (
                    <ShieldCheck className="h-3.5 w-3.5" />
                  ) : (
                    <CheckSquare className="h-3.5 w-3.5" />
                  )}
                </div>
                {!collapsed && (
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-xs font-semibold text-ink">
                      {user.full_name}
                    </p>
                    <p className="truncate text-[11px] text-ink-3">{user.email}</p>
                  </div>
                )}
              </div>

              {!collapsed && (
                <div className="mt-2.5 flex items-center justify-between gap-2 border-t border-rule-soft pt-2">
                  <Badge
                    variant={user.role === "approver" ? "clinical" : "neutral"}
                    className="uppercase"
                  >
                    {user.role}
                  </Badge>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-medium text-ink-2 transition-colors hover:bg-well hover:text-ink"
                  >
                    <LogOut className="h-3 w-3" />
                    Sign out
                  </button>
                </div>
              )}

              {collapsed && (
                <button
                  type="button"
                  onClick={handleLogout}
                  title="Sign out"
                  aria-label="Sign out"
                  className="mt-2 rounded-md p-1.5 text-ink-3 transition-colors hover:bg-well hover:text-ink"
                >
                  <LogOut className="h-3.5 w-3.5" />
                </button>
              )}
            </div>
          )}
        </div>
      </aside>

      {/* Main content column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-[56px] items-center justify-between gap-3 border-b border-rule bg-canvas/90 px-4 backdrop-blur-sm lg:px-7">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="rounded-lg border border-rule bg-surface p-1.5 text-ink-2 hover:bg-well lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex items-center gap-2 lg:hidden">
              <BrandMark size="sm" />
              <span className="text-sm font-semibold text-ink">TrialMatch</span>
            </div>
            <div className="hidden min-w-0 items-center gap-2 lg:flex">
              <span className="eyebrow text-ink-3">{activeMeta.eyebrow}</span>
              <span className="text-rule-strong">/</span>
              <span className="truncate text-[13px] font-medium text-ink">
                {activeMeta.label}
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden items-center gap-1.5 rounded-md border border-rule-soft bg-surface px-2.5 py-1 text-[11px] font-medium text-ink-2 xl:inline-flex">
              <ShieldCheck className="h-3.5 w-3.5 text-clinical" />
              Synthetic data only · Human approval required
            </span>
            <button
              type="button"
              onClick={() => setCmdOpen(true)}
              className="inline-flex h-8 items-center gap-2 rounded-lg border border-rule bg-surface px-2.5 text-xs text-ink-2 shadow-hairline transition-colors hover:border-rule-strong hover:bg-well hover:text-ink"
              aria-label="Open quick command menu"
            >
              <Search className="h-3.5 w-3.5 text-ink-3" />
              <span className="hidden sm:inline">Quick jump</span>
              <kbd className="font-data hidden rounded border border-rule-soft bg-well px-1 py-0.5 text-[10px] text-ink-3 sm:inline-block">
                Ctrl K
              </kbd>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[85rem] flex-1 px-4 py-6 lg:px-7 lg:py-8">
          <PageTransition routeKey={location.pathname}>
            <Outlet />
          </PageTransition>
        </main>

        <footer className="border-t border-rule-soft px-4 py-4 text-center text-[11px] text-ink-3 lg:px-7">
          <span className="font-data">TrialMatch (UBI-EC27-01)</span> · De-identified synthetic patient profiles only · ClinicalTrials.gov API v2 · Explicit <span className="font-data">approver</span> confirmation required before referral.
        </footer>
      </div>

      {/* Mobile slide-over navigation drawer (375px friendly) */}
      <Drawer
        open={mobileOpen}
        onOpenChange={setMobileOpen}
        side="left"
        size="md"
        title="TrialMatch"
        description="Clinical Trial Pre-Screening Assistant"
        footer={
          user ? (
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-ink">{user.full_name}</p>
                <p className="truncate text-[11px] text-ink-3">
                  {user.email} · {user.role}
                </p>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-rule bg-surface px-2.5 py-1.5 text-xs font-medium text-ink hover:bg-well"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </button>
            </div>
          ) : null
        }
      >
        <nav aria-label="Mobile navigation" className="flex flex-col gap-1">
          {navItems.map(({ to, label, eyebrow, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                cn(
                  "flex items-center gap-3 rounded-lg border px-3 py-2.5 transition-colors",
                  isActive
                    ? "border-clinical/15 bg-clinical-soft text-clinical"
                    : "border-transparent text-ink-2 hover:bg-well hover:text-ink"
                )
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              <div className="min-w-0">
                <p className="text-[13px] font-medium leading-tight">{label}</p>
                <p className="text-[11px] opacity-80">{eyebrow}</p>
              </div>
            </NavLink>
          ))}
        </nav>
        <div className="mt-5 border-t border-rule-soft pt-4">
          <HealthIndicator />
        </div>
      </Drawer>

      <CommandPalette open={cmdOpen} onOpenChange={setCmdOpen} />
    </div>
  );
};

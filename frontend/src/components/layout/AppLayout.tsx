import { useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import {
  Activity,
  BarChart3,
  Bot,
  Compass,
  FolderKanban,
  Globe,
  LayoutDashboard,
  LogIn,
  LogOut,
  Menu,
  MessageSquare,
  Palette,
  Settings,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
  Trophy,
  User as UserIcon,
  Users,
  Video,
  X,
} from "lucide-react";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import { useAuth } from "@/features/auth/AuthContext";
import { cn } from "@/lib/cn";

interface NavItem {
  to: string;
  label: string;
  icon: typeof LayoutDashboard;
  end?: boolean;
}

const baseNavItems: NavItem[] = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/system", label: "System Status", icon: Activity },
  { to: "/design-system", label: "Design System", icon: Palette },
];

const accountNavItems: NavItem[] = [
  { to: "/discover", label: "Discover Peers", icon: Compass },
  { to: "/rooms", label: "Study Rooms", icon: Video },
  { to: "/communities", label: "Communities", icon: Globe },
  { to: "/workspaces", label: "Workspaces", icon: FolderKanban },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/gamification", label: "Achievements", icon: Trophy },
  { to: "/assistant", label: "AI Assistant", icon: Bot },
  { to: "/connections", label: "Connections", icon: Users },
  { to: "/messages", label: "Messages", icon: MessageSquare },
  { to: "/preferences", label: "Preferences", icon: SlidersHorizontal },
  { to: "/profile", label: "Profile", icon: UserIcon },
  { to: "/settings", label: "Settings", icon: Settings },
];

function BrandMark() {
  return (
    <div className="flex items-center gap-2.5">
      <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-violet to-brand-blue text-white shadow-sm">
        <Sparkles className="h-4.5 w-4.5" aria-hidden="true" />
      </div>
      <div className="leading-tight">
        <span className="block font-display text-base font-bold tracking-tight text-ink">
          Zenex <span className="text-brand-violet">2.0</span>
        </span>
        <span className="block text-[11px] font-medium text-ink-subtle">
          Identity &amp; Core
        </span>
      </div>
    </div>
  );
}

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const navItems = user
    ? user.role === "admin"
      ? [...baseNavItems, ...accountNavItems, { to: "/admin", label: "Admin", icon: ShieldCheck }]
      : [...baseNavItems, ...accountNavItems]
    : baseNavItems;

  async function handleLogout() {
    await logout();
    setMobileOpen(false);
    navigate("/login");
  }

  return (
    <div className="min-h-screen bg-canvas text-ink">
      {/* Desktop Sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-line bg-surface/90 backdrop-blur-md lg:flex">
        <div className="flex h-16 shrink-0 items-center border-b border-line px-5">
          <BrandMark />
        </div>

        <nav aria-label="Primary navigation" className="min-h-0 flex-1 space-y-1 overflow-y-auto p-3">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                cn(
                  "relative flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors",
                  isActive
                    ? "text-ink"
                    : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && (
                    <motion.span
                      layoutId="zenex-sidebar-active"
                      transition={{ type: "spring", stiffness: 380, damping: 32 }}
                      className="absolute inset-0 rounded-xl border border-brand-violet/20 bg-gradient-to-r from-brand-violet/12 to-brand-blue/10"
                    />
                  )}
                  <Icon
                    className={cn(
                      "relative z-10 h-4 w-4",
                      isActive ? "text-brand-violet" : "text-ink-subtle",
                    )}
                    aria-hidden="true"
                  />
                  <span className="relative z-10">{label}</span>
                </>
              )}
            </NavLink>
          ))}
        </nav>

        <div className="shrink-0 border-t border-line p-4">
          {user ? (
            <div className="space-y-3 rounded-xl bg-surface-muted p-3">
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-ink">
                  {user.profile.display_name}
                </p>
                <p className="truncate font-mono text-[11px] text-ink-subtle">
                  @{user.username}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void handleLogout()}
                aria-label="Sign out"
                className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink-muted transition-colors hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-violet/50 focus-visible:ring-offset-2 focus-visible:ring-offset-surface-muted"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                Sign Out
              </button>
            </div>
          ) : (
            <div className="space-y-2 rounded-xl bg-surface-muted p-3">
              <p className="text-xs font-semibold text-ink">Phase 02 Active</p>
              <p className="text-xs text-ink-subtle">
                Authentication &amp; user identity system.
              </p>
            </div>
          )}
        </div>
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => setMobileOpen(false)}
              className="fixed inset-0 z-40 bg-navy-950/60 backdrop-blur-sm lg:hidden"
            />
            <motion.aside
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={{ type: "spring", stiffness: 360, damping: 34 }}
              aria-label="Mobile navigation"
              className="fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-line bg-surface lg:hidden"
            >
              <div className="flex h-16 shrink-0 items-center justify-between border-b border-line px-5">
                <BrandMark />
                <button
                  type="button"
                  onClick={() => setMobileOpen(false)}
                  aria-label="Close navigation menu"
                  className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-ink-muted hover:bg-surface-muted hover:text-ink"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>
              <nav aria-label="Mobile navigation links" className="min-h-0 flex-1 space-y-1 overflow-y-auto p-3">
                {navItems.map(({ to, label, icon: Icon, end }) => (
                  <NavLink
                    key={to}
                    to={to}
                    end={end}
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors",
                        isActive
                          ? "border border-brand-violet/20 bg-brand-violet/12 text-ink"
                          : "text-ink-muted hover:bg-surface-muted hover:text-ink",
                      )
                    }
                  >
                    <Icon className="h-4 w-4" aria-hidden="true" />
                    <span>{label}</span>
                  </NavLink>
                ))}
              </nav>
              {user && (
                <div className="shrink-0 border-t border-line p-4">
                  <div className="space-y-3 rounded-xl bg-surface-muted p-3">
                    <div className="min-w-0">
                      <p className="truncate text-xs font-semibold text-ink">
                        {user.profile.display_name}
                      </p>
                      <p className="truncate font-mono text-[11px] text-ink-subtle">
                        @{user.username}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => void handleLogout()}
                      aria-label="Sign out"
                      className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-violet/50 focus-visible:ring-offset-2 focus-visible:ring-offset-surface-muted"
                    >
                      <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                      Sign Out
                    </button>
                  </div>
                </div>
              )}
            </motion.aside>
          </>
        )}
      </AnimatePresence>

      {/* Main Column */}
      <div className="lg:pl-64">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-line bg-surface/80 px-4 backdrop-blur-md sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-line bg-surface text-ink-muted hover:bg-surface-muted hover:text-ink lg:hidden"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="hidden sm:block">
              <p className="text-xs font-medium text-ink-subtle">
                Learn Together. Grow Together.
              </p>
            </div>
            <div className="sm:hidden">
              <span className="font-display text-sm font-bold text-ink">Zenex 2.0</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {user ? (
              <NavLink
                to="/profile"
                className="inline-flex items-center gap-2 rounded-full border border-line bg-surface px-3 py-1 text-xs font-medium text-ink transition-colors hover:border-brand-violet/40"
              >
                <UserIcon className="h-3.5 w-3.5 text-brand-violet" aria-hidden="true" />
                <span className="hidden sm:inline">{user.profile.display_name}</span>
              </NavLink>
            ) : (
              <>
                <NavLink
                  to="/login"
                  className="inline-flex items-center gap-1.5 rounded-full border border-line bg-surface px-3 py-1 text-xs font-medium text-ink-muted transition-colors hover:border-brand-violet/40 hover:text-ink"
                >
                  <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Sign In</span>
                </NavLink>
                <NavLink
                  to="/register"
                  className="hidden items-center rounded-full bg-gradient-to-r from-brand-violet to-brand-blue px-3 py-1 text-xs font-medium text-white transition-all hover:brightness-110 sm:inline-flex"
                >
                  Get Started
                </NavLink>
              </>
            )}
            <ThemeToggle />
          </div>
        </header>

        <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8">
          <AnimatePresence mode="wait">
            <motion.div
              key={location.pathname}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2, ease: "easeOut" }}
            >
              <Outlet />
            </motion.div>
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}

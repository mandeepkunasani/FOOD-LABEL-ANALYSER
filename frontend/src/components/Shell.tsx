import { useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import clsx from "clsx";
import { BarChart3, Camera, GitCompareArrows, History, LogOut, Moon, Sun, UserRound } from "lucide-react";
import { Logo } from "./ui";
import { useAuth } from "../store/auth";
import { authApi } from "../lib/api";
import { queryClient } from "../lib/query";

const nav = [
  { to: "/scan", label: "Scan", icon: Camera },
  { to: "/history", label: "History", icon: History },
  { to: "/compare", label: "Compare", icon: GitCompareArrows },
  { to: "/insights", label: "Insights", icon: BarChart3 },
  { to: "/profile", label: "Profile", icon: UserRound },
];

export function useTheme() {
  const [dark, setDark] = useState(() => document.documentElement.classList.contains("dark"));
  const toggle = () => {
    const next = !dark;
    document.documentElement.classList.toggle("dark", next);
    try {
      localStorage.setItem("foodde-theme", next ? "dark" : "light");
    } catch {
      /* ignore */
    }
    setDark(next);
  };
  return { dark, toggle };
}

export async function signOut() {
  await authApi.logout().catch(() => undefined);
  queryClient.clear();
  useAuth.getState().clear();
}

export function Shell() {
  const user = useAuth((s) => s.user);
  const { dark, toggle } = useTheme();
  const navigate = useNavigate();
  return (
    <div className="min-h-full pb-24 md:pb-0">
      <header className="sticky top-0 z-30 border-b border-line bg-app/85 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-6xl items-center gap-4 px-4">
          <Link to="/scan" aria-label="FoodDE home">
            <Logo />
          </Link>
          <nav className="ml-6 hidden items-center gap-1 md:flex">
            {nav.slice(0, 4).map(({ to, label, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  clsx("flex items-center gap-2 rounded-full px-4 py-2 text-sm font-semibold transition", isActive ? "bg-basil-600 text-white" : "text-muted hover:bg-soft hover:text-ink")
                }
              >
                <Icon className="h-4 w-4" /> {label}
              </NavLink>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1">
            <button className="btn-ghost p-2.5" onClick={toggle} aria-label="Toggle dark mode">
              {dark ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
            </button>
            <NavLink to="/profile" className="hidden items-center gap-2 rounded-full py-1 pl-1 pr-3 text-sm font-semibold hover:bg-soft md:flex">
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-lime-zest text-basil-900">{user?.full_name.slice(0, 1).toUpperCase()}</span>
              {user?.full_name.split(" ")[0]}
            </NavLink>
            <button className="btn-ghost hidden p-2.5 md:inline-flex" onClick={() => void signOut().then(() => navigate("/"))} aria-label="Sign out" title="Sign out">
              <LogOut className="h-5 w-5" />
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6 sm:py-10">
        <Outlet />
      </main>
      <footer className="mx-auto max-w-6xl px-4 pb-8 text-center text-xs text-muted">
        FoodDE gives general nutrition information, not medical advice. Always check the physical label if you have a severe allergy.
      </footer>
      {/* Mobile bottom navigation */}
      <nav className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-card/95 pb-[env(safe-area-inset-bottom)] backdrop-blur md:hidden">
        {nav.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to} className={({ isActive }) => clsx("flex flex-col items-center gap-0.5 py-2.5 text-[11px] font-semibold", isActive ? "text-basil-600" : "text-muted")}>
            {({ isActive }) => (
              <>
                <span className={clsx("flex h-8 w-12 items-center justify-center rounded-full transition", isActive && "bg-basil-50 dark:bg-basil-900/40")}>
                  <Icon className="h-5 w-5" />
                </span>
                {label}
              </>
            )}
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

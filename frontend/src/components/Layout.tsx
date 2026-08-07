import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { authEnabled } from "../lib/supabase";

export default function Layout() {
  const { user, signOut } = useAuth();

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-4">
          <Link to="/" className="flex items-center gap-2">
            <span className="text-xl font-bold tracking-tight text-brand-500">FlowVector</span>
            <span className="hidden text-sm text-slate-400 sm:inline">Cash-flow intelligence</span>
          </Link>
          <div className="flex items-center gap-1">
            <nav className="flex gap-1">
              <NavLink
                to="/"
                end
                className={({ isActive }) =>
                  `rounded-lg px-4 py-2 text-sm font-medium transition ${
                    isActive ? "bg-brand-600 text-white" : "text-slate-300 hover:bg-slate-800"
                  }`
                }
              >
                Dashboard
              </NavLink>
              <NavLink
                to="/upload"
                className={({ isActive }) =>
                  `rounded-lg px-4 py-2 text-sm font-medium transition ${
                    isActive ? "bg-brand-600 text-white" : "text-slate-300 hover:bg-slate-800"
                  }`
                }
              >
                Upload
              </NavLink>
              <NavLink
                to="/history"
                className={({ isActive }) =>
                  `rounded-lg px-4 py-2 text-sm font-medium transition ${
                    isActive ? "bg-brand-600 text-white" : "text-slate-300 hover:bg-slate-800"
                  }`
                }
              >
                History
              </NavLink>
            </nav>
            {authEnabled && user && (
              <button
                onClick={() => signOut()}
                className="ml-2 rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-slate-800 hover:text-slate-200"
              >
                Sign out
              </button>
            )}
          </div>
        </div>
        {!authEnabled && (
          <div className="border-t border-slate-800 bg-slate-900/50 px-6 py-2 text-center text-xs text-slate-500">
            Dev mode — auth disabled. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to enable.
          </div>
        )}
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        <Outlet />
      </main>
    </div>
  );
}

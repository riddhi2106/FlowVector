import { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { useProject } from "../context/ProjectContext";
import { authEnabled } from "../lib/supabase";

export default function Layout() {
  const { user, signOut } = useAuth();
  const { projects, activeProject, setActiveProjectId, createNewProject, loading } = useProject();
  const [showNewProject, setShowNewProject] = useState(false);
  const [newProjectName, setNewProjectName] = useState("");
  const [creating, setCreating] = useState(false);

  async function handleCreateProject(e: React.FormEvent) {
    e.preventDefault();
    if (!newProjectName.trim()) return;
    setCreating(true);
    try {
      await createNewProject(newProjectName.trim());
      setNewProjectName("");
      setShowNewProject(false);
    } finally {
      setCreating(false);
    }
  }

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-6 py-4">
          <Link to="/app" className="flex flex-col leading-tight">
            <span className="text-xl font-bold tracking-tight text-brand-500">FlowVector</span>
            <span className="text-xs text-slate-400">Cash-flow clarity</span>
          </Link>

          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2">
              <label htmlFor="project-select" className="sr-only">
                Active project
              </label>
              <select
                id="project-select"
                value={activeProject?.project_id ?? ""}
                onChange={(e) => setActiveProjectId(e.target.value)}
                disabled={loading || !projects.length}
                className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-200 focus:border-brand-500 focus:outline-none"
              >
                {projects.map((p) => (
                  <option key={p.project_id} value={p.project_id}>
                    {p.name}
                  </option>
                ))}
              </select>
              <button
                type="button"
                onClick={() => setShowNewProject((v) => !v)}
                className="rounded-lg border border-slate-700 px-3 py-2 text-sm text-slate-300 hover:bg-slate-800"
              >
                + Project
              </button>
            </div>

            <nav className="flex gap-1">
              <NavLink
                to="/app"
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
                to="/app/cashflow"
                className={({ isActive }) =>
                  `rounded-lg px-4 py-2 text-sm font-medium transition ${
                    isActive ? "bg-brand-600 text-white" : "text-slate-300 hover:bg-slate-800"
                  }`
                }
              >
                Cash Flow
              </NavLink>
              <NavLink
                to="/app/extract"
                className={({ isActive }) =>
                  `rounded-lg px-4 py-2 text-sm font-medium transition ${
                    isActive ? "bg-brand-600 text-white" : "text-slate-300 hover:bg-slate-800"
                  }`
                }
              >
                Extract
              </NavLink>
              <NavLink
                to="/app/history"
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
                className="rounded-lg px-3 py-2 text-sm text-slate-400 hover:bg-slate-800 hover:text-slate-200"
              >
                Sign out
              </button>
            )}
          </div>
        </div>

        {showNewProject && (
          <div className="border-t border-slate-800 bg-slate-900/50 px-6 py-3">
            <form onSubmit={handleCreateProject} className="mx-auto flex max-w-6xl gap-2">
              <input
                type="text"
                placeholder="New project / business name"
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-4 py-2 text-sm focus:border-brand-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={creating}
                className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50"
              >
                Create
              </button>
            </form>
          </div>
        )}

        {!authEnabled && (
          <div className="border-t border-slate-800 bg-slate-900/50 px-6 py-2 text-center text-xs text-slate-500">
            Dev mode — auth disabled. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY to enable.
          </div>
        )}
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">
        {!loading && activeProject && (
          <p className="mb-6 text-sm text-slate-500">
            Viewing: <span className="font-medium text-slate-300">{activeProject.name}</span>
          </p>
        )}
        <Outlet />
      </main>
    </div>
  );
}

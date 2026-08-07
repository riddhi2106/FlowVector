import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  createProject,
  fetchProjects,
  type ProjectSummary,
} from "../api/client";
import { useAuth } from "./AuthContext";

const STORAGE_KEY = "flowvector_active_project_id";

interface ProjectContextValue {
  projects: ProjectSummary[];
  activeProject: ProjectSummary | null;
  loading: boolean;
  setActiveProjectId: (id: string) => void;
  refreshProjects: () => Promise<ProjectSummary[]>;
  createNewProject: (name: string) => Promise<ProjectSummary>;
}

const ProjectContext = createContext<ProjectContextValue | null>(null);

export function ProjectProvider({ children }: { children: ReactNode }) {
  const { user, loading: authLoading } = useAuth();
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [activeProjectId, setActiveProjectIdState] = useState<string | null>(
    () => localStorage.getItem(STORAGE_KEY),
  );
  const [loading, setLoading] = useState(true);

  const refreshProjects = useCallback(async () => {
    const list = await fetchProjects();
    setProjects(list);
    const stored = localStorage.getItem(STORAGE_KEY);
    if (stored && list.some((p) => p.project_id === stored)) {
      setActiveProjectIdState(stored);
    } else if (list.length) {
      setActiveProjectIdState(list[0].project_id);
      localStorage.setItem(STORAGE_KEY, list[0].project_id);
    }
    return list;
  }, []);

  useEffect(() => {
    if (authLoading) return;
    if (!user) {
      setProjects([]);
      setLoading(false);
      return;
    }
    refreshProjects()
      .catch(() => setProjects([]))
      .finally(() => setLoading(false));
  }, [authLoading, user, refreshProjects]);

  function setActiveProjectId(id: string) {
    setActiveProjectIdState(id);
    localStorage.setItem(STORAGE_KEY, id);
  }

  async function createNewProject(name: string) {
    const project = await createProject(name);
    await refreshProjects();
    setActiveProjectId(project.project_id);
    return project;
  }

  const activeProject = projects.find((p) => p.project_id === activeProjectId) ?? null;

  return (
    <ProjectContext.Provider
      value={{
        projects,
        activeProject,
        loading,
        setActiveProjectId,
        refreshProjects,
        createNewProject,
      }}
    >
      {children}
    </ProjectContext.Provider>
  );
}

export function useProject() {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error("useProject must be used within ProjectProvider");
  return ctx;
}

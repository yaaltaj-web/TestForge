import React from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { ClipboardList, FlaskConical, FolderKanban, LogOut, UserCircle2 } from "lucide-react";
import { useAuth } from "../auth/AuthStore";

export const Navbar: React.FC = () => {
  const { user, logout, loading } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const isPathActive = (path: string) =>
    location.pathname === path || location.pathname.startsWith(`${path}/`);

  const navLinkClass = (path: string) =>
    `inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
      isPathActive(path)
        ? "bg-indigo-500/15 text-indigo-300 border border-indigo-500/30"
        : "text-slate-300 hover:text-white hover:bg-slate-800/70"
    }`;

  return (
    <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur sticky top-0 z-30">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
        <div className="flex items-center gap-6">
          <Link to="/projects" className="flex items-center gap-2.5 text-white font-semibold">
            <span className="h-8 w-8 rounded-lg bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
              <FlaskConical className="h-4 w-4" />
            </span>
            <span className="tracking-tight text-base">TestForge</span>
          </Link>

          <nav className="flex items-center gap-2">
            <Link to="/projects" className={navLinkClass("/projects")}>
              <FolderKanban className="h-4 w-4" />
              Projects
            </Link>
            <Link to="/suites" className={navLinkClass("/suites")}>
              <ClipboardList className="h-4 w-4" />
              Test Suites
            </Link>
            <Link to="/profile" className={navLinkClass("/profile")}>
              <UserCircle2 className="h-4 w-4" />
              Profile
            </Link>
          </nav>
        </div>

        <div className="flex items-center gap-3">
          {user && (
            <div className="hidden sm:flex flex-col items-end text-right">
              <span className="text-sm font-medium text-slate-100 leading-tight">
                {user.name}
              </span>
              <span className="text-xs text-slate-400 leading-tight">{user.email}</span>
            </div>
          )}
          <button
            type="button"
            onClick={handleLogout}
            disabled={loading}
            className="inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-sm font-medium text-slate-200 bg-slate-800 hover:bg-slate-700 border border-slate-700 transition-colors disabled:opacity-50"
          >
            <LogOut className="h-4 w-4" />
            Sign Out
          </button>
        </div>
      </div>
    </header>
  );
};

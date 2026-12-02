import React from "react";
import { Link } from "react-router-dom";
import { ClipboardList, FolderKanban, ShieldCheck, UserCircle2 } from "lucide-react";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../auth/AuthStore";

export const ProjectsPlaceholderPage: React.FC = () => {
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Navbar />
      <main className="max-w-4xl mx-auto px-4 sm:px-6 py-12">
        <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-8">
          <div className="flex items-center gap-3 mb-4">
            <div className="h-10 w-10 rounded-xl bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
              <FolderKanban className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">
                Welcome, {user?.name ?? "Developer"}
              </h1>
              <p className="text-sm text-slate-400">
                Authenticated workspace ready for Feature F2 (Java Project Upload).
              </p>
            </div>
          </div>

          <div className="mt-6 rounded-xl bg-slate-950 border border-slate-800 p-4 flex items-start gap-3 text-sm text-slate-300">
            <ShieldCheck className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
            <div>
              <p className="font-medium text-slate-200">Session active (30-minute inactivity policy)</p>
              <p className="text-slate-400 mt-1">
                Project upload, compilation verification, and test generation will be added in subsequent steps.
              </p>
            </div>
          </div>

          <div className="mt-6 flex flex-wrap items-center gap-3">
            <Link
              to="/suites"
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-sm font-medium text-white transition-colors"
            >
              <ClipboardList className="h-4 w-4" />
              Manage Test Suites
            </Link>
            <Link
              to="/profile"
              className="inline-flex items-center gap-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 px-4 py-2 text-sm font-medium text-white transition-colors"
            >
              <UserCircle2 className="h-4 w-4" />
              Manage Profile &amp; Password
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
};

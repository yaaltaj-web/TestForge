import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertCircle,
  ClipboardList,
  FolderPlus,
  Pencil,
  Search,
  Tag,
  Trash2,
} from "lucide-react";
import { Navbar } from "../components/Navbar";
import { SuiteFormModal } from "../components/SuiteFormModal";
import { SuitesApi } from "../suites/SuitesApi";
import type { TestSuite, TestSuiteCreatePayload } from "../suites/types";

const suitesApi = new SuitesApi();

export const SuitesPage: React.FC = () => {
  const [suites, setSuites] = useState<TestSuite[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingSuite, setEditingSuite] = useState<TestSuite | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const fetchSuites = useCallback(async (query?: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await suitesApi.listSuites(query);
      setSuites(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load test suites");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void fetchSuites(searchQuery);
  }, [fetchSuites, searchQuery]);

  const openCreateModal = () => {
    setEditingSuite(null);
    setModalError(null);
    setModalOpen(true);
  };

  const openEditModal = (suite: TestSuite) => {
    setEditingSuite(suite);
    setModalError(null);
    setModalOpen(true);
  };

  const handleSaveSuite = async (payload: TestSuiteCreatePayload) => {
    setSubmitting(true);
    setModalError(null);
    try {
      if (editingSuite) {
        await suitesApi.updateSuite(editingSuite.id, payload);
      } else {
        await suitesApi.createSuite(payload);
      }
      setModalOpen(false);
      await fetchSuites(searchQuery);
    } catch (err) {
      setModalError(err instanceof Error ? err.message : "Failed to save test suite");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDeleteSuite = async (suiteId: number) => {
    setError(null);
    try {
      await suitesApi.deleteSuite(suiteId);
      setConfirmDeleteId(null);
      setSuites((prev) => prev.filter((item) => item.id !== suiteId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete test suite");
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Navbar />
      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-white">Test Suites</h1>
            <p className="text-sm text-slate-400 mt-1">
              Organize your test suites and manage structured test cases.
            </p>
          </div>
          <button
            type="button"
            onClick={openCreateModal}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2.5 text-sm font-medium text-white transition-colors"
          >
            <FolderPlus className="h-4 w-4" />
            New Test Suite
          </button>
        </div>

        <div className="relative max-w-md">
          <Search className="h-4 w-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="search"
            aria-label="Search test suites"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Search suites by title or description..."
            className="w-full rounded-xl bg-slate-900 border border-slate-800 pl-10 pr-4 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
          />
        </div>

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-3 text-sm text-rose-200"
          >
            <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="py-16 flex items-center justify-center text-slate-400 text-sm gap-3">
            <span className="h-5 w-5 rounded-full border-2 border-indigo-400 border-t-transparent animate-spin" />
            Loading test suites...
          </div>
        ) : suites.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/50 p-12 text-center">
            <ClipboardList className="h-10 w-10 text-slate-600 mx-auto mb-3" />
            <h2 className="text-base font-semibold text-white">
              {searchQuery.trim() ? "No matching test suites" : "No test suites yet"}
            </h2>
            <p className="text-sm text-slate-400 mt-1 max-w-md mx-auto">
              {searchQuery.trim()
                ? "Try adjusting your search query or create a new suite."
                : "Create your first test suite to start organizing test cases, steps, and expected results."}
            </p>
            {!searchQuery.trim() && (
              <button
                type="button"
                onClick={openCreateModal}
                className="mt-5 inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-sm font-medium text-white transition-colors"
              >
                <FolderPlus className="h-4 w-4" />
                Create Test Suite
              </button>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {suites.map((suite) => (
              <article
                key={suite.id}
                className="bg-slate-900/90 border border-slate-800 hover:border-slate-700 rounded-2xl p-5 flex flex-col justify-between gap-4 transition-colors"
              >
                <div>
                  <div className="flex items-start justify-between gap-3">
                    <Link
                      to={`/suites/${suite.id}`}
                      className="text-lg font-semibold text-white hover:text-indigo-300 transition-colors"
                    >
                      {suite.title}
                    </Link>
                    <span className="shrink-0 rounded-lg bg-slate-800 border border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-300">
                      {suite.test_case_count}{" "}
                      {suite.test_case_count === 1 ? "case" : "cases"}
                    </span>
                  </div>

                  {suite.description && (
                    <p className="text-sm text-slate-400 mt-2 line-clamp-2">
                      {suite.description}
                    </p>
                  )}

                  {suite.tags.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5 mt-3">
                      {suite.tags.map((tag) => (
                        <span
                          key={tag}
                          className="inline-flex items-center gap-1 rounded-md bg-indigo-500/10 border border-indigo-500/20 px-2 py-0.5 text-xs text-indigo-300"
                        >
                          <Tag className="h-3 w-3" />
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}
                </div>

                <div className="pt-3 border-t border-slate-800/80 flex items-center justify-between gap-2">
                  <Link
                    to={`/suites/${suite.id}`}
                    className="text-sm font-medium text-indigo-400 hover:text-indigo-300"
                  >
                    Open suite &rarr;
                  </Link>

                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => openEditModal(suite)}
                      aria-label={`Edit ${suite.title}`}
                      className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-300 bg-slate-800 hover:bg-slate-700 border border-slate-700 transition-colors"
                    >
                      <Pencil className="h-3.5 w-3.5" />
                      Edit
                    </button>

                    {confirmDeleteId === suite.id ? (
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => void handleDeleteSuite(suite.id)}
                          className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-white bg-rose-600 hover:bg-rose-500 transition-colors"
                        >
                          Confirm
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded-lg px-2 py-1.5 text-xs font-medium text-slate-300 bg-slate-800 hover:bg-slate-700 transition-colors"
                        >
                          Cancel
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteId(suite.id)}
                        aria-label={`Delete ${suite.title}`}
                        className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-medium text-rose-300 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/20 transition-colors"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </button>
                    )}
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </main>

      <SuiteFormModal
        open={modalOpen}
        initialSuite={editingSuite}
        submitting={submitting}
        error={modalError}
        onClose={() => setModalOpen(false)}
        onSubmit={handleSaveSuite}
      />
    </div>
  );
};

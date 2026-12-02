import React, { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  ArrowLeft,
  ClipboardCheck,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Tag,
  Trash2,
} from "lucide-react";
import { Navbar } from "../components/Navbar";
import { SuiteFormModal } from "../components/SuiteFormModal";
import { TestCaseFormModal } from "../components/TestCaseFormModal";
import { SuitesApi } from "../suites/SuitesApi";
import type {
  SortOrder,
  TestCase,
  TestCaseCreatePayload,
  TestCaseSortBy,
  TestPriority,
  TestStatus,
  TestSuite,
  TestSuiteCreatePayload,
} from "../suites/types";

const suitesApi = new SuitesApi();

const STATUS_STYLES: Record<TestStatus, string> = {
  draft: "bg-slate-800 text-slate-300 border-slate-700",
  ready: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  passed: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  failed: "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

const PRIORITY_STYLES: Record<TestPriority, string> = {
  low: "bg-slate-800 text-slate-300 border-slate-700",
  medium: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  high: "bg-rose-500/15 text-rose-300 border-rose-500/30",
};

export const SuiteDetailPage: React.FC = () => {
  const { suiteId } = useParams<{ suiteId: string }>();
  const numericSuiteId = Number(suiteId);
  const navigate = useNavigate();

  const [suite, setSuite] = useState<TestSuite | null>(null);
  const [testCases, setTestCases] = useState<TestCase[]>([]);
  const [loadingSuite, setLoadingSuite] = useState(true);
  const [loadingCases, setLoadingCases] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Filter & sort state (FR-F2.3)
  const [searchQuery, setSearchQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<TestStatus | "">("");
  const [priorityFilter, setPriorityFilter] = useState<TestPriority | "">("");
  const [sortBy, setSortBy] = useState<TestCaseSortBy>("created_at");
  const [sortOrder, setSortOrder] = useState<SortOrder>("desc");

  // Suite edit modal
  const [suiteModalOpen, setSuiteModalOpen] = useState(false);
  const [suiteSubmitting, setSuiteSubmitting] = useState(false);
  const [suiteModalError, setSuiteModalError] = useState<string | null>(null);
  const [confirmDeleteSuite, setConfirmDeleteSuite] = useState(false);

  // Test case create/edit modal
  const [caseModalOpen, setCaseModalOpen] = useState(false);
  const [editingCase, setEditingCase] = useState<TestCase | null>(null);
  const [caseSubmitting, setCaseSubmitting] = useState(false);
  const [caseModalError, setCaseModalError] = useState<string | null>(null);
  const [confirmDeleteCaseId, setConfirmDeleteCaseId] = useState<number | null>(null);

  const loadSuite = useCallback(async () => {
    if (!Number.isFinite(numericSuiteId) || numericSuiteId <= 0) {
      setError("Invalid test suite ID");
      setLoadingSuite(false);
      return;
    }
    setLoadingSuite(true);
    setError(null);
    try {
      const detail = await suitesApi.getSuite(numericSuiteId);
      setSuite(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load test suite");
    } finally {
      setLoadingSuite(false);
    }
  }, [numericSuiteId]);

  const loadTestCases = useCallback(async () => {
    if (!Number.isFinite(numericSuiteId) || numericSuiteId <= 0) {
      setLoadingCases(false);
      return;
    }
    setLoadingCases(true);
    try {
      const cases = await suitesApi.listTestCases(numericSuiteId, {
        status: statusFilter || undefined,
        priority: priorityFilter || undefined,
        q: searchQuery || undefined,
        sort_by: sortBy,
        sort_order: sortOrder,
      });
      setTestCases(cases);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load test cases");
    } finally {
      setLoadingCases(false);
    }
  }, [numericSuiteId, statusFilter, priorityFilter, searchQuery, sortBy, sortOrder]);

  useEffect(() => {
    void loadSuite();
  }, [loadSuite]);

  useEffect(() => {
    void loadTestCases();
  }, [loadTestCases]);

  const handleUpdateSuite = async (payload: TestSuiteCreatePayload) => {
    if (!suite) return;
    setSuiteSubmitting(true);
    setSuiteModalError(null);
    try {
      const updated = await suitesApi.updateSuite(suite.id, payload);
      setSuite(updated);
      setSuiteModalOpen(false);
    } catch (err) {
      setSuiteModalError(err instanceof Error ? err.message : "Failed to update suite");
    } finally {
      setSuiteSubmitting(false);
    }
  };

  const handleDeleteSuite = async () => {
    if (!suite) return;
    try {
      await suitesApi.deleteSuite(suite.id);
      navigate("/suites", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete suite");
    }
  };

  const handleSaveCase = async (payload: TestCaseCreatePayload) => {
    if (!suite) return;
    setCaseSubmitting(true);
    setCaseModalError(null);
    try {
      if (editingCase) {
        await suitesApi.updateTestCase(editingCase.id, payload);
      } else {
        await suitesApi.createTestCase(suite.id, payload);
      }
      setCaseModalOpen(false);
      await loadTestCases();
    } catch (err) {
      setCaseModalError(err instanceof Error ? err.message : "Failed to save test case");
    } finally {
      setCaseSubmitting(false);
    }
  };

  const handleQuickPatch = async (
    testCase: TestCase,
    patch: { status?: TestStatus; priority?: TestPriority },
  ) => {
    setError(null);
    try {
      const updated = await suitesApi.updateTestCase(testCase.id, patch);
      setTestCases((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update test case");
    }
  };

  const handleDeleteCase = async (caseId: number) => {
    setError(null);
    try {
      await suitesApi.deleteTestCase(caseId);
      setConfirmDeleteCaseId(null);
      setTestCases((prev) => prev.filter((item) => item.id !== caseId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete test case");
    }
  };

  const resetFilters = () => {
    setSearchQuery("");
    setStatusFilter("");
    setPriorityFilter("");
    setSortBy("created_at");
    setSortOrder("desc");
  };

  const hasActiveFilters = Boolean(searchQuery.trim() || statusFilter || priorityFilter);

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Navbar />
      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        <div>
          <Link
            to="/suites"
            className="inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-white transition-colors"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Test Suites
          </Link>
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

        {loadingSuite ? (
          <div className="py-12 flex items-center justify-center text-slate-400 text-sm gap-3">
            <span className="h-5 w-5 rounded-full border-2 border-indigo-400 border-t-transparent animate-spin" />
            Loading test suite...
          </div>
        ) : !suite ? null : (
          <>
            <section className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6">
              <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
                <div>
                  <h1 className="text-2xl font-bold text-white">{suite.title}</h1>
                  {suite.description && (
                    <p className="text-sm text-slate-400 mt-2 max-w-3xl">{suite.description}</p>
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

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => {
                      setSuiteModalError(null);
                      setSuiteModalOpen(true);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-medium text-slate-200 bg-slate-800 hover:bg-slate-700 border border-slate-700 transition-colors"
                  >
                    <Pencil className="h-4 w-4" />
                    Edit Suite
                  </button>

                  {confirmDeleteSuite ? (
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => void handleDeleteSuite()}
                        className="rounded-xl px-3 py-2 text-sm font-medium text-white bg-rose-600 hover:bg-rose-500 transition-colors"
                      >
                        Confirm Delete
                      </button>
                      <button
                        type="button"
                        onClick={() => setConfirmDeleteSuite(false)}
                        className="rounded-xl px-3 py-2 text-sm font-medium text-slate-300 bg-slate-800 hover:bg-slate-700 transition-colors"
                      >
                        Cancel
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteSuite(true)}
                      className="inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-sm font-medium text-rose-300 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/20 transition-colors"
                    >
                      <Trash2 className="h-4 w-4" />
                      Delete Suite
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => {
                      setEditingCase(null);
                      setCaseModalError(null);
                      setCaseModalOpen(true);
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-sm font-medium text-white transition-colors"
                  >
                    <Plus className="h-4 w-4" />
                    Add Test Case
                  </button>
                </div>
              </div>
            </section>

            {/* Filter & Search Bar (FR-F2.3) */}
            <section className="bg-slate-900/70 border border-slate-800 rounded-2xl p-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
                <div className="relative lg:col-span-2">
                  <Search className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="search"
                    aria-label="Search test cases"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search title, steps, expected result..."
                    className="w-full rounded-xl bg-slate-950 border border-slate-800 pl-9 pr-3 py-2 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  />
                </div>

                <select
                  aria-label="Filter by status"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value as TestStatus | "")}
                  className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="">All statuses</option>
                  <option value="draft">Draft</option>
                  <option value="ready">Ready</option>
                  <option value="passed">Passed</option>
                  <option value="failed">Failed</option>
                </select>

                <select
                  aria-label="Filter by priority"
                  value={priorityFilter}
                  onChange={(e) => setPriorityFilter(e.target.value as TestPriority | "")}
                  className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="">All priorities</option>
                  <option value="high">High</option>
                  <option value="medium">Medium</option>
                  <option value="low">Low</option>
                </select>

                <select
                  aria-label="Sort test cases by"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as TestCaseSortBy)}
                  className="rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                >
                  <option value="created_at">Sort: Created</option>
                  <option value="updated_at">Sort: Updated</option>
                  <option value="priority">Sort: Priority</option>
                  <option value="status">Sort: Status</option>
                  <option value="title">Sort: Title</option>
                </select>

                <div className="flex items-center gap-2">
                  <select
                    aria-label="Sort order"
                    value={sortOrder}
                    onChange={(e) => setSortOrder(e.target.value as SortOrder)}
                    className="flex-1 rounded-xl bg-slate-950 border border-slate-800 px-3 py-2 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
                  >
                    <option value="desc">Desc</option>
                    <option value="asc">Asc</option>
                  </select>

                  {hasActiveFilters && (
                    <button
                      type="button"
                      onClick={resetFilters}
                      aria-label="Reset filters"
                      className="p-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 text-slate-300 transition-colors"
                    >
                      <RotateCcw className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
            </section>

            {loadingCases ? (
              <div className="py-12 flex items-center justify-center text-slate-400 text-sm gap-3">
                <span className="h-5 w-5 rounded-full border-2 border-indigo-400 border-t-transparent animate-spin" />
                Loading test cases...
              </div>
            ) : testCases.length === 0 ? (
              <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/50 p-10 text-center">
                <ClipboardCheck className="h-9 w-9 text-slate-600 mx-auto mb-3" />
                <h2 className="text-base font-semibold text-white">
                  {hasActiveFilters ? "No test cases match these filters" : "No test cases yet"}
                </h2>
                <p className="text-sm text-slate-400 mt-1">
                  {hasActiveFilters
                    ? "Clear your filters or search query to view all test cases in this suite."
                    : "Add a test case with steps, expected result, priority, and status."}
                </p>
                {hasActiveFilters ? (
                  <button
                    type="button"
                    onClick={resetFilters}
                    className="mt-4 inline-flex items-center gap-2 rounded-xl bg-slate-800 hover:bg-slate-700 border border-slate-700 px-4 py-2 text-sm font-medium text-white transition-colors"
                  >
                    Reset Filters
                  </button>
                ) : (
                  <button
                    type="button"
                    onClick={() => {
                      setEditingCase(null);
                      setCaseModalError(null);
                      setCaseModalOpen(true);
                    }}
                    className="mt-4 inline-flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 px-4 py-2 text-sm font-medium text-white transition-colors"
                  >
                    <Plus className="h-4 w-4" />
                    Add Test Case
                  </button>
                )}
              </div>
            ) : (
              <div className="space-y-3">
                {testCases.map((tc) => (
                  <article
                    key={tc.id}
                    className="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 space-y-4"
                  >
                    <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
                      <div className="flex items-center gap-3 flex-wrap">
                        <h3 className="text-base font-semibold text-white">{tc.title}</h3>
                        <span
                          className={`rounded-md border px-2 py-0.5 text-xs font-medium uppercase ${STATUS_STYLES[tc.status]}`}
                        >
                          {tc.status}
                        </span>
                        <span
                          className={`rounded-md border px-2 py-0.5 text-xs font-medium uppercase ${PRIORITY_STYLES[tc.priority]}`}
                        >
                          {tc.priority}
                        </span>
                      </div>

                      <div className="flex flex-wrap items-center gap-2">
                        <select
                          aria-label={`Quick status for ${tc.title}`}
                          value={tc.status}
                          onChange={(e) =>
                            void handleQuickPatch(tc, { status: e.target.value as TestStatus })
                          }
                          className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        >
                          <option value="draft">Draft</option>
                          <option value="ready">Ready</option>
                          <option value="passed">Passed</option>
                          <option value="failed">Failed</option>
                        </select>

                        <select
                          aria-label={`Quick priority for ${tc.title}`}
                          value={tc.priority}
                          onChange={(e) =>
                            void handleQuickPatch(tc, { priority: e.target.value as TestPriority })
                          }
                          className="rounded-lg bg-slate-950 border border-slate-700 px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none focus:ring-2 focus:ring-indigo-500"
                        >
                          <option value="low">Low</option>
                          <option value="medium">Medium</option>
                          <option value="high">High</option>
                        </select>

                        <button
                          type="button"
                          onClick={() => {
                            setEditingCase(tc);
                            setCaseModalError(null);
                            setCaseModalOpen(true);
                          }}
                          aria-label={`Edit ${tc.title}`}
                          className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-slate-300 bg-slate-800 hover:bg-slate-700 border border-slate-700 transition-colors"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                          Edit
                        </button>

                        {confirmDeleteCaseId === tc.id ? (
                          <div className="flex items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => void handleDeleteCase(tc.id)}
                              className="rounded-lg px-2.5 py-1.5 text-xs font-medium text-white bg-rose-600 hover:bg-rose-500 transition-colors"
                            >
                              Confirm
                            </button>
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteCaseId(null)}
                              className="rounded-lg px-2 py-1.5 text-xs font-medium text-slate-300 bg-slate-800 hover:bg-slate-700 transition-colors"
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteCaseId(tc.id)}
                            aria-label={`Delete ${tc.title}`}
                            className="inline-flex items-center gap-1 rounded-lg px-2.5 py-1.5 text-xs font-medium text-rose-300 bg-rose-500/10 hover:bg-rose-500/20 border border-rose-500/20 transition-colors"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Delete
                          </button>
                        )}
                      </div>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-3 border-t border-slate-800/80 text-sm">
                      <div>
                        <p className="text-xs font-medium uppercase tracking-wider text-slate-400 mb-1">
                          Steps
                        </p>
                        <pre className="whitespace-pre-wrap font-mono text-xs text-slate-200 bg-slate-950 border border-slate-800 rounded-xl p-3">
                          {tc.steps}
                        </pre>
                      </div>
                      <div>
                        <p className="text-xs font-medium uppercase tracking-wider text-slate-400 mb-1">
                          Expected Result
                        </p>
                        <div className="text-xs text-slate-200 bg-slate-950 border border-slate-800 rounded-xl p-3 whitespace-pre-wrap">
                          {tc.expected_result}
                        </div>
                      </div>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </>
        )}
      </main>

      <SuiteFormModal
        open={suiteModalOpen}
        initialSuite={suite}
        submitting={suiteSubmitting}
        error={suiteModalError}
        onClose={() => setSuiteModalOpen(false)}
        onSubmit={handleUpdateSuite}
      />

      <TestCaseFormModal
        open={caseModalOpen}
        initialCase={editingCase}
        submitting={caseSubmitting}
        error={caseModalError}
        onClose={() => setCaseModalOpen(false)}
        onSubmit={handleSaveCase}
      />
    </div>
  );
};

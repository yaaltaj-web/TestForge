import React, { useEffect, useState } from "react";
import { AlertCircle, X } from "lucide-react";
import type {
  TestCase,
  TestCaseCreatePayload,
  TestPriority,
  TestStatus,
} from "../suites/types";

interface TestCaseFormModalProps {
  open: boolean;
  initialCase?: TestCase | null;
  submitting: boolean;
  error: string | null;
  onClose: () => void;
  onSubmit: (payload: TestCaseCreatePayload) => Promise<void>;
}

export const TestCaseFormModal: React.FC<TestCaseFormModalProps> = ({
  open,
  initialCase,
  submitting,
  error,
  onClose,
  onSubmit,
}) => {
  const [title, setTitle] = useState("");
  const [steps, setSteps] = useState("");
  const [expectedResult, setExpectedResult] = useState("");
  const [priority, setPriority] = useState<TestPriority>("medium");
  const [status, setStatus] = useState<TestStatus>("draft");
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setTitle(initialCase?.title ?? "");
    setSteps(initialCase?.steps ?? "");
    setExpectedResult(initialCase?.expected_result ?? "");
    setPriority(initialCase?.priority ?? "medium");
    setStatus(initialCase?.status ?? "draft");
    setValidationError(null);
  }, [open, initialCase]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    const trimmedTitle = title.trim();
    const trimmedSteps = steps.trim();
    const trimmedExpected = expectedResult.trim();

    if (trimmedTitle.length < 2) {
      setValidationError("Title must be at least 2 characters long");
      return;
    }
    if (!trimmedSteps) {
      setValidationError("Test steps are required");
      return;
    }
    if (!trimmedExpected) {
      setValidationError("Expected result is required");
      return;
    }

    await onSubmit({
      title: trimmedTitle,
      steps: trimmedSteps,
      expected_result: trimmedExpected,
      priority,
      status,
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 backdrop-blur-sm px-4 py-6 overflow-y-auto"
      role="dialog"
      aria-modal="true"
      aria-labelledby="case-modal-title"
    >
      <div className="w-full max-w-xl rounded-2xl bg-slate-900 border border-slate-800 shadow-2xl p-6">
        <div className="flex items-center justify-between mb-5">
          <h2 id="case-modal-title" className="text-lg font-semibold text-white">
            {initialCase ? "Edit Test Case" : "Add Test Case"}
          </h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {(validationError || error) && (
          <div
            role="alert"
            className="mb-4 flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2.5 text-sm text-rose-200"
          >
            <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
            <span>{validationError ?? error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} noValidate className="space-y-4">
          <div>
            <label htmlFor="case-title" className="block text-sm font-medium text-slate-200 mb-1.5">
              Title
            </label>
            <input
              id="case-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Reject login with expired JWT"
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label
                htmlFor="case-priority"
                className="block text-sm font-medium text-slate-200 mb-1.5"
              >
                Priority
              </label>
              <select
                id="case-priority"
                value={priority}
                onChange={(e) => setPriority(e.target.value as TestPriority)}
                className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
              </select>
            </div>

            <div>
              <label htmlFor="case-status" className="block text-sm font-medium text-slate-200 mb-1.5">
                Status
              </label>
              <select
                id="case-status"
                value={status}
                onChange={(e) => setStatus(e.target.value as TestStatus)}
                className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
              >
                <option value="draft">Draft</option>
                <option value="ready">Ready</option>
                <option value="passed">Passed</option>
                <option value="failed">Failed</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="case-steps" className="block text-sm font-medium text-slate-200 mb-1.5">
              Steps
            </label>
            <textarea
              id="case-steps"
              rows={4}
              value={steps}
              onChange={(e) => setSteps(e.target.value)}
              placeholder={"1. Navigate to /login\n2. Submit valid credentials"}
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 font-mono"
            />
          </div>

          <div>
            <label
              htmlFor="case-expected"
              className="block text-sm font-medium text-slate-200 mb-1.5"
            >
              Expected result
            </label>
            <textarea
              id="case-expected"
              rows={3}
              value={expectedResult}
              onChange={(e) => setExpectedResult(e.target.value)}
              placeholder="User receives 200 OK and is redirected to dashboard."
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div className="flex items-center justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl px-4 py-2 text-sm font-medium text-slate-300 bg-slate-800 hover:bg-slate-700 border border-slate-700 transition-colors"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl px-4 py-2 text-sm font-medium text-white bg-indigo-600 hover:bg-indigo-500 transition-colors disabled:opacity-50"
            >
              {submitting ? "Saving..." : initialCase ? "Save Changes" : "Create Test Case"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

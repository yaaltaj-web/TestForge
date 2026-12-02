import React, { useEffect, useState } from "react";
import { AlertCircle, X } from "lucide-react";
import type { TestSuite, TestSuiteCreatePayload } from "../suites/types";

interface SuiteFormModalProps {
  open: boolean;
  initialSuite?: TestSuite | null;
  submitting: boolean;
  error: string | null;
  onClose: () => void;
  onSubmit: (payload: TestSuiteCreatePayload) => Promise<void>;
}

export const SuiteFormModal: React.FC<SuiteFormModalProps> = ({
  open,
  initialSuite,
  submitting,
  error,
  onClose,
  onSubmit,
}) => {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [tagsInput, setTagsInput] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  useEffect(() => {
    if (!open) return;
    setTitle(initialSuite?.title ?? "");
    setDescription(initialSuite?.description ?? "");
    setTagsInput(initialSuite?.tags.join(", ") ?? "");
    setValidationError(null);
  }, [open, initialSuite]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setValidationError(null);

    const trimmedTitle = title.trim();
    if (trimmedTitle.length < 2) {
      setValidationError("Title must be at least 2 characters long");
      return;
    }

    const parsedTags = tagsInput
      .split(",")
      .map((tag) => tag.trim())
      .filter(Boolean);

    await onSubmit({
      title: trimmedTitle,
      description: description.trim() ? description.trim() : null,
      tags: parsedTags,
    });
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 backdrop-blur-sm px-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="suite-modal-title"
    >
      <div className="w-full max-w-lg rounded-2xl bg-slate-900 border border-slate-800 shadow-2xl p-6">
        <div className="flex items-center justify-between mb-5">
          <h2 id="suite-modal-title" className="text-lg font-semibold text-white">
            {initialSuite ? "Edit Test Suite" : "Create Test Suite"}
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
            <label htmlFor="suite-title" className="block text-sm font-medium text-slate-200 mb-1.5">
              Suite title
            </label>
            <input
              id="suite-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Authentication & Session Flows"
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label
              htmlFor="suite-description"
              className="block text-sm font-medium text-slate-200 mb-1.5"
            >
              Description <span className="text-slate-500 font-normal">(optional)</span>
            </label>
            <textarea
              id="suite-description"
              rows={3}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Scope and objectives of this test suite..."
              className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
          </div>

          <div>
            <label htmlFor="suite-tags" className="block text-sm font-medium text-slate-200 mb-1.5">
              Tags <span className="text-slate-500 font-normal">(comma-separated, optional)</span>
            </label>
            <input
              id="suite-tags"
              type="text"
              value={tagsInput}
              onChange={(e) => setTagsInput(e.target.value)}
              placeholder="smoke, auth, regression"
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
              {submitting ? "Saving..." : initialSuite ? "Save Changes" : "Create Suite"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

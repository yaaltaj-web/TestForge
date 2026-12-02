import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertCircle, FlaskConical, Lock, Mail, Sparkles } from "lucide-react";
import { useAuth } from "../auth/AuthStore";
import { validateEmail } from "../auth/validation";

const DEV_LOGIN_ENABLED = import.meta.env.VITE_ENABLE_DEV_LOGIN !== "false";
const DEV_DEFAULT_EMAIL = import.meta.env.VITE_DEV_DEFAULT_EMAIL || "y@gmail.com";
const DEV_DEFAULT_PASSWORD = import.meta.env.VITE_DEV_DEFAULT_PASSWORD || "Abc@1234";

export const LoginPage: React.FC = () => {
  const { login, loading, error, sessionExpired, clearError, clearSessionExpired } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});

  const validateForm = (): boolean => {
    const errors: { email?: string; password?: string } = {};
    const emailErr = validateEmail(email);
    if (emailErr) errors.email = emailErr;
    if (!password) errors.password = "Password is required";
    setFieldErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    clearError();
    clearSessionExpired();
    if (!validateForm()) return;

    try {
      await login(email.trim(), password);
      navigate("/projects", { replace: true });
    } catch {
      // Error state is populated via AuthStore
    }
  };

  const handleFillDefaultCredentials = () => {
    clearError();
    clearSessionExpired();
    setFieldErrors({});
    setEmail(DEV_DEFAULT_EMAIL);
    setPassword(DEV_DEFAULT_PASSWORD);
  };

  return (
    <div className="min-h-screen flex items-center justify-center px-4 py-12 bg-gradient-to-b from-slate-950 via-slate-950 to-slate-900">
      <div className="w-full max-w-md">
        <div className="flex items-center justify-center gap-2.5 mb-8">
          <div className="h-10 w-10 rounded-xl bg-indigo-600/20 border border-indigo-500/40 flex items-center justify-center text-indigo-400">
            <FlaskConical className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white tracking-tight">TestForge</h1>
            <p className="text-xs text-slate-400">Automated JUnit 5 Test Platform</p>
          </div>
        </div>

        <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6 sm:p-8 shadow-xl">
          <div className="mb-6">
            <h2 className="text-lg font-semibold text-white">Sign in to your account</h2>
            <p className="text-sm text-slate-400 mt-1">
              Enter your email and password to continue.
            </p>
          </div>

          {(error || sessionExpired) && (
            <div
              role="alert"
              className="mb-5 flex items-start gap-2.5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-3 text-sm text-rose-200"
            >
              <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
              <span>{error ?? "Your session has expired. Please sign in again."}</span>
            </div>
          )}

          <form onSubmit={handleSubmit} noValidate className="space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-sm font-medium text-slate-200 mb-1.5">
                Email address
              </label>
              <div className="relative">
                <Mail className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="login-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 pl-10 pr-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                />
              </div>
              {fieldErrors.email && (
                <p className="mt-1.5 text-xs text-rose-400">{fieldErrors.email}</p>
              )}
            </div>

            <div>
              <label htmlFor="login-password" className="block text-sm font-medium text-slate-200 mb-1.5">
                Password
              </label>
              <div className="relative">
                <Lock className="h-4 w-4 text-slate-500 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  id="login-password"
                  type="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter your password"
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 pl-10 pr-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                />
              </div>
              {fieldErrors.password && (
                <p className="mt-1.5 text-xs text-rose-400">{fieldErrors.password}</p>
              )}
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full mt-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium py-2.5 text-sm transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {loading ? "Signing in..." : "Sign In"}
            </button>
          </form>

          {DEV_LOGIN_ENABLED && (
            <div className="mt-5 rounded-xl border border-amber-500/25 bg-amber-500/5 p-3.5">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wider text-amber-300">
                    Local / Dev Mode
                  </p>
                  <p className="text-xs text-slate-400 mt-0.5">
                    Default credentials: <span className="text-slate-200 font-mono">{DEV_DEFAULT_EMAIL}</span>
                  </p>
                </div>
                <button
                  type="button"
                  onClick={handleFillDefaultCredentials}
                  className="inline-flex items-center gap-1.5 shrink-0 rounded-lg bg-amber-500/15 hover:bg-amber-500/25 border border-amber-500/30 px-3 py-1.5 text-xs font-medium text-amber-200 transition-colors"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  Fill Default Credentials
                </button>
              </div>
            </div>
          )}

          <p className="mt-6 text-center text-sm text-slate-400">
            Don&apos;t have an account?{" "}
            <Link
              to="/register"
              replace
              onClick={() => {
                clearError();
                clearSessionExpired();
              }}
              className="text-indigo-400 hover:text-indigo-300 font-medium"
            >
              Create one
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
};

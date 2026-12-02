import React, { useEffect, useState } from "react";
import { AlertCircle, CheckCircle2, KeyRound, ShieldCheck, UserCheck } from "lucide-react";
import { Navbar } from "../components/Navbar";
import { useAuth } from "../auth/AuthStore";
import { validateName, validatePasswordRules } from "../auth/validation";

export const ProfilePage: React.FC = () => {
  const { user, updateProfile, changePassword, loading } = useAuth();

  const [name, setName] = useState(user?.name ?? "");
  const [profileError, setProfileError] = useState<string | null>(null);
  const [profileSuccess, setProfileSuccess] = useState<string | null>(null);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [pwError, setPwError] = useState<string | null>(null);
  const [pwSuccess, setPwSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (user?.name) {
      setName(user.name);
    }
  }, [user?.name]);

  const handleProfileSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setProfileError(null);
    setProfileSuccess(null);

    const err = validateName(name);
    if (err) {
      setProfileError(err);
      return;
    }

    try {
      await updateProfile(name.trim());
      setProfileSuccess("Profile updated successfully.");
    } catch (caught) {
      setProfileError(caught instanceof Error ? caught.message : "Failed to update profile");
    }
  };

  const handlePasswordSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwError(null);
    setPwSuccess(null);

    if (!currentPassword) {
      setPwError("Current password is required");
      return;
    }
    const rulesErr = validatePasswordRules(newPassword);
    if (rulesErr) {
      setPwError(rulesErr);
      return;
    }
    if (newPassword !== confirmPassword) {
      setPwError("New passwords do not match");
      return;
    }
    if (newPassword === currentPassword) {
      setPwError("New password must differ from the current password");
      return;
    }

    try {
      await changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      setConfirmPassword("");
      setPwSuccess("Password changed successfully.");
    } catch (caught) {
      setPwError(caught instanceof Error ? caught.message : "Failed to update password");
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <Navbar />
      <main className="max-w-4xl mx-auto px-4 sm:px-6 py-10 space-y-8">
        <div>
          <h1 className="text-2xl font-bold text-white">Account &amp; Security</h1>
          <p className="text-sm text-slate-400 mt-1">
            Manage your profile information and update your password.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {/* Profile Details Card */}
          <section className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6">
            <div className="flex items-center gap-2.5 mb-5">
              <UserCheck className="h-5 w-5 text-indigo-400" />
              <h2 className="text-base font-semibold text-white">Profile Details</h2>
            </div>

            {profileError && (
              <div
                role="alert"
                className="mb-4 flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2.5 text-sm text-rose-200"
              >
                <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
                <span>{profileError}</span>
              </div>
            )}
            {profileSuccess && (
              <div
                role="status"
                className="mb-4 flex items-start gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2.5 text-sm text-emerald-200"
              >
                <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                <span>{profileSuccess}</span>
              </div>
            )}

            <form onSubmit={handleProfileSubmit} noValidate className="space-y-4">
              <div>
                <label htmlFor="profile-email" className="block text-sm font-medium text-slate-300 mb-1.5">
                  Email
                </label>
                <input
                  id="profile-email"
                  type="email"
                  value={user?.email ?? ""}
                  disabled
                  className="w-full rounded-xl bg-slate-950/60 border border-slate-800 px-3.5 py-2.5 text-sm text-slate-400 cursor-not-allowed"
                />
              </div>

              <div>
                <label htmlFor="profile-role" className="block text-sm font-medium text-slate-300 mb-1.5">
                  Role
                </label>
                <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-800 border border-slate-700 text-xs font-medium text-slate-300 uppercase tracking-wider">
                  <ShieldCheck className="h-3.5 w-3.5 text-indigo-400" />
                  {user?.role ?? "user"}
                </div>
              </div>

              <div>
                <label htmlFor="profile-name" className="block text-sm font-medium text-slate-200 mb-1.5">
                  Full name
                </label>
                <input
                  id="profile-name"
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium px-4 py-2.5 text-sm transition-colors disabled:opacity-50"
              >
                Save Profile
              </button>
            </form>
          </section>

          {/* Change Password Card */}
          <section className="bg-slate-900/90 border border-slate-800 rounded-2xl p-6">
            <div className="flex items-center gap-2.5 mb-5">
              <KeyRound className="h-5 w-5 text-indigo-400" />
              <h2 className="text-base font-semibold text-white">Change Password</h2>
            </div>

            {pwError && (
              <div
                role="alert"
                className="mb-4 flex items-start gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2.5 text-sm text-rose-200"
              >
                <AlertCircle className="h-4 w-4 text-rose-400 shrink-0 mt-0.5" />
                <span>{pwError}</span>
              </div>
            )}
            {pwSuccess && (
              <div
                role="status"
                className="mb-4 flex items-start gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3 py-2.5 text-sm text-emerald-200"
              >
                <CheckCircle2 className="h-4 w-4 text-emerald-400 shrink-0 mt-0.5" />
                <span>{pwSuccess}</span>
              </div>
            )}

            <form onSubmit={handlePasswordSubmit} noValidate className="space-y-4">
              <div>
                <label htmlFor="current-password" className="block text-sm font-medium text-slate-200 mb-1.5">
                  Current password
                </label>
                <input
                  id="current-password"
                  type="password"
                  autoComplete="current-password"
                  value={currentPassword}
                  onChange={(e) => setCurrentPassword(e.target.value)}
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                />
              </div>

              <div>
                <label htmlFor="new-password" className="block text-sm font-medium text-slate-200 mb-1.5">
                  New password
                </label>
                <input
                  id="new-password"
                  type="password"
                  autoComplete="new-password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  placeholder="Min 8 chars, upper, lower, digit, symbol"
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                />
              </div>

              <div>
                <label htmlFor="confirm-new-password" className="block text-sm font-medium text-slate-200 mb-1.5">
                  Confirm new password
                </label>
                <input
                  id="confirm-new-password"
                  type="password"
                  autoComplete="new-password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="w-full rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-white focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white font-medium px-4 py-2.5 text-sm transition-colors disabled:opacity-50"
              >
                Update Password
              </button>
            </form>
          </section>
        </div>
      </main>
    </div>
  );
};

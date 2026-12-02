import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthStore";
import { GuestRoute } from "./components/GuestRoute";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { LoginPage } from "./pages/LoginPage";
import { ProfilePage } from "./pages/ProfilePage";
import { ProjectsPlaceholderPage } from "./pages/ProjectsPlaceholderPage";
import { RegisterPage } from "./pages/RegisterPage";
import { SuiteDetailPage } from "./pages/SuiteDetailPage";
import { SuitesPage } from "./pages/SuitesPage";

export const AppRoutes: React.FC = () => (
  <Routes>
    <Route element={<GuestRoute />}>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
    </Route>

    <Route element={<ProtectedRoute />}>
      <Route path="/projects" element={<ProjectsPlaceholderPage />} />
      <Route path="/suites" element={<SuitesPage />} />
      <Route path="/suites/:suiteId" element={<SuiteDetailPage />} />
      <Route path="/profile" element={<ProfilePage />} />
    </Route>

    <Route path="*" element={<Navigate to="/projects" replace />} />
  </Routes>
);

export const App: React.FC = () => {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
};

export default App;

import React, { createContext, useContext, useEffect, useState } from "react";
import { ApiClient, ApiException } from "../api/ApiClient";
import { AuthApi } from "./AuthApi";
import { AppUser } from "../models/AppUser";

const TOKEN_STORAGE_KEY = "testforge.auth.token";
export const INACTIVITY_TIMEOUT_MS = 30 * 60 * 1000;

export interface AuthStateSnapshot {
  token: string | null;
  user: AppUser | null;
  loading: boolean;
  initializing: boolean;
  error: string | null;
  sessionExpired: boolean;
  isAuthenticated: boolean;
}

export type AuthListener = (snapshot: AuthStateSnapshot) => void;

export class AuthStore {
  private token: string | null = null;
  private user: AppUser | null = null;
  private loading = false;
  private initializing = true;
  private error: string | null = null;
  private sessionExpired = false;
  private listeners = new Set<AuthListener>();
  private inactivityTimer: ReturnType<typeof setTimeout> | null = null;

  private readonly apiClient: ApiClient;
  private readonly authApi: AuthApi;

  constructor(
    apiClient: ApiClient = ApiClient.getInstance(),
    authApi: AuthApi = new AuthApi(apiClient),
  ) {
    this.apiClient = apiClient;
    this.authApi = authApi;

    this.apiClient.setUnauthorizedHandler(() => {
      this.handleSessionExpired();
    });
    this.apiClient.setTokenRefreshedHandler((newToken) => {
      this.persistToken(newToken);
      this.resetInactivityTimer();
      this.notifyListeners();
    });
  }

  getSnapshot(): AuthStateSnapshot {
    return {
      token: this.token,
      user: this.user,
      loading: this.loading,
      initializing: this.initializing,
      error: this.error,
      sessionExpired: this.sessionExpired,
      isAuthenticated: Boolean(this.token && this.user),
    };
  }

  subscribe(listener: AuthListener): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  clearError(): void {
    if (this.error !== null) {
      this.error = null;
      this.notifyListeners();
    }
  }

  clearSessionExpired(): void {
    if (this.sessionExpired) {
      this.sessionExpired = false;
      this.notifyListeners();
    }
  }

  async bootstrap(): Promise<void> {
    const savedToken = this.readStoredToken();
    if (!savedToken) {
      this.initializing = false;
      this.notifyListeners();
      return;
    }

    this.apiClient.setToken(savedToken);
    this.token = savedToken;
    try {
      const user = await this.authApi.me();
      this.user = user;
      this.error = null;
      this.sessionExpired = false;
      this.resetInactivityTimer();
    } catch {
      this.clearAuth();
    } finally {
      this.initializing = false;
      this.notifyListeners();
    }
  }

  async register(name: string, email: string, password: string): Promise<void> {
    this.loading = true;
    this.error = null;
    this.sessionExpired = false;
    this.notifyListeners();

    try {
      const result = await this.authApi.register(name, email, password);
      this.persistToken(result.token);
      this.user = result.user;
      this.resetInactivityTimer();
    } catch (err) {
      this.error = this.toErrorMessage(err);
      throw err;
    } finally {
      this.loading = false;
      this.notifyListeners();
    }
  }

  async login(email: string, password: string): Promise<void> {
    this.loading = true;
    this.error = null;
    this.sessionExpired = false;
    this.notifyListeners();

    try {
      const result = await this.authApi.login(email, password);
      this.persistToken(result.token);
      this.user = result.user;
      this.resetInactivityTimer();
    } catch (err) {
      this.error = this.toErrorMessage(err);
      throw err;
    } finally {
      this.loading = false;
      this.notifyListeners();
    }
  }

  async logout(): Promise<void> {
    const hadToken = Boolean(this.token);
    this.loading = true;
    this.notifyListeners();

    try {
      if (hadToken) {
        await this.authApi.logout().catch(() => undefined);
      }
    } finally {
      this.clearAuth();
      this.sessionExpired = false;
      this.loading = false;
      this.notifyListeners();
    }
  }

  async updateProfile(name: string): Promise<AppUser> {
    this.loading = true;
    this.error = null;
    this.notifyListeners();

    try {
      const updated = await this.authApi.updateProfile(name);
      this.user = updated;
      this.resetInactivityTimer();
      return updated;
    } catch (err) {
      if (!this.sessionExpired) {
        this.error = this.toErrorMessage(err);
      }
      throw err;
    } finally {
      this.loading = false;
      this.notifyListeners();
    }
  }

  async changePassword(currentPassword: string, newPassword: string): Promise<void> {
    this.loading = true;
    this.error = null;
    this.notifyListeners();

    try {
      await this.authApi.changePassword(currentPassword, newPassword);
      this.resetInactivityTimer();
    } catch (err) {
      if (!this.sessionExpired) {
        this.error = this.toErrorMessage(err);
      }
      throw err;
    } finally {
      this.loading = false;
      this.notifyListeners();
    }
  }

  handleSessionExpired(): void {
    this.clearAuth();
    this.sessionExpired = true;
    this.error = "Your session expired after 30 minutes of inactivity. Please sign in again.";
    this.notifyListeners();
  }

  private persistToken(token: string): void {
    this.token = token;
    this.apiClient.setToken(token);
    try {
      sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
    } catch {
      // Ignore storage access failures in restricted environments
    }
  }

  private readStoredToken(): string | null {
    try {
      return sessionStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  }

  private clearAuth(): void {
    if (this.inactivityTimer !== null) {
      clearTimeout(this.inactivityTimer);
      this.inactivityTimer = null;
    }
    this.token = null;
    this.user = null;
    this.apiClient.setToken(null);
    try {
      sessionStorage.removeItem(TOKEN_STORAGE_KEY);
    } catch {
      // Ignore storage access failures
    }
  }

  private resetInactivityTimer(): void {
    if (this.inactivityTimer !== null) {
      clearTimeout(this.inactivityTimer);
    }
    if (!this.token) return;
    this.inactivityTimer = setTimeout(() => {
      this.handleSessionExpired();
    }, INACTIVITY_TIMEOUT_MS);
  }

  private toErrorMessage(err: unknown): string {
    if (err instanceof ApiException) {
      return err.message;
    }
    if (err instanceof Error) {
      return err.message;
    }
    return "An unexpected error occurred";
  }

  protected notifyListeners(): void {
    const snapshot = this.getSnapshot();
    this.listeners.forEach((listener) => listener(snapshot));
  }
}

interface AuthContextValue extends AuthStateSnapshot {
  store: AuthStore;
  register: (name: string, email: string, password: string) => Promise<void>;
  login: (email: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  updateProfile: (name: string) => Promise<AppUser>;
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>;
  clearError: () => void;
  clearSessionExpired: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{
  children: React.ReactNode;
  store?: AuthStore;
}> = ({ children, store: customStore }) => {
  const [store] = useState(() => customStore ?? new AuthStore());
  const [snapshot, setSnapshot] = useState<AuthStateSnapshot>(() => store.getSnapshot());

  useEffect(() => {
    const unsubscribe = store.subscribe(setSnapshot);
    void store.bootstrap();
    return unsubscribe;
  }, [store]);

  const value: AuthContextValue = {
    ...snapshot,
    store,
    register: (name, email, password) => store.register(name, email, password),
    login: (email, password) => store.login(email, password),
    logout: () => store.logout(),
    updateProfile: (name) => store.updateProfile(name),
    changePassword: (current, next) => store.changePassword(current, next),
    clearError: () => store.clearError(),
    clearSessionExpired: () => store.clearSessionExpired(),
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside an AuthProvider");
  }
  return ctx;
}

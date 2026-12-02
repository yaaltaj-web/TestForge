export class ApiException extends Error {
  readonly status: number;
  readonly details?: unknown;

  constructor(status: number, message: string, details?: unknown) {
    super(message);
    this.name = "ApiException";
    this.status = status;
    this.details = details;
  }
}

export class ApiClient {
  private static instance: ApiClient | null = null;
  private token: string | null = null;
  private baseUrl: string;
  private onUnauthorized: (() => void) | null = null;
  private onTokenRefreshed: ((token: string) => void) | null = null;

  private constructor() {
    const envBase = import.meta.env.VITE_API_BASE_URL;
    this.baseUrl = (envBase ?? "").replace(/\/+$/, "");

    if (
      import.meta.env.VITE_REQUIRE_HTTPS === "true" &&
      this.baseUrl &&
      !this.baseUrl.startsWith("https://")
    ) {
      throw new Error("API base URL must use HTTPS when VITE_REQUIRE_HTTPS=true");
    }
  }

  static getInstance(): ApiClient {
    if (!ApiClient.instance) {
      ApiClient.instance = new ApiClient();
    }
    return ApiClient.instance;
  }

  setToken(token: string | null): void {
    this.token = token;
  }

  getToken(): string | null {
    return this.token;
  }

  setUnauthorizedHandler(handler: (() => void) | null): void {
    this.onUnauthorized = handler;
  }

  setTokenRefreshedHandler(handler: ((token: string) => void) | null): void {
    this.onTokenRefreshed = handler;
  }

  async get<T>(
    path: string,
    query?: Record<string, string | number | boolean | undefined>,
  ): Promise<T> {
    const queryString = this.buildQuery(query);
    return this.request<T>("GET", `${path}${queryString}`);
  }

  async post<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>("POST", path, body);
  }

  async put<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>("PUT", path, body);
  }

  async patch<T>(path: string, body?: unknown): Promise<T> {
    return this.request<T>("PATCH", path, body);
  }

  async postMultipart<T>(
    path: string,
    fields: Record<string, string>,
    files: Array<{ name: string; file: File }>,
  ): Promise<T> {
    const formData = new FormData();
    Object.entries(fields).forEach(([k, v]) => formData.append(k, v));
    files.forEach(({ name, file }) => formData.append(name, file));
    return this.request<T>("POST", path, formData, true);
  }

  async delete<T>(path: string): Promise<T> {
    return this.request<T>("DELETE", path);
  }

  private buildQuery(
    query?: Record<string, string | number | boolean | undefined>,
  ): string {
    if (!query) return "";
    const params = new URLSearchParams();
    Object.entries(query).forEach(([k, v]) => {
      if (v !== undefined) params.set(k, String(v));
    });
    const encoded = params.toString();
    return encoded ? `?${encoded}` : "";
  }

  private async request<T>(
    method: string,
    path: string,
    body?: unknown,
    isMultipart = false,
  ): Promise<T> {
    const headers: Record<string, string> = {};
    if (!isMultipart && body !== undefined) {
      headers["Content-Type"] = "application/json";
    }

    const hadToken = Boolean(this.token);
    if (this.token) {
      headers["Authorization"] = `Bearer ${this.token}`;
    }

    const response = await fetch(`${this.baseUrl}${path}`, {
      method,
      headers,
      body:
        body === undefined
          ? undefined
          : isMultipart
            ? (body as FormData)
            : JSON.stringify(body),
    });

    const refreshed = response.headers.get("X-Access-Token");
    if (refreshed && refreshed !== this.token) {
      this.token = refreshed;
      this.onTokenRefreshed?.(refreshed);
    }

    const contentType = response.headers.get("content-type") ?? "";
    const isJson = contentType.includes("application/json");
    const payload = isJson ? await response.json().catch(() => null) : null;

    if (!response.ok) {
      const message = this.extractErrorMessage(payload, response.status);
      if (
        response.status === 401 &&
        hadToken &&
        !path.startsWith("/auth/login") &&
        !path.startsWith("/auth/register")
      ) {
        this.onUnauthorized?.();
      }
      throw new ApiException(response.status, message, payload);
    }

    return payload as T;
  }

  private extractErrorMessage(payload: unknown, status: number): string {
    if (payload && typeof payload === "object") {
      const record = payload as Record<string, unknown>;
      if (typeof record.detail === "string") {
        return record.detail;
      }
      if (Array.isArray(record.detail) && record.detail.length > 0) {
        const first = record.detail[0] as Record<string, unknown>;
        if (typeof first?.msg === "string") {
          return first.msg.replace(/^Value error,\s*/i, "");
        }
      }
      if (typeof record.message === "string") {
        return record.message;
      }
    }
    return `Request failed with status ${status}`;
  }
}

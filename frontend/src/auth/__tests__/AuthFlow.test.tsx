import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { ApiClient } from "../../api/ApiClient";
import { AuthProvider, AuthStore } from "../AuthStore";
import { AppRoutes } from "../../App";

function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "Content-Type": "application/json",
      ...headers,
    },
  });
}

function renderApp(initialPath = "/login", store?: AuthStore) {
  const authStore = store ?? new AuthStore(ApiClient.getInstance());
  return render(
    <AuthProvider store={authStore}>
      <MemoryRouter initialEntries={[initialPath]}>
        <AppRoutes />
      </MemoryRouter>
    </AuthProvider>,
  );
}

describe("Feature F1 Frontend Authentication Flows", () => {
  beforeEach(() => {
    sessionStorage.clear();
    ApiClient.getInstance().setToken(null);
    vi.restoreAllMocks();
  });

  it("shows inline validation errors on invalid login form (FR-2)", async () => {
    const user = userEvent.setup();
    renderApp("/login");

    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/email is required/i)).toBeInTheDocument();
    expect(screen.getByText(/password is required/i)).toBeInTheDocument();
  });

  it("logs in successfully and navigates to /projects (FR-2)", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      jsonResponse({
        user: { id: 1, name: "Alice Tester", email: "alice@example.com", role: "user" },
        token: "jwt-token-123",
        token_type: "bearer",
      }),
    );

    const user = userEvent.setup();
    renderApp("/login");

    await user.type(screen.getByLabelText(/email address/i), "alice@example.com");
    await user.type(screen.getByLabelText(/password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByText(/welcome, alice tester/i)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/auth/login"),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("fills default local/dev credentials and signs in (y@gmail.com / Abc@1234)", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      jsonResponse({
        user: { id: 1, name: "Local Developer", email: "y@gmail.com", role: "user" },
        token: "dev-jwt-token",
        token_type: "bearer",
      }),
    );

    const user = userEvent.setup();
    renderApp("/login");

    await user.click(screen.getByRole("button", { name: /fill default credentials/i }));

    expect(screen.getByLabelText(/email address/i)).toHaveValue("y@gmail.com");
    expect(screen.getByLabelText(/password/i)).toHaveValue("Abc@1234");

    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText(/welcome, local developer/i)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/auth/login"),
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ email: "y@gmail.com", password: "Abc@1234" }),
      }),
    );
  });

  it("switches from register screen to login screen without submitting (FR-2)", async () => {
    const user = userEvent.setup();
    renderApp("/register");

    expect(screen.getByRole("heading", { name: /create your account/i })).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: /sign in/i }));
    expect(await screen.findByRole("heading", { name: /sign in to your account/i })).toBeInTheDocument();
  });

  it("displays 409 conflict error when registering duplicate email (FR-1)", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      jsonResponse({ detail: "Email already in use" }, 409),
    );

    const user = userEvent.setup();
    renderApp("/register");

    await user.type(screen.getByLabelText(/full name/i), "Alice Tester");
    await user.type(screen.getByLabelText(/email address/i), "alice@example.com");
    await user.type(screen.getByLabelText(/^password$/i), "Password123!");
    await user.type(screen.getByLabelText(/confirm password/i), "Password123!");
    await user.click(screen.getByRole("button", { name: /sign up/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Email already in use");
  });

  it("updates profile name and changes password on ProfilePage (FR-3)", async () => {
    sessionStorage.setItem("testforge.auth.token", "valid-jwt");
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        jsonResponse({ id: 1, name: "Alice", email: "alice@example.com", role: "user" }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ id: 1, name: "Alice Updated", email: "alice@example.com", role: "user" }),
      )
      .mockResolvedValueOnce(jsonResponse({ message: "Password updated successfully" }));

    const user = userEvent.setup();
    renderApp("/profile");

    const nameInput = await screen.findByLabelText(/full name/i);
    await user.clear(nameInput);
    await user.type(nameInput, "Alice Updated");
    await user.click(screen.getByRole("button", { name: /save profile/i }));

    expect(await screen.findByText(/profile updated successfully/i)).toBeInTheDocument();

    await user.type(screen.getByLabelText(/current password/i), "Password123!");
    await user.type(screen.getByLabelText(/^new password$/i), "NewPassword456@");
    await user.type(screen.getByLabelText(/confirm new password/i), "NewPassword456@");
    await user.click(screen.getByRole("button", { name: /update password/i }));

    expect(await screen.findByText(/password changed successfully/i)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("clears auth state and redirects to /login on 401 session expiry (NFR-2)", async () => {
    sessionStorage.setItem("testforge.auth.token", "expired-jwt");
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        jsonResponse({ id: 1, name: "Alice", email: "alice@example.com", role: "user" }),
      )
      .mockResolvedValueOnce(
        jsonResponse({ detail: "Session expired or invalid. Please sign in again." }, 401),
      );

    const user = userEvent.setup();
    renderApp("/profile");

    const nameInput = await screen.findByLabelText(/full name/i);
    await user.clear(nameInput);
    await user.type(nameInput, "Alice Expired");
    await user.click(screen.getByRole("button", { name: /save profile/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /sign in to your account/i })).toBeInTheDocument();
    });
    expect(screen.getByRole("alert")).toHaveTextContent(/30 minutes of inactivity/i);
    expect(sessionStorage.getItem("testforge.auth.token")).toBeNull();
  });
});

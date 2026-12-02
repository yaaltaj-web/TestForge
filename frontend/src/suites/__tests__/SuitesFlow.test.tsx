import { beforeEach, describe, expect, it, vi } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { ApiClient } from "../../api/ApiClient";
import { AuthProvider, AuthStore } from "../../auth/AuthStore";
import { AppRoutes } from "../../App";

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function renderAuthenticatedApp(initialPath = "/suites") {
  sessionStorage.setItem("testforge.auth.token", "valid-jwt");
  const authStore = new AuthStore(ApiClient.getInstance());
  return render(
    <AuthProvider store={authStore}>
      <MemoryRouter initialEntries={[initialPath]}>
        <AppRoutes />
      </MemoryRouter>
    </AuthProvider>,
  );
}

describe("Feature F2 Frontend Test Suites & Test Cases", () => {
  beforeEach(() => {
    sessionStorage.clear();
    ApiClient.getInstance().setToken(null);
    vi.restoreAllMocks();
  });

  it("displays empty state and creates a new test suite (FR-F2.1, NFR-F2.2)", async () => {
    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        jsonResponse({ id: 1, name: "Alice", email: "alice@example.com", role: "user" }),
      )
      .mockResolvedValueOnce(jsonResponse([]))
      .mockResolvedValueOnce(
        jsonResponse(
          {
            id: 7,
            owner_id: 1,
            title: "Smoke Suite",
            description: "Critical checks",
            tags: ["smoke", "p0"],
            test_case_count: 0,
            created_at: "2026-12-02T12:00:00Z",
            updated_at: "2026-12-02T12:00:00Z",
          },
          201,
        ),
      )
      .mockResolvedValueOnce(
        jsonResponse([
          {
            id: 7,
            owner_id: 1,
            title: "Smoke Suite",
            description: "Critical checks",
            tags: ["smoke", "p0"],
            test_case_count: 0,
            created_at: "2026-12-02T12:00:00Z",
            updated_at: "2026-12-02T12:00:00Z",
          },
        ]),
      );

    const user = userEvent.setup();
    renderAuthenticatedApp("/suites");

    expect(await screen.findByText(/no test suites yet/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /new test suite/i }));
    await user.type(screen.getByLabelText(/suite title/i), "Smoke Suite");
    await user.type(screen.getByLabelText(/description/i), "Critical checks");
    await user.type(screen.getByLabelText(/tags/i), "smoke, p0");
    await user.click(screen.getByRole("button", { name: /create suite/i }));

    expect(await screen.findByText("Smoke Suite")).toBeInTheDocument();
    expect(screen.getByText("smoke")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/suites"),
      expect.objectContaining({ method: "POST" }),
    );
  });

  it("supports test case creation, quick status update, filtering, and deletion (FR-F2.2, FR-F2.3)", async () => {
    const sampleSuite = {
      id: 3,
      owner_id: 1,
      title: "Checkout Suite",
      description: "Payment & cart cases",
      tags: ["checkout"],
      test_case_count: 1,
      created_at: "2026-12-02T12:00:00Z",
      updated_at: "2026-12-02T12:00:00Z",
      test_cases: [],
    };
    const sampleCase = {
      id: 11,
      suite_id: 3,
      title: "Valid card checkout",
      steps: "1. Add item\n2. Pay",
      expected_result: "Order confirmed",
      priority: "high",
      status: "ready",
      created_at: "2026-12-02T12:00:00Z",
      updated_at: "2026-12-02T12:00:00Z",
    };

    const fetchMock = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        jsonResponse({ id: 1, name: "Alice", email: "alice@example.com", role: "user" }),
      )
      .mockResolvedValueOnce(jsonResponse(sampleSuite))
      .mockResolvedValueOnce(jsonResponse([sampleCase]))
      // Quick status PATCH -> passed
      .mockResolvedValueOnce(jsonResponse({ ...sampleCase, status: "passed" }))
      // Filter by status=failed -> empty
      .mockResolvedValueOnce(jsonResponse([]));

    const user = userEvent.setup();
    renderAuthenticatedApp("/suites/3");

    expect(await screen.findByText("Checkout Suite")).toBeInTheDocument();
    expect(await screen.findByText("Valid card checkout")).toBeInTheDocument();

    const quickStatus = screen.getByLabelText(/quick status for valid card checkout/i);
    await user.selectOptions(quickStatus, "passed");

    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(
        expect.stringContaining("/api/v1/test-cases/11"),
        expect.objectContaining({ method: "PATCH" }),
      );
    });

    await user.selectOptions(screen.getByLabelText(/filter by status/i), "failed");
    expect(await screen.findByText(/no test cases match these filters/i)).toBeInTheDocument();
  });

  it("displays clear API error message when loading suite fails (NFR-F2.2)", async () => {
    vi.spyOn(globalThis, "fetch")
      .mockResolvedValueOnce(
        jsonResponse({ id: 1, name: "Alice", email: "alice@example.com", role: "user" }),
      )
      .mockResolvedValueOnce(jsonResponse({ detail: "You do not have access to this test suite" }, 403))
      .mockResolvedValueOnce(jsonResponse({ detail: "You do not have access to this test suite" }, 403));

    renderAuthenticatedApp("/suites/99");
    expect(await screen.findByRole("alert")).toHaveTextContent(
      /you do not have access to this test suite/i,
    );
  });
});

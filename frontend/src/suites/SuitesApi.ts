import { ApiClient } from "../api/ApiClient";
import type {
  TestCase,
  TestCaseCreatePayload,
  TestCaseFilters,
  TestCaseUpdatePayload,
  TestSuite,
  TestSuiteCreatePayload,
  TestSuiteDetail,
  TestSuiteUpdatePayload,
} from "./types";

export class SuitesApi {
  private readonly client: ApiClient;

  constructor(client: ApiClient = ApiClient.getInstance()) {
    this.client = client;
  }

  async listSuites(q?: string): Promise<TestSuite[]> {
    return this.client.get<TestSuite[]>("/api/v1/suites", q ? { q } : undefined);
  }

  async createSuite(payload: TestSuiteCreatePayload): Promise<TestSuite> {
    return this.client.post<TestSuite>("/api/v1/suites", payload);
  }

  async getSuite(suiteId: number): Promise<TestSuiteDetail> {
    return this.client.get<TestSuiteDetail>(`/api/v1/suites/${suiteId}`);
  }

  async updateSuite(suiteId: number, payload: TestSuiteUpdatePayload): Promise<TestSuite> {
    return this.client.put<TestSuite>(`/api/v1/suites/${suiteId}`, payload);
  }

  async deleteSuite(suiteId: number): Promise<void> {
    await this.client.delete(`/api/v1/suites/${suiteId}`);
  }

  async listTestCases(suiteId: number, filters?: TestCaseFilters): Promise<TestCase[]> {
    return this.client.get<TestCase[]>(`/api/v1/suites/${suiteId}/test-cases`, {
      status: filters?.status,
      priority: filters?.priority,
      q: filters?.q?.trim() ? filters.q.trim() : undefined,
      sort_by: filters?.sort_by,
      sort_order: filters?.sort_order,
    });
  }

  async createTestCase(suiteId: number, payload: TestCaseCreatePayload): Promise<TestCase> {
    return this.client.post<TestCase>(`/api/v1/suites/${suiteId}/test-cases`, payload);
  }

  async updateTestCase(caseId: number, payload: TestCaseUpdatePayload): Promise<TestCase> {
    return this.client.patch<TestCase>(`/api/v1/test-cases/${caseId}`, payload);
  }

  async deleteTestCase(caseId: number): Promise<void> {
    await this.client.delete(`/api/v1/test-cases/${caseId}`);
  }
}

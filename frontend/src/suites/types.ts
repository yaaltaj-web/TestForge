export type TestPriority = "low" | "medium" | "high";
export type TestStatus = "draft" | "ready" | "passed" | "failed";
export type TestCaseSortBy = "created_at" | "updated_at" | "title" | "priority" | "status";
export type SortOrder = "asc" | "desc";

export interface TestCase {
  id: number;
  suite_id: number;
  title: string;
  steps: string;
  expected_result: string;
  priority: TestPriority;
  status: TestStatus;
  created_at: string;
  updated_at: string;
}

export interface TestSuite {
  id: number;
  owner_id: number;
  title: string;
  description: string | null;
  tags: string[];
  test_case_count: number;
  created_at: string;
  updated_at: string;
}

export interface TestSuiteDetail extends TestSuite {
  test_cases: TestCase[];
}

export interface TestSuiteCreatePayload {
  title: string;
  description: string | null;
  tags: string[];
}

export interface TestSuiteUpdatePayload {
  title?: string;
  description?: string | null;
  tags?: string[];
}

export interface TestCaseCreatePayload {
  title: string;
  steps: string;
  expected_result: string;
  priority: TestPriority;
  status: TestStatus;
}

export interface TestCaseUpdatePayload {
  title?: string;
  steps?: string;
  expected_result?: string;
  priority?: TestPriority;
  status?: TestStatus;
}

export interface TestCaseFilters {
  status?: TestStatus;
  priority?: TestPriority;
  q?: string;
  sort_by?: TestCaseSortBy;
  sort_order?: SortOrder;
}

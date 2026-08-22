/**
 * ENCOMM Accounting Intelligence — typed TypeScript SDK.
 *
 * Exposes the /api/v1 surface through one dependency-free client (global
 * `fetch`). The UI always talks to the API through this SDK, never by
 * hand-rolling requests in components.
 */

export type ServiceCheckStatus = "ok" | "unavailable";

export interface ServiceCheck {
  status: ServiceCheckStatus;
  latency_ms?: number | null;
  message?: string | null;
  checked_at: string;
}

export type HealthStatus = "ok" | "degraded";

export interface ApiHealthResponse {
  status: HealthStatus;
  version: string;
  checks: Record<string, ServiceCheck>;
}

export interface LivenessResponse {
  status: "ok";
  service: string;
  version: string;
}

export interface EncommClientError {
  /** Stable English token; the Greek UI maps these to user-facing copy. */
  code: string;
  message: string;
}

// ---------------------------------------------------------------------------
// Companies (blueprint §7 / §21)
// ---------------------------------------------------------------------------

export type CompanyStatusValue = "active" | "inactive";
export type RiskLevelValue = "healthy" | "attention" | "high" | "critical";

export interface CompanyListItem {
  id: string;
  external_id: string | null;
  tax_id: string;
  legal_name: string;
  trade_name: string | null;
  legal_form: string | null;
  activity_codes: string[] | null;
  vat_regime: string | null;
  tax_office: string | null;
  status: CompanyStatusValue;
  risk_level: RiskLevelValue;
  risk_score: number;
  audit_readiness_score: number | null;
  created_at: string;
  updated_at: string;
}

export interface CompanyListResponse {
  items: CompanyListItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface CompanyListParams {
  limit?: number;
  offset?: number;
  search?: string;
  status?: CompanyStatusValue;
  risk_level?: RiskLevelValue;
  /** Strict allowlist enforced server-side: legal_name, trade_name, tax_id,
   *  status, risk_score, created_at, updated_at. */
  sort?: string;
  order?: "asc" | "desc";
}

// ---------------------------------------------------------------------------
// Digital Twin & financial summary (blueprint §8 / §21)
// ---------------------------------------------------------------------------

export interface DigitalTwinCompany {
  id: string;
  legal_name: string;
  trade_name: string | null;
  tax_id: string;
  legal_form: string | null;
  status: CompanyStatusValue;
  external_id: string | null;
}

export interface PeriodInfo {
  start: string | null;
  end: string | null;
  label: string;
}

/** Monetary values are serialized as exact strings with two decimals. */
export interface FinancialSummary {
  revenue: string;
  expenses: string;
  returns: string;
  vat_output: string;
  vat_input: string;
  invoice_count: number;
  transaction_count: number;
}

export interface ReconciliationState {
  latest_run_id: string | null;
  run_status?: string | null;
  total_erp_records?: number;
  total_mydata_records?: number;
  rule_pack_version?: string | null;
  counters: Record<string, number>;
}

export interface RiskComponents {
  by_severity: Record<string, number>;
  severity_points: number;
  open_findings: number;
  distinct_categories: string[];
  category_bonus: number;
  score: number;
  level: string;
  bands?: Record<string, number[]>;
}

export interface RiskState {
  score: number;
  level: RiskLevelValue;
  /** Breakdown from the latest RiskEvent; null before the first run. */
  components: RiskComponents | null;
  open_findings_by_severity: Record<string, number>;
  open_findings_total: number;
}

export interface AuditReadiness {
  score: number | null;
  status: string;
  message: string | null;
}

export interface DigitalTwinResponse {
  company: DigitalTwinCompany;
  period: PeriodInfo;
  financial_summary: FinancialSummary;
  reconciliation: ReconciliationState;
  risk: RiskState;
  audit_readiness: AuditReadiness;
  last_reconciliation_at: string | null;
  data_limitations: string[];
}

export interface FinancialSummaryResponse {
  company_id: string;
  period: PeriodInfo;
  financial_summary: FinancialSummary;
}

// ---------------------------------------------------------------------------
// Reconciliation (blueprint §11 / §21)
// ---------------------------------------------------------------------------

export type ReconciliationStatusValue =
  | "matched"
  | "missing_in_mydata"
  | "missing_in_erp"
  | "amount_mismatch"
  | "vat_mismatch"
  | "classification_mismatch"
  | "duplicate_suspected"
  | "manual_review";

export type ReconciliationRunStatusValue = "running" | "completed" | "failed";

export interface ReconcileResponse {
  run_id: string;
  status: ReconciliationRunStatusValue;
  counters: Record<string, number>;
  findings_created: number;
  findings_updated: number;
  risk_score: number;
  risk_level: RiskLevelValue;
  duration: number;
}

export interface ReconciliationRunSummary {
  id: string;
  status: ReconciliationRunStatusValue;
  started_at: string;
  completed_at: string | null;
  rule_pack_version: string;
  total_erp_records: number;
  total_mydata_records: number;
  counters: Record<string, number> | null;
  error_summary: Record<string, unknown> | null;
}

export interface ReconciliationResultItem {
  id: string;
  company_id: string;
  status: ReconciliationStatusValue;
  invoice_id: string | null;
  mydata_record_id: string | null;
  match_method: string | null;
  confidence: number | null;
  amount_difference: number | null;
  vat_difference: number | null;
  evidence: Record<string, unknown> | null;
  created_at: string;
}

export interface ReconciliationListResponse {
  latest_run: ReconciliationRunSummary | null;
  items: ReconciliationResultItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface ReconciliationListParams {
  limit?: number;
  offset?: number;
  status?: ReconciliationStatusValue;
}

// ---------------------------------------------------------------------------
// Findings (blueprint §7 / §21)
// ---------------------------------------------------------------------------

export type FindingSeverityValue = "critical" | "high" | "medium" | "low";
export type FindingStatusValue = "open" | "reviewed" | "resolved";

export interface FindingItem {
  id: string;
  company_id: string;
  rule_code: string;
  rule_version: number;
  type: string;
  severity: FindingSeverityValue;
  title: string;
  description: string;
  /** Real database evidence IDs — never invented by the UI. */
  evidence: Record<string, unknown> | null;
  confidence: number | null;
  status: FindingStatusValue;
  assigned_to: string | null;
  fingerprint: string;
  detected_at: string;
  reviewed_at: string | null;
  resolved_at: string | null;
}

export interface FindingListResponse {
  items: FindingItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface FindingListParams {
  limit?: number;
  offset?: number;
  company_id?: string;
  severity?: FindingSeverityValue;
  status?: FindingStatusValue;
  rule_code?: string;
  /** Strict allowlist enforced server-side: detected_at, severity, title,
   *  created_at. */
  sort?: string;
  order?: "asc" | "desc";
}

// ---------------------------------------------------------------------------
// Evidence drill-down (blueprint §19 / §21)
// ---------------------------------------------------------------------------

export interface InvoiceDetail {
  id: string;
  company_id: string;
  source: string;
  source_external_id: string | null;
  mark: string | null;
  uid: string | null;
  issuer_tax_id: string;
  receiver_tax_id: string;
  invoice_type: string;
  issue_date: string;
  net_amount: number;
  vat_amount: number;
  gross_amount: number;
  currency: string;
  classification_code: string | null;
  status: string | null;
  raw_payload_checksum: string | null;
  created_at: string;
}

export interface MyDataRecordDetail {
  id: string;
  company_id: string;
  source: string;
  source_external_id: string | null;
  mark: string;
  uid: string | null;
  record_type: string;
  issue_date: string;
  issuer_tax_id: string;
  receiver_tax_id: string;
  net_amount: number;
  vat_amount: number;
  gross_amount: number;
  classification: string | null;
  fetched_at: string | null;
  created_at: string;
}

// ---------------------------------------------------------------------------

type RequestOptions = {
  method?: "GET" | "POST";
  body?: unknown;
};

export class EncommClient {
  readonly baseUrl: string;

  constructor(baseUrl: string) {
    this.baseUrl = baseUrl.replace(/\/+$/, "");
  }

  /** GET /health — process liveness (no database dependency). */
  async getLiveness(): Promise<LivenessResponse> {
    return this.request("/health");
  }

  /** GET /api/v1/health — API + PostgreSQL + Redis checks. */
  async getApiHealth(): Promise<ApiHealthResponse> {
    return this.request("/api/v1/health");
  }

  /** GET /api/v1/companies — tenant-scoped portfolio list. */
  async listCompanies(params: CompanyListParams = {}): Promise<CompanyListResponse> {
    const query = new URLSearchParams();
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    if (params.search) query.set("search", params.search);
    if (params.status) query.set("status", params.status);
    if (params.risk_level) query.set("risk_level", params.risk_level);
    if (params.sort) query.set("sort", params.sort);
    if (params.order) query.set("order", params.order);
    const qs = query.toString();
    return this.request(`/api/v1/companies${qs ? `?${qs}` : ""}`);
  }

  /** GET /api/v1/companies/{id} — base company detail (no Digital Twin). */
  async getCompany(id: string): Promise<CompanyListItem> {
    return this.request(`/api/v1/companies/${encodeURIComponent(id)}`);
  }

  /** GET /api/v1/companies/{id}/digital-twin — computed twin. */
  async getDigitalTwin(id: string, period?: string): Promise<DigitalTwinResponse> {
    const qs = period ? `?period=${encodeURIComponent(period)}` : "";
    return this.request(
      `/api/v1/companies/${encodeURIComponent(id)}/digital-twin${qs}`,
    );
  }

  /** GET /api/v1/companies/{id}/financial-summary — financial totals. */
  async getFinancialSummary(
    id: string,
    period?: string,
  ): Promise<FinancialSummaryResponse> {
    const qs = period ? `?period=${encodeURIComponent(period)}` : "";
    return this.request(
      `/api/v1/companies/${encodeURIComponent(id)}/financial-summary${qs}`,
    );
  }

  /** POST /api/v1/companies/{id}/reconcile — run deterministic reconciliation. */
  async reconcileCompany(id: string): Promise<ReconcileResponse> {
    return this.request(`/api/v1/companies/${encodeURIComponent(id)}/reconcile`, {
      method: "POST",
    });
  }

  /** GET /api/v1/companies/{id}/reconciliation — latest run + results. */
  async listReconciliation(
    id: string,
    params: ReconciliationListParams = {},
  ): Promise<ReconciliationListResponse> {
    const query = new URLSearchParams();
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    if (params.status) query.set("status", params.status);
    const qs = query.toString();
    return this.request(
      `/api/v1/companies/${encodeURIComponent(id)}/reconciliation${qs ? `?${qs}` : ""}`,
    );
  }

  /** GET /api/v1/findings — tenant-scoped, filterable findings. */
  async listFindings(params: FindingListParams = {}): Promise<FindingListResponse> {
    const query = new URLSearchParams();
    if (params.limit !== undefined) query.set("limit", String(params.limit));
    if (params.offset !== undefined) query.set("offset", String(params.offset));
    if (params.company_id) query.set("company_id", params.company_id);
    if (params.severity) query.set("severity", params.severity);
    if (params.status) query.set("status", params.status);
    if (params.rule_code) query.set("rule_code", params.rule_code);
    if (params.sort) query.set("sort", params.sort);
    if (params.order) query.set("order", params.order);
    const qs = query.toString();
    return this.request(`/api/v1/findings${qs ? `?${qs}` : ""}`);
  }

  /** GET /api/v1/findings/{id} — one finding with its rule identity. */
  async getFinding(id: string): Promise<FindingItem> {
    return this.request(`/api/v1/findings/${encodeURIComponent(id)}`);
  }

  /** GET /api/v1/invoices/{id} — evidence drill-down for an ERP invoice. */
  async getInvoice(id: string): Promise<InvoiceDetail> {
    return this.request(`/api/v1/invoices/${encodeURIComponent(id)}`);
  }

  /** GET /api/v1/mydata-records/{id} — evidence drill-down for a myDATA row. */
  async getMyDataRecord(id: string): Promise<MyDataRecordDetail> {
    return this.request(`/api/v1/mydata-records/${encodeURIComponent(id)}`);
  }

  private async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const response = await fetch(`${this.baseUrl}${path}`, {
      method: options.method ?? "GET",
      headers: {
        accept: "application/json",
        ...(options.body !== undefined
          ? { "content-type": "application/json" }
          : {}),
      },
      ...(options.body !== undefined
        ? { body: JSON.stringify(options.body) }
        : {}),
    });
    if (response.ok) {
      return (await response.json()) as T;
    }
    let error: EncommClientError | null = null;
    try {
      const payload = (await response.json()) as Record<string, unknown>;
      // FastAPI surfaces user-facing errors as { detail: "…" }.
      error = {
        code: String(payload?.code ?? "api_error"),
        message: String(payload?.detail ?? payload?.message ?? ""),
      };
    } catch {
      error = null;
    }
    throw new Error(
      error?.message || `Η κλήση στο ENCOMM API απέτυχε (HTTP ${response.status})`,
    );
  }
}
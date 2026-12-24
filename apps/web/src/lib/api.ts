import { z } from "zod";
import { getWebEnv } from "./env";

export const healthComponentSchema = z.object({
  name: z.string(),
  status: z.enum(["healthy", "unhealthy"]),
  latency_ms: z.number().nullable().optional(),
  detail: z.string().nullable().optional(),
});

export const healthResponseSchema = z.object({
  status: z.enum(["ok", "degraded", "unavailable"]),
  service: z.string(),
  environment: z.string(),
  components: z.array(healthComponentSchema),
});

export const userResponseSchema = z.object({
  user_id: z.string().uuid(),
  email: z.string().email(),
  display_name: z.string(),
  tenant_id: z.string().uuid(),
  tenant_name: z.string(),
  role: z.enum(["owner", "admin", "analyst", "viewer"]),
});

export const authSessionResponseSchema = z.object({
  user: userResponseSchema,
  access_token: z.string(),
  access_expires_at: z.string(),
  session_expires_at: z.string(),
});

export const errorResponseSchema = z.object({
  error_code: z.string(),
  message: z.string(),
  correlation_id: z.string(),
});

export const supplierSchema = z.object({
  id: z.string(),
  name: z.string(),
  country_code: z.string().nullable(),
  criticality: z.string(),
  substitutability: z.string(),
  data_quality_score: z.union([z.string(), z.number()]),
  is_synthetic: z.boolean(),
  duplicate_of_supplier_id: z.string().nullable(),
});

export const eventSchema = z.object({
  id: z.string(),
  title: z.string(),
  category: z.string(),
  severity: z.string(),
  countries: z.array(z.string()),
  port_codes: z.array(z.string()),
  prompt_injection_suspected: z.boolean(),
  duplicate_count: z.number(),
  review_status: z.string(),
  is_synthetic: z.boolean(),
});

export const evidenceSchema = z.object({
  id: z.string(),
  source_type: z.string(),
  source_ref: z.string(),
  excerpt: z.string(),
  claim_type: z.string(),
  reliability_score: z.union([z.string(), z.number()]),
  conflicts_with_id: z.string().nullable(),
});

export const investigationSchema = z.object({
  id: z.string(),
  event_id: z.string(),
  status: z.string(),
  confidence: z.union([z.string(), z.number()]),
  has_conflicts: z.boolean(),
  summary: z.string(),
  steps_executed: z.number(),
  tokens_used: z.number(),
  evidence: z.array(evidenceSchema),
});

export const scenarioSchema = z.object({
  id: z.string(),
  name: z.string(),
  formula_version: z.string(),
  outputs_snapshot: z.record(z.unknown()),
  missing_inputs: z.array(z.string()),
});

export const recommendationSchema = z.object({
  id: z.string(),
  investigation_id: z.string(),
  title: z.string(),
  action_type: z.string(),
  weighted_score: z.union([z.string(), z.number()]),
  estimated_cost_usd: z.union([z.string(), z.number()]).nullable(),
  time_to_effect_days: z.number(),
  requires_approval: z.boolean(),
  decision_status: z.string(),
  trade_offs: z.array(z.string()),
});

export const actionSchema = z.object({
  id: z.string(),
  action_type: z.string(),
  approval_status: z.string(),
  execution_status: z.string(),
  verification_status: z.string(),
  dry_run: z.boolean(),
  payload_hash: z.string(),
});

export const modelSchema = z.object({
  id: z.string(),
  model_name: z.string(),
  version: z.string(),
  validation_scope: z.string(),
  status: z.string(),
  limitations: z.array(z.string()),
});

export const auditSchema = z.object({
  id: z.string(),
  event_type: z.string(),
  outcome: z.string(),
  correlation_id: z.string(),
  created_at: z.string(),
});

export type HealthResponse = z.infer<typeof healthResponseSchema>;
export type UserResponse = z.infer<typeof userResponseSchema>;
export type AuthSessionResponse = z.infer<typeof authSessionResponseSchema>;
export type SupplierRow = z.infer<typeof supplierSchema>;
export type EventRow = z.infer<typeof eventSchema>;
export type InvestigationRow = z.infer<typeof investigationSchema>;
export type ScenarioRow = z.infer<typeof scenarioSchema>;
export type RecommendationRow = z.infer<typeof recommendationSchema>;
export type ActionRow = z.infer<typeof actionSchema>;
export type ModelRow = z.infer<typeof modelSchema>;
export type AuditRow = z.infer<typeof auditSchema>;

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: string;
  readonly correlationId: string | null;

  constructor(message: string, status: number, code: string, correlationId: string | null) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.correlationId = correlationId;
  }
}

async function parseError(response: Response): Promise<ApiClientError> {
  const corrHeader = response.headers.get("X-Correlation-ID");
  try {
    const raw: unknown = await response.json();
    const parsed = errorResponseSchema.safeParse(raw);
    if (parsed.success) {
      return new ApiClientError(
        parsed.data.message,
        response.status,
        parsed.data.error_code,
        parsed.data.correlation_id,
      );
    }
  } catch {
    // Fall through to generic typed error.
  }
  return new ApiClientError(
    `Request failed with HTTP ${response.status}`,
    response.status,
    "http_error",
    corrHeader,
  );
}

async function apiGet<T>(path: string, schema: z.ZodType<T>, baseUrl?: string): Promise<T> {
  const root = baseUrl ?? getWebEnv().apiBaseUrl;
  const response = await fetch(`${root}${path}`, {
    method: "GET",
    credentials: "include",
    cache: "no-store",
  });
  if (!response.ok) {
    throw await parseError(response);
  }
  const raw: unknown = await response.json();
  return schema.parse(raw);
}

async function apiPost<T>(
  path: string,
  body: unknown,
  schema: z.ZodType<T>,
  baseUrl?: string,
): Promise<T> {
  const root = baseUrl ?? getWebEnv().apiBaseUrl;
  const response = await fetch(`${root}${path}`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    throw await parseError(response);
  }
  const raw: unknown = await response.json();
  return schema.parse(raw);
}

export async function fetchReadiness(
  baseUrl: string = getWebEnv().apiBaseUrl,
): Promise<HealthResponse> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetch(`${baseUrl}/api/v1/health/ready`, {
      method: "GET",
      cache: "no-store",
      signal: controller.signal,
    });
    const raw: unknown = await response.json();
    const parsed = healthResponseSchema.safeParse(raw);
    if (parsed.success) {
      return parsed.data;
    }
    throw new ApiClientError(
      "Malformed readiness payload",
      response.status,
      "invalid_payload",
      null,
    );
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchCurrentUser(
  baseUrl: string = getWebEnv().apiBaseUrl,
): Promise<UserResponse | null> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetch(`${baseUrl}/api/v1/auth/me`, {
      method: "GET",
      credentials: "include",
      cache: "no-store",
      signal: controller.signal,
    });
    if (response.status === 401) {
      return null;
    }
    if (!response.ok) {
      throw await parseError(response);
    }
    const raw: unknown = await response.json();
    return userResponseSchema.parse(raw);
  } finally {
    clearTimeout(timer);
  }
}

export async function loginWithPassword(
  email: string,
  password: string,
  baseUrl: string = getWebEnv().apiBaseUrl,
): Promise<AuthSessionResponse> {
  return apiPost("/api/v1/auth/login", { email, password }, authSessionResponseSchema, baseUrl);
}

export async function logoutSession(baseUrl: string = getWebEnv().apiBaseUrl): Promise<void> {
  const response = await fetch(`${baseUrl}/api/v1/auth/logout`, {
    method: "POST",
    credentials: "include",
  });
  if (!response.ok && response.status !== 204 && response.status !== 401) {
    throw await parseError(response);
  }
}

export const fetchSuppliers = () => apiGet("/api/v1/suppliers", z.array(supplierSchema));
export const fetchEvents = () => apiGet("/api/v1/events", z.array(eventSchema));
export const fetchInvestigations = () =>
  apiGet("/api/v1/investigations", z.array(investigationSchema));
export const fetchScenarios = () => apiGet("/api/v1/scenarios", z.array(scenarioSchema));
export const fetchRecommendations = () =>
  apiGet("/api/v1/recommendations", z.array(recommendationSchema));
export const fetchActions = () => apiGet("/api/v1/actions", z.array(actionSchema));
export const fetchModels = () => apiGet("/api/v1/models", z.array(modelSchema));
export const fetchAudit = () => apiGet("/api/v1/audit", z.array(auditSchema));

export const seedSyntheticDemo = () =>
  apiPost("/api/v1/imports/seed-synthetic-demo", {}, z.record(z.unknown()));
export const ingestSampleEvent = () =>
  apiPost(
    "/api/v1/events/ingest",
    {
      title: "Kaohsiung port shutdown disrupts TWKHH cargo",
      body: "Synthetic logistics disruption affecting Taiwan port berth operations.",
      severity: "high",
      is_synthetic: true,
    },
    eventSchema,
  );
export const runInvestigation = (eventId: string) =>
  apiPost(
    "/api/v1/investigations",
    { event_id: eventId, disruption_days: 30, include_conflict_demo: true },
    investigationSchema,
  );
export const approveAction = (actionId: string) =>
  apiPost(
    `/api/v1/approvals/${actionId}`,
    { decision: "approved", expires_in_seconds: 3600 },
    actionSchema,
  );
export const executeDryRunAction = (actionId: string) =>
  apiPost(`/api/v1/actions/${actionId}/execute`, { dry_run: true }, actionSchema);

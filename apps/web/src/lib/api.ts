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
  user_id: z.guid(),
  email: z.email(),
  display_name: z.string(),
  tenant_id: z.guid(),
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
  tenant_id: z.string(),
  external_code: z.string().nullable(),
  name: z.string(),
  normalized_name: z.string(),
  country_code: z.string().nullable(),
  criticality: z.string(),
  substitutability: z.string(),
  on_time_rate: z.union([z.string(), z.number()]).nullable(),
  avg_lead_time_days: z.number().nullable(),
  data_quality_score: z.union([z.string(), z.number()]),
  missing_fields: z.array(z.string()),
  source_type: z.string(),
  is_synthetic: z.boolean(),
  duplicate_of_supplier_id: z.string().nullable(),
  match_confidence: z.union([z.string(), z.number()]).nullable(),
  version: z.number(),
  created_at: z.string(),
});

export const supplierSiteSchema = z.object({
  id: z.string(),
  supplier_id: z.string(),
  site_name: z.string(),
  country_code: z.string().nullable(),
  region: z.string().nullable(),
  port_code: z.string().nullable(),
  is_synthetic: z.boolean(),
});

export const skuSchema = z.object({
  id: z.string(),
  product_id: z.string(),
  product_name: z.string(),
  category: z.string().nullable(),
  sku_code: z.string(),
  unit: z.string().nullable(),
  unit_cost: z.union([z.string(), z.number()]).nullable(),
  currency: z.string().nullable(),
  selling_price: z.union([z.string(), z.number()]).nullable(),
  data_quality_score: z.union([z.string(), z.number()]),
  missing_fields: z.array(z.string()),
  is_synthetic: z.boolean(),
});

export const purchaseOrderSchema = z.object({
  id: z.string(),
  po_number: z.string(),
  supplier_id: z.string(),
  sku_id: z.string(),
  quantity: z.union([z.string(), z.number()]).nullable(),
  unit_cost: z.union([z.string(), z.number()]).nullable(),
  currency: z.string().nullable(),
  total_value: z.union([z.string(), z.number()]).nullable(),
  expected_delivery_date: z.string().nullable(),
  status: z.string(),
  missing_fields: z.array(z.string()),
  is_synthetic: z.boolean(),
});

export const inventorySchema = z.object({
  id: z.string(),
  sku_id: z.string(),
  location: z.string(),
  on_hand_qty: z.union([z.string(), z.number()]).nullable(),
  reserved_qty: z.union([z.string(), z.number()]).nullable(),
  available_qty: z.union([z.string(), z.number()]).nullable(),
  avg_daily_demand: z.union([z.string(), z.number()]).nullable(),
  safety_stock_days: z.number().nullable(),
  missing_fields: z.array(z.string()),
  is_synthetic: z.boolean(),
});

export const shipmentSchema = z.object({
  id: z.string(),
  shipment_ref: z.string(),
  purchase_order_id: z.string(),
  carrier: z.string().nullable(),
  origin_port: z.string().nullable(),
  dest_port: z.string().nullable(),
  eta_date: z.string().nullable(),
  status: z.string(),
  is_synthetic: z.boolean(),
});

export const importBatchSchema = z.object({
  id: z.string(),
  entity_type: z.string(),
  source_format: z.string(),
  source_name: z.string(),
  total_rows: z.number(),
  accepted_rows: z.number(),
  duplicate_rows: z.number(),
  error_rows: z.number(),
  errors: z.array(z.object({ row_number: z.number(), field: z.string(), message: z.string() })),
  data_quality_score: z.union([z.string(), z.number()]),
  is_synthetic: z.boolean(),
});

export const eventSchema = z.object({
  id: z.string(),
  title: z.string(),
  category: z.string(),
  severity: z.string(),
  fingerprint: z.string(),
  countries: z.array(z.string()),
  port_codes: z.array(z.string()),
  keywords: z.array(z.string()),
  prompt_injection_suspected: z.boolean(),
  duplicate_count: z.number(),
  review_status: z.string(),
  published_at: z.string().nullable(),
  retrieved_at: z.string(),
  is_synthetic: z.boolean(),
  deduplicated: z.boolean().optional(),
});

export const exposureSchema = z.object({
  event_id: z.string(),
  overall_confidence: z.union([z.string(), z.number()]),
  affected_suppliers: z.array(
    z.object({
      supplier_id: z.string(),
      supplier_name: z.string(),
      exposure_type: z.enum(["direct", "indirect"]),
      confidence: z.union([z.string(), z.number()]),
      reasons: z.array(z.string()),
      criticality: z.string(),
      substitutability: z.string(),
    }),
  ),
  affected_po_count: z.number(),
  affected_po_value: z.union([z.string(), z.number()]).nullable(),
  affected_sku_codes: z.array(z.string()),
  gaps: z.array(
    z.object({ entity_type: z.string(), entity_id: z.string(), missing_reason: z.string() }),
  ),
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
  thread_id: z.string(),
  confidence: z.union([z.string(), z.number()]),
  has_conflicts: z.boolean(),
  budget_tokens: z.number(),
  tokens_used: z.number(),
  steps_executed: z.number(),
  summary: z.string(),
  exposure_snapshot: z.record(z.string(), z.unknown()),
  trace_log: z.array(z.record(z.string(), z.unknown())),
  evidence: z.array(evidenceSchema),
  created_at: z.string(),
});

export const scenarioSchema = z.object({
  id: z.string(),
  name: z.string(),
  formula_version: z.string(),
  inputs_snapshot: z.record(z.string(), z.unknown()),
  outputs_snapshot: z.record(z.string(), z.unknown()),
  missing_inputs: z.array(z.string()),
  created_at: z.string(),
});

export const recommendationSchema = z.object({
  id: z.string(),
  investigation_id: z.string(),
  option_key: z.string(),
  title: z.string(),
  action_type: z.string(),
  weighted_score: z.union([z.string(), z.number()]),
  estimated_cost_usd: z.union([z.string(), z.number()]).nullable(),
  time_to_effect_days: z.number(),
  trade_offs: z.array(z.string()),
  preconditions: z.array(z.string()),
  requires_approval: z.boolean(),
  decision_status: z.string(),
  rejection_reason: z.string().nullable(),
  lineage: z.record(z.string(), z.unknown()),
});

export const actionSchema = z.object({
  id: z.string(),
  recommendation_id: z.string().nullable(),
  action_type: z.string(),
  payload: z.record(z.string(), z.unknown()),
  payload_hash: z.string(),
  idempotency_key: z.string(),
  approval_status: z.string(),
  approved_payload_hash: z.string().nullable(),
  approval_expires_at: z.string().nullable(),
  execution_status: z.string(),
  dry_run: z.boolean(),
  execution_result: z.record(z.string(), z.unknown()),
  verification_status: z.string(),
  verification_evidence: z.record(z.string(), z.unknown()),
  attempts: z.number(),
  last_error: z.string().nullable(),
  created_at: z.string(),
});

export const modelSchema = z.object({
  id: z.string(),
  model_name: z.string(),
  version: z.string(),
  algorithm: z.string(),
  validation_scope: z.string(),
  dataset_version: z.string(),
  status: z.string(),
  metrics: z.record(z.string(), z.unknown()),
  limitations: z.array(z.string()),
  promoted_at: z.string().nullable(),
});

export const auditSchema = z.object({
  id: z.string(),
  event_type: z.string(),
  outcome: z.string(),
  correlation_id: z.string(),
  actor_user_id: z.string().nullable(),
  payload_hash: z.string().nullable(),
  metadata: z.record(z.string(), z.unknown()),
  created_at: z.string(),
});

export const usageSchema = z.object({
  id: z.string(),
  correlation_id: z.string(),
  provider: z.string(),
  model: z.string(),
  operation: z.string(),
  input_tokens: z.number(),
  output_tokens: z.number(),
  estimated_cost_usd: z.union([z.string(), z.number()]),
  latency_ms: z.number(),
  status: z.string(),
  created_at: z.string(),
});

export type HealthResponse = z.infer<typeof healthResponseSchema>;
export type UserResponse = z.infer<typeof userResponseSchema>;
export type AuthSessionResponse = z.infer<typeof authSessionResponseSchema>;
export type SupplierRow = z.infer<typeof supplierSchema>;
export type SupplierSiteRow = z.infer<typeof supplierSiteSchema>;
export type SkuRow = z.infer<typeof skuSchema>;
export type PurchaseOrderRow = z.infer<typeof purchaseOrderSchema>;
export type InventoryRow = z.infer<typeof inventorySchema>;
export type ShipmentRow = z.infer<typeof shipmentSchema>;
export type ImportBatchRow = z.infer<typeof importBatchSchema>;
export type EventRow = z.infer<typeof eventSchema>;
export type ExposureData = z.infer<typeof exposureSchema>;
export type EvidenceRow = z.infer<typeof evidenceSchema>;
export type InvestigationRow = z.infer<typeof investigationSchema>;
export type ScenarioRow = z.infer<typeof scenarioSchema>;
export type RecommendationRow = z.infer<typeof recommendationSchema>;
export type ActionRow = z.infer<typeof actionSchema>;
export type ModelRow = z.infer<typeof modelSchema>;
export type AuditRow = z.infer<typeof auditSchema>;
export type UsageRow = z.infer<typeof usageSchema>;

export interface WorkspaceSnapshot {
  suppliers: SupplierRow[];
  sites: SupplierSiteRow[];
  skus: SkuRow[];
  purchaseOrders: PurchaseOrderRow[];
  inventory: InventoryRow[];
  shipments: ShipmentRow[];
  events: EventRow[];
  investigations: InvestigationRow[];
  scenarios: ScenarioRow[];
  recommendations: RecommendationRow[];
  actions: ActionRow[];
  models: ModelRow[];
  audit: AuditRow[];
  usage: UsageRow[];
}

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

async function apiRequest<T>(
  method: "GET" | "POST" | "PATCH",
  path: string,
  schema: z.ZodType<T>,
  body?: unknown,
  baseUrl?: string,
): Promise<T> {
  const root = baseUrl ?? getWebEnv().apiBaseUrl;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 10000);
  try {
    const response = await fetch(`${root}${path}`, {
      method,
      credentials: "include",
      cache: "no-store",
      signal: controller.signal,
      headers: body !== undefined ? { "Content-Type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
    if (!response.ok) {
      throw await parseError(response);
    }
    const raw: unknown = await response.json();
    return schema.parse(raw);
  } finally {
    clearTimeout(timer);
  }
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

export const loginWithPassword = (email: string, password: string) =>
  apiRequest("POST", "/api/v1/auth/login", authSessionResponseSchema, { email, password });

export const registerTenant = (input: {
  tenant_name: string;
  tenant_slug: string;
  email: string;
  display_name: string;
  password: string;
}) => apiRequest("POST", "/api/v1/auth/register", authSessionResponseSchema, input);

export async function logoutSession(baseUrl: string = getWebEnv().apiBaseUrl): Promise<void> {
  const response = await fetch(`${baseUrl}/api/v1/auth/logout`, {
    method: "POST",
    credentials: "include",
  });
  if (!response.ok && response.status !== 204 && response.status !== 401) {
    throw await parseError(response);
  }
}

export async function fetchWorkspaceSnapshot(
  role: UserResponse["role"],
): Promise<WorkspaceSnapshot> {
  const canReadAudit = role !== "viewer";
  const [
    suppliers,
    sites,
    skus,
    purchaseOrders,
    inventory,
    shipments,
    events,
    investigations,
    scenarios,
    recommendations,
    actions,
    models,
    audit,
    usage,
  ] = await Promise.all([
    apiRequest("GET", "/api/v1/suppliers", z.array(supplierSchema)),
    apiRequest("GET", "/api/v1/supplier-sites", z.array(supplierSiteSchema)),
    apiRequest("GET", "/api/v1/skus", z.array(skuSchema)),
    apiRequest("GET", "/api/v1/purchase-orders", z.array(purchaseOrderSchema)),
    apiRequest("GET", "/api/v1/inventory", z.array(inventorySchema)),
    apiRequest("GET", "/api/v1/shipments", z.array(shipmentSchema)),
    apiRequest("GET", "/api/v1/events", z.array(eventSchema)),
    apiRequest("GET", "/api/v1/investigations", z.array(investigationSchema)),
    apiRequest("GET", "/api/v1/scenarios", z.array(scenarioSchema)),
    apiRequest("GET", "/api/v1/recommendations", z.array(recommendationSchema)),
    apiRequest("GET", "/api/v1/actions", z.array(actionSchema)),
    apiRequest("GET", "/api/v1/models", z.array(modelSchema)),
    canReadAudit ? apiRequest("GET", "/api/v1/audit", z.array(auditSchema)) : Promise.resolve([]),
    apiRequest("GET", "/api/v1/usage", z.array(usageSchema)),
  ]);
  return {
    suppliers,
    sites,
    skus,
    purchaseOrders,
    inventory,
    shipments,
    events,
    investigations,
    scenarios,
    recommendations,
    actions,
    models,
    audit,
    usage,
  };
}

export const fetchEventExposure = (eventId: string) =>
  apiRequest("GET", `/api/v1/exposure/events/${eventId}`, exposureSchema);

export const seedSyntheticDemo = () =>
  apiRequest("POST", "/api/v1/imports/seed-synthetic-demo", z.record(z.string(), z.unknown()), {});

export const importSuppliers = (input: {
  format: "csv" | "json";
  payload: string;
  source_name: string;
  is_synthetic: boolean;
}) => apiRequest("POST", "/api/v1/imports/suppliers", importBatchSchema, input);

export const ingestEvent = (input: {
  title: string;
  body: string;
  severity: "low" | "medium" | "high" | "critical";
  category?: "geopolitical" | "weather" | "logistics" | "regulatory" | "financial" | "operational";
  is_synthetic: boolean;
}) => apiRequest("POST", "/api/v1/events/ingest", eventSchema, input);

export const ingestSampleEvent = () =>
  ingestEvent({
    title: "Kaohsiung port shutdown disrupts TWKHH cargo",
    body: "Synthetic logistics disruption affecting Taiwan port berth operations.",
    severity: "high",
    category: "logistics",
    is_synthetic: true,
  });

export const reviewEvent = (
  eventId: string,
  review_status: "confirmed" | "dismissed" | "needs_follow_up",
) => apiRequest("PATCH", `/api/v1/events/${eventId}`, eventSchema, { review_status });

export const runInvestigation = (eventId: string, includeConflict = true) =>
  apiRequest("POST", "/api/v1/investigations", investigationSchema, {
    event_id: eventId,
    disruption_days: 30,
    include_conflict_demo: includeConflict,
  });

export const runScenario = (input: {
  investigation_id?: string | null;
  name: string;
  best_days: number;
  base_days: number;
  worst_days: number;
  expedite_premium_rate: number;
  alt_sourcing_premium_rate: number;
}) => apiRequest("POST", "/api/v1/scenarios", scenarioSchema, input);

export const decideRecommendation = (
  recId: string,
  decision_status: "accepted" | "rejected",
  rejection_reason?: string,
) =>
  apiRequest("PATCH", `/api/v1/recommendations/${recId}`, recommendationSchema, {
    decision_status,
    rejection_reason,
  });

export const createActionRequest = (input: {
  recommendation_id?: string;
  action_type: string;
  payload: Record<string, unknown>;
  idempotency_key: string;
  dry_run: boolean;
}) => apiRequest("POST", "/api/v1/actions", actionSchema, input);

export const decideActionApproval = (actionId: string, decision: "approved" | "rejected") =>
  apiRequest("POST", `/api/v1/approvals/${actionId}`, actionSchema, {
    decision,
    expires_in_seconds: 3600,
  });

export const executeDryRunAction = (actionId: string) =>
  apiRequest("POST", `/api/v1/actions/${actionId}/execute`, actionSchema, { dry_run: true });

export const runSyntheticMlBaseline = () =>
  apiRequest("POST", "/api/v1/models/run-synthetic-baseline", modelSchema, {});

export const promoteMlModel = (modelId: string) =>
  apiRequest("POST", `/api/v1/models/${modelId}/promote`, modelSchema, {});

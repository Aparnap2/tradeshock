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
  lines: z
    .array(
      z.object({
        id: z.string(),
        line_number: z.number(),
        sku_id: z.string(),
        quantity: z.union([z.string(), z.number()]).nullable(),
        unit_cost: z.union([z.string(), z.number()]).nullable(),
        currency: z.string().nullable(),
        total_value: z.union([z.string(), z.number()]).nullable(),
        expected_delivery_date: z.string().nullable(),
        missing_fields: z.array(z.string()),
        is_synthetic: z.boolean(),
      }),
    )
    .optional()
    .default([]),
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
  reorder_point: z.union([z.string(), z.number()]).nullable().optional(),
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
  actual_delivery_date: z.string().nullable().optional(),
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
  normalized_title: z.string().optional(),
  language: z.string().optional(),
  source_reliability: z.union([z.string(), z.number()]).nullable().optional(),
  source_id: z.string().nullable().optional(),
  source_url: z.string().nullable().optional(),
  corroboration_status: z.string().optional(),
  independent_source_count: z.number().optional(),
  corroboration_score: z.union([z.string(), z.number()]).nullable().optional(),
});

export const eventCorroborationSchema = z.object({
  id: z.string(),
  source_id: z.string().nullable(),
  source_key: z.string(),
  source_domain: z.string().nullable(),
  source_url: z.string().nullable(),
  observed_title: z.string(),
  observed_at: z.string(),
  reliability_score: z.union([z.string(), z.number()]),
  similarity_score: z.union([z.string(), z.number()]),
  match_kind: z.string(),
});
export type EventCorroborationRow = z.infer<typeof eventCorroborationSchema>;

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
  stage: z.string().optional(),
  engine_mode: z.string().optional(),
  heartbeat_at: z.string().nullable().optional(),
  failure_reason: z.string().nullable().optional(),
  stages_completed: z.array(z.string()).optional(),
  resumed_from_checkpoint: z.boolean().optional(),
  lifecycle_phase: z.string().optional(),
  lifecycle_reason: z.string().nullable().optional(),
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

export const actionDispatchSchema = z.object({
  id: z.string(),
  action_id: z.string(),
  idempotency_key: z.string(),
  target_url: z.string(),
  payload_hash: z.string(),
  status: z.string(),
  attempts: z.number(),
  last_status_code: z.number().nullable(),
  receipt_id: z.string().nullable(),
  response_json: z.record(z.string(), z.unknown()),
  last_error: z.string().nullable(),
  dispatched_at: z.string().nullable(),
  verified_at: z.string().nullable(),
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
  dispatch: actionDispatchSchema.nullable().optional(),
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
  method: "GET" | "POST" | "PATCH" | "DELETE",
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
    if (response.status === 204) {
      return undefined as T;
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

export const fetchEventCorroborations = (eventId: string) =>
  apiRequest("GET", `/api/v1/events/${eventId}/corroborations`, z.array(eventCorroborationSchema));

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

export interface SandboxScenarioInput {
  name?: string;
  delay_days?: number;
  demand_multiplier?: number;
  alternative_supplier_lead_time_days?: number | null;
  alternative_supplier_qualified?: boolean;
  emergency_procurement_premium_rate?: number;
  alternative_supplier_premium_rate?: number;
  partial_fulfilment_ratio?: number;
  injected_failure_mode?: string | null;
  seed?: number;
  sku_inputs?: Array<{
    sku_code: string;
    available_inventory?: number | null;
    avg_daily_demand?: number | null;
    open_po_qty?: number | null;
    unit_cost?: number | null;
    selling_price?: number | null;
    currency?: string | null;
  }>;
}

export const createSandboxScenario = (input: SandboxScenarioInput) =>
  apiRequest("POST", "/api/v1/sandbox/scenarios", scenarioSchema, input);

export const fetchSandboxScenarios = () =>
  apiRequest("GET", "/api/v1/sandbox/scenarios", z.array(scenarioSchema));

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

// ---------------------------------------------------------------------------
// v0.2 intelligence platform client (connectors, context/RAG, monitoring,
// predictions, reports). All payloads are Zod-validated at runtime.
// ---------------------------------------------------------------------------

export const eventSourceSchema = z.object({
  id: z.string(),
  name: z.string(),
  source_type: z.string(),
  endpoint_url: z.string().nullable(),
  reliability_score: z.union([z.string(), z.number()]),
  license_note: z.string(),
  status: z.string(),
  is_synthetic: z.boolean(),
  last_polled_at: z.string().nullable(),
  connector_config: z.record(z.string(), z.unknown()).optional(),
  last_error: z.string().nullable().optional(),
  consecutive_failures: z.number().optional(),
});
export type EventSourceRow = z.infer<typeof eventSourceSchema>;

export const connectorRunSchema = z.object({
  id: z.string(),
  source_id: z.string(),
  status: z.string(),
  fetched_count: z.number(),
  accepted_count: z.number(),
  duplicate_count: z.number(),
  error_count: z.number(),
  errors: z.array(z.record(z.string(), z.unknown())),
  correlation_id: z.string(),
  started_at: z.string(),
  finished_at: z.string().nullable(),
});
export type ConnectorRunRow = z.infer<typeof connectorRunSchema>;

export const sourceSyncResponseSchema = z.object({
  source: eventSourceSchema,
  run: connectorRunSchema,
  events: z.array(eventSchema),
});

export const relatedEventSchema = z.object({
  event_id: z.string(),
  title: z.string(),
  category: z.string(),
  severity: z.string(),
  similarity: z.union([z.string(), z.number()]),
  reasons: z.array(z.string()),
  retrieved_at: z.string().nullable(),
});
export type RelatedEventRow = z.infer<typeof relatedEventSchema>;

export const eventDetailSchema = z.object({
  event: eventSchema,
  sanitized_body: z.string(),
  normalized_title: z.string(),
  language: z.string(),
  source_reliability: z.union([z.string(), z.number()]).nullable(),
  external_id: z.string().nullable(),
  extraction_metadata: z.record(z.string(), z.unknown()),
  source_name: z.string().nullable(),
  related_events: z.array(relatedEventSchema),
});
export type EventDetail = z.infer<typeof eventDetailSchema>;

export const customerSchema = z.object({
  id: z.string(),
  name: z.string(),
  normalized_name: z.string(),
  country_code: z.string().nullable(),
  is_synthetic: z.boolean(),
  created_at: z.string(),
});
export type CustomerRow = z.infer<typeof customerSchema>;

export const warehouseSchema = z.object({
  id: z.string(),
  code: z.string(),
  name: z.string(),
  country_code: z.string().nullable(),
  is_synthetic: z.boolean(),
  created_at: z.string(),
});
export type WarehouseRow = z.infer<typeof warehouseSchema>;

export const documentSchema = z.object({
  id: z.string(),
  title: z.string(),
  doc_type: z.string(),
  source_ref: z.string(),
  version: z.number(),
  chunk_count: z.number(),
  embedding_model: z.string(),
  metadata: z.record(z.string(), z.unknown()),
  is_synthetic: z.boolean(),
  created_at: z.string(),
});
export type DocumentRow = z.infer<typeof documentSchema>;

export const documentSearchResponseSchema = z.object({
  query: z.string(),
  retrieval_mode: z.string(),
  results: z.array(
    z.object({
      chunk_id: z.string(),
      document_id: z.string(),
      document_title: z.string(),
      source_ref: z.string(),
      chunk_index: z.number(),
      excerpt: z.string(),
      lexical_score: z.number(),
      vector_score: z.number(),
      combined_score: z.number(),
    }),
  ),
});
export type DocumentSearchResponse = z.infer<typeof documentSearchResponseSchema>;

export const exposureOverviewSchema = z.object({
  total_suppliers: z.number(),
  total_open_po_count: z.number(),
  total_open_po_value: z.union([z.string(), z.number()]).nullable(),
  delayed_shipment_count: z.number(),
  suppliers: z.array(
    z.object({
      supplier_id: z.string(),
      supplier_name: z.string(),
      country_code: z.string().nullable(),
      criticality: z.string(),
      substitutability: z.string(),
      open_po_count: z.number(),
      open_po_value: z.union([z.string(), z.number()]).nullable(),
      active_shipment_count: z.number(),
      delayed_shipment_count: z.number(),
      lowest_coverage_days: z.union([z.string(), z.number()]).nullable(),
      risk_flags: z.array(z.string()),
    }),
  ),
  generated_at: z.string(),
});
export type ExposureOverview = z.infer<typeof exposureOverviewSchema>;

export const exposureExplanationSchema = z.object({
  event_id: z.string(),
  event_title: z.string(),
  overall_confidence: z.union([z.string(), z.number()]),
  lineage_formula: z.string(),
  matches: z.array(
    z.object({
      supplier_id: z.string(),
      supplier_name: z.string(),
      country_code: z.string().nullable(),
      criticality: z.string(),
      substitutability: z.string(),
      exposure_type: z.string(),
      confidence: z.union([z.string(), z.number()]),
      reasons: z.array(z.string()),
      open_po_count: z.number(),
      open_po_value: z.union([z.string(), z.number()]).nullable(),
      affected_sku_codes: z.array(z.string()),
      active_contract_refs: z.array(z.string()),
      customer_commitments_count: z.number(),
      customer_commitments_quantity: z.union([z.string(), z.number()]).nullable(),
    }),
  ),
  total_open_po_value: z.union([z.string(), z.number()]).nullable(),
  total_customer_commitment_quantity: z.union([z.string(), z.number()]).nullable(),
  gaps: z.array(
    z.object({ entity_type: z.string(), entity_id: z.string(), missing_reason: z.string() }),
  ),
});
export type ExposureExplanation = z.infer<typeof exposureExplanationSchema>;

export const monitoringRuleSchema = z.object({
  id: z.string(),
  name: z.string(),
  rule_type: z.string(),
  threshold: z.union([z.string(), z.number()]).nullable(),
  severity: z.string(),
  cooldown_seconds: z.number(),
  params: z.record(z.string(), z.unknown()),
  enabled: z.boolean(),
  last_evaluated_at: z.string().nullable(),
  last_triggered_at: z.string().nullable(),
  created_at: z.string(),
  updated_at: z.string(),
});
export type MonitoringRuleRow = z.infer<typeof monitoringRuleSchema>;

export const monitoringAlertSchema = z.object({
  id: z.string(),
  rule_id: z.string(),
  rule_name: z.string(),
  event_id: z.string().nullable(),
  investigation_id: z.string().nullable(),
  title: z.string(),
  message: z.string(),
  severity: z.string(),
  status: z.string(),
  dedup_key: z.string(),
  triggered_at: z.string(),
  acknowledged_at: z.string().nullable(),
  resolved_at: z.string().nullable(),
  metadata: z.record(z.string(), z.unknown()),
});
export type MonitoringAlertRow = z.infer<typeof monitoringAlertSchema>;

export const monitoringNotificationSchema = z.object({
  id: z.string(),
  alert_id: z.string(),
  channel: z.string(),
  recipient: z.string().nullable(),
  status: z.string(),
  payload: z.record(z.string(), z.unknown()),
  error: z.string().nullable(),
  created_at: z.string(),
  sent_at: z.string().nullable(),
});
export type MonitoringNotificationRow = z.infer<typeof monitoringNotificationSchema>;

export const monitoringEvaluateSchema = z.object({
  evaluated_rules: z.number(),
  triggered_alerts: z.number(),
  suppressed_duplicates: z.number(),
  alert_ids: z.array(z.string()),
  evaluated_at: z.string(),
});
export type MonitoringEvaluateResult = z.infer<typeof monitoringEvaluateSchema>;

export const predictionSchema = z.object({
  id: z.string(),
  model_version_id: z.string().nullable(),
  model_name: z.string(),
  model_version: z.string(),
  target: z.string(),
  entity_type: z.string(),
  entity_id: z.string(),
  predicted_probability: z.union([z.string(), z.number()]),
  risk_category: z.string(),
  features: z.record(z.string(), z.unknown()),
  feature_version: z.string(),
  horizon_days: z.number(),
  validation_scope: z.string(),
  limitations: z.array(z.string()),
  created_at: z.string(),
});
export type PredictionRow = z.infer<typeof predictionSchema>;

export const stockoutFeatureContributionSchema = z.object({
  feature: z.string(),
  contribution: z.number(),
  value: z.number().nullable(),
});
export type StockoutFeatureContributionRow = z.infer<typeof stockoutFeatureContributionSchema>;

export const stockoutPredictionSchema = z.object({
  id: z.string(),
  model_version_id: z.string().nullable(),
  sku_id: z.string().nullable(),
  horizon_7d_probability: z.number(),
  horizon_14d_probability: z.number(),
  horizon_30d_probability: z.number(),
  horizon_7d_risk: z.string(),
  horizon_14d_risk: z.string(),
  horizon_30d_risk: z.string(),
  feature_contributions: z.record(z.string(), z.array(stockoutFeatureContributionSchema)),
  model_name: z.string(),
  model_version: z.string(),
  prediction_mode: z.string(),
  validation_scope: z.string(),
  predicted_at: z.string(),
  missing_inputs: z.array(z.string()),
  data_quality_score: z.number(),
  confidence: z.string(),
  limitations: z.array(z.string()),
});
export type StockoutPredictionRow = z.infer<typeof stockoutPredictionSchema>;

export interface StockoutPredictionInput {
  model_id?: string | null;
  sku_id?: string | null;
  available_qty?: number | null;
  avg_daily_demand?: number | null;
  open_po_qty?: number | null;
  next_po_expected_date?: string | null;
  safety_stock_days?: number | null;
  reorder_point?: number | null;
  supplier_lead_time_days?: number | null;
  supplier_on_time_rate?: number | null;
  supplier_delay_count?: number | null;
  supplier_shipment_count?: number | null;
  supplier_concentration?: number | null;
  active_disruption: boolean;
  disruption_severity: "none" | "low" | "medium" | "high" | "critical";
  supplier_substitutable?: boolean | null;
  reference_date?: string | null;
}

export const reportCatalogSchema = z.object({
  reports: z.array(
    z.object({
      key: z.string(),
      title: z.string(),
      description: z.string(),
      columns: z.array(z.string()),
    }),
  ),
});
export type ReportCatalogItem = z.infer<typeof reportCatalogSchema.shape.reports.element>;

export const reportResponseSchema = z.object({
  report_type: z.string(),
  title: z.string(),
  generated_at: z.string(),
  tenant_id: z.string(),
  data_scope: z.string(),
  columns: z.array(z.string()),
  rows: z.array(z.record(z.string(), z.unknown())),
  row_count: z.number(),
  lineage: z.record(z.string(), z.unknown()),
  limitations: z.array(z.string()),
});
export type ReportResponse = z.infer<typeof reportResponseSchema>;

export const fetchEventSources = () =>
  apiRequest("GET", "/api/v1/sources", z.array(eventSourceSchema));

export const createEventSource = (input: {
  name: string;
  source_type: "http_json" | "rss" | "gdelt" | "manual" | "synthetic";
  endpoint_url?: string | null;
  reliability_score?: string;
  is_synthetic: boolean;
}) => apiRequest("POST", "/api/v1/sources", eventSourceSchema, input);

export const syncEventSource = (sourceId: string, limit = 25) =>
  apiRequest("POST", `/api/v1/sources/${sourceId}/sync`, sourceSyncResponseSchema, { limit });

export const fetchSourceRuns = (sourceId: string) =>
  apiRequest("GET", `/api/v1/sources/${sourceId}/runs`, z.array(connectorRunSchema));

export const fetchEventDetail = (eventId: string) =>
  apiRequest("GET", `/api/v1/events/${eventId}`, eventDetailSchema);

export const fetchRelatedEvents = (eventId: string) =>
  apiRequest("GET", `/api/v1/events/${eventId}/related`, z.array(relatedEventSchema));

export const fetchCustomers = () => apiRequest("GET", "/api/v1/customers", z.array(customerSchema));

export const createCustomer = (input: { name: string; country_code?: string | null }) =>
  apiRequest("POST", "/api/v1/customers", customerSchema, input);

export const fetchWarehouses = () =>
  apiRequest("GET", "/api/v1/warehouses", z.array(warehouseSchema));

export const fetchDocuments = () => apiRequest("GET", "/api/v1/documents", z.array(documentSchema));

export const createDocument = (input: {
  title: string;
  doc_type: string;
  source_ref: string;
  content: string;
  is_synthetic: boolean;
}) => apiRequest("POST", "/api/v1/documents", documentSchema, input);

export const deleteDocument = (documentId: string) =>
  apiRequest("DELETE", `/api/v1/documents/${documentId}`, z.unknown());

export const searchDocuments = (query: string, topK = 5) =>
  apiRequest("POST", "/api/v1/documents/search", documentSearchResponseSchema, {
    query,
    top_k: topK,
  });

export const fetchExposureOverview = () =>
  apiRequest("GET", "/api/v1/exposure/overview", exposureOverviewSchema);

export const fetchExposureExplanation = (eventId: string) =>
  apiRequest("GET", `/api/v1/exposure/events/${eventId}/explain`, exposureExplanationSchema);

export const seedIntelligenceDemo = () =>
  apiRequest(
    "POST",
    "/api/v1/imports/seed-intelligence-demo",
    z.record(z.string(), z.unknown()),
    {},
  );

export const fetchMonitoringRules = () =>
  apiRequest("GET", "/api/v1/monitoring/rules", z.array(monitoringRuleSchema));

export const fetchMonitoringAlerts = () =>
  apiRequest("GET", "/api/v1/monitoring/alerts", z.array(monitoringAlertSchema));

export const fetchMonitoringNotifications = () =>
  apiRequest("GET", "/api/v1/monitoring/notifications", z.array(monitoringNotificationSchema));

export const evaluateMonitoring = (eventId?: string | null) =>
  apiRequest("POST", "/api/v1/monitoring/evaluate", monitoringEvaluateSchema, {
    event_id: eventId ?? null,
  });

export const acknowledgeAlert = (alertId: string) =>
  apiRequest("POST", `/api/v1/monitoring/alerts/${alertId}/acknowledge`, monitoringAlertSchema, {});

export const resolveAlert = (alertId: string) =>
  apiRequest("POST", `/api/v1/monitoring/alerts/${alertId}/resolve`, monitoringAlertSchema, {});

export const fetchPredictions = () =>
  apiRequest("GET", "/api/v1/predictions", z.array(predictionSchema));

export const createPrediction = (input: {
  entity_type: "supplier" | "sku" | "purchase_order";
  entity_id: string;
  lead_time_days: number;
  on_time_rate: number;
  active_disruption: boolean;
  horizon_days: number;
}) => apiRequest("POST", "/api/v1/predictions", predictionSchema, input);

export const evaluateStockoutCandidate = () =>
  apiRequest("POST", "/api/v1/ml/stockout/evaluate", modelSchema, {});

export const createStockoutPrediction = (input: StockoutPredictionInput) =>
  apiRequest("POST", "/api/v1/ml/stockout/predict", stockoutPredictionSchema, input);

export const fetchReportCatalog = () =>
  apiRequest("GET", "/api/v1/reports/catalog", reportCatalogSchema);

export const fetchReport = (reportKey: string) =>
  apiRequest("GET", `/api/v1/reports/${reportKey}`, reportResponseSchema);

export async function downloadReportCsv(reportKey: string): Promise<Blob> {
  const root = getWebEnv().apiBaseUrl;
  const response = await fetch(`${root}/api/v1/reports/${reportKey}/csv`, {
    method: "GET",
    credentials: "include",
    cache: "no-store",
  });
  if (!response.ok) {
    throw await parseError(response);
  }
  return response.blob();
}

export const reassessInvestigation = (investigationId: string, reason = "ui_reassessment") =>
  apiRequest("POST", `/api/v1/investigations/${investigationId}/reassess`, investigationSchema, {
    reason,
  });

export type Role = "admin" | "compliance_reviewer" | "field_agent" | "exporter_staff";

export interface User {
  id: string;
  organization_id: string;
  name: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at?: string;
  last_login_at?: string | null;
  invite_pending?: boolean;
  has_login?: boolean;
  /** In this team through a membership; the account belongs to another company. */
  member_elsewhere?: boolean;
}
export interface Organization { id: string; name: string }
/** An organisation the signed-in person can act for. */
export interface OrganizationChoice {
  id: string;
  name: string;
  role: Role;
  role_label: string;
  is_current: boolean;
  is_home: boolean;
}
export type Permission =
  | "records.write"
  | "supply_chain.write"
  | "documents.write"
  | "compliance.run"
  | "compliance.review"
  | "compliance.withdraw"
  | "users.manage"
  | "personal_data.manage"
  | "audit.view"
  | "organization.manage";
export interface Session { access_token?: string; user: User; organization: Organization; permissions: Permission[] }
export interface AuditEvent {
  id: string;
  user_name: string | null;
  action: string;
  entity_type: string | null;
  entity_id: string | null;
  summary: string;
  changes: Record<string, { from: unknown; to: unknown }> | null;
  created_at: string;
}
export interface InviteResult { user: User; email_sent: boolean; invite_url: string | null }

export interface Farmer {
  id: string;
  full_name: string;
  phone_number: string | null;
  national_id_number: string | null;
  community: string | null;
  state: string | null;
  created_at?: string;
  farm_count: number;
  mapped_farm_count: number;
  total_hectares: number;
  consent_given_at: string | null;
  consent_method: ConsentMethod | null;
  consent_recorded_by_name: string | null;
  consent_withdrawn_at: string | null;
  anonymised_at: string | null;
  external_ref: string | null;
}

export type ConsentMethod = "signed_form" | "thumbprint" | "verbal_recorded" | "digital";

export type Ring = [number, number][]; // [lon, lat]

export interface Farm {
  id: string;
  farmer_id: string | null;
  farmer_name: string | null;
  name: string | null;
  area_hectares: number | null;
  has_geolocation: boolean;
  polygon_ring: Ring | null;
  centroid: [number, number] | null;
  polygon_is_valid: boolean | null;
  harvested_kg: number;
  collected_kg: number;
  created_at?: string;
  deforestation_risk: Risk | null;
  screening_provider: string | null;
  screened_at: string | null;
  screening_indicators: Record<string, string | null> | null;
  screening_outdated: boolean;
}

export type Risk = "low" | "high" | "more_info_needed";

export interface ScreeningStatus { enabled: boolean; provider: string; demo: boolean; message: string | null }
export interface ScreeningJob {
  id: string;
  status: "queued" | "running" | "done" | "failed";
  provider: string;
  farm_count: number;
  done_count: number;
  error: string | null;
  created_at: string | null;
  finished_at: string | null;
}
export interface ScreeningHistoryItem {
  id: string;
  provider: string;
  risk: Risk;
  indicators: Record<string, string | null> | null;
  commodity: string;
  screened_at: string | null;
  current_boundary: boolean;
}

export interface Harvest {
  id: string;
  farm_id: string;
  farm_name: string | null;
  farmer_name: string | null;
  harvest_date: string | null;
  quantity_kg: number;
  created_at?: string;
}

export interface CollectionEvent {
  id: string;
  farm_id: string;
  farm_name: string | null;
  farmer_name: string | null;
  agent_user_id: string | null;
  agent_name: string | null;
  weight_kg: number;
  quality_grade: string | null;
  location_recorded: boolean;
  collected_at: string | null;
  created_at?: string;
  batched_kg: number;
  available_kg: number;
}

export interface BatchInput {
  collection_event_id: string;
  quantity_kg: number;
  farm_id: string | null;
  farm_name: string | null;
  farmer_name: string | null;
}
export type BatchStatus = "open" | "consumed" | "in_transfer";

export interface Batch {
  id: string;
  output_kg: number;
  /** open: can ship, transform or hand over. consumed: split, merged or processed into new batches. */
  status?: BatchStatus;
  label?: string | null;
  origin?: "collections" | "transformation" | "transfer";
  created_at?: string;
  input_total_kg: number;
  input_count: number;
  farm_count: number;
  shipment_ids: string[];
  inputs: BatchInput[];
}

export interface Shipment {
  id: string;
  reference: string | null;
  destination_country: string | null;
  buyer_name: string | null;
  commodity: string | null;
  hs_code: string | null;
  created_at?: string;
  batch_count: number;
  net_mass_kg: number;
  latest_score: number | null;
  is_blocked: boolean | null;
  last_assessed_at: string | null;
  open_findings: number;
  status?: "draft" | "declared";
  declared_at?: string | null;
  dds_reference?: string | null;
}

export type Severity = "critical" | "high" | "medium" | "low";
export interface Finding {
  rule_id: string;
  severity: Severity;
  title: string;
  message: string;
  remediation: string;
  entity_type: string;
  entity_id: string;
  status?: "open" | "waived";
  waivable?: boolean;
  waiver_id?: string | null;
  waiver_reason?: string | null;
  waived_by?: string | null;
}
export interface Readiness {
  shipment_id: string;
  score: number;
  is_blocked: boolean;
  computed_at: string;
  findings: Finding[];
}
export interface AssessmentSummary { id: string; score: number; is_blocked: boolean; computed_at: string; finding_count: number }

export type DocumentType =
  | "farmer_id"
  | "land_title"
  | "purchase_receipt"
  | "export_certificate"
  | "phytosanitary_certificate"
  | "other";
export type LinkedType = "farmer" | "batch" | "shipment";

export interface DocumentItem {
  id: string;
  document_type: DocumentType;
  linked_to_type: LinkedType;
  linked_to_id: string;
  expiry_date: string | null;
  original_filename: string | null;
  content_type: string | null;
  size_bytes: number | null;
  uploaded_at: string | null;
  has_file: boolean;
}

export interface DashboardSummary {
  organization_name: string;
  farmers: number;
  farms: number;
  mapped_farms: number;
  mapped_pct: number;
  total_hectares: number;
  collected_kg: number;
  shipments: number;
  shipments_ready: number;
  shipments_blocked: number;
  shipments_not_assessed: number;
  average_score: number | null;
  top_issues: { rule_id: string; title: string; severity: Severity; shipments: number }[];
  deforestation: { low: number; more_info_needed: number; high: number; not_screened: number };
  eudr_deadline: string;
  days_to_deadline: number;
}

export interface EvidencePack {
  /** Present when this is the frozen copy made at declaration. */
  declaration?: {
    version: number;
    declared_at: string | null;
    declared_by: string | null;
    dds_reference: string | null;
    dds_verification_number: string | null;
    note: string;
  };
  waivers?: { rule_id: string; entity_id: string; reason: string; waived_by: string | null; waived_at: string }[];
  /** Signed risk assessment, frozen at declaration. */
  risk_assessment?: {
    version: number;
    country_risk: CountryRisk;
    risks: { criterion: string; title: string; level: RiskLevel; note: string }[];
    mitigation: { action: string; done: boolean }[];
    conclusion: RiskConclusion;
    summary: string;
    assessed_by: string | null;
    assessed_at: string;
  };
  eu_geojson_check?: { passes: boolean; spec: string; errors: string[]; warnings: string[] };
  boundary_walks?: {
    method: string;
    summary: { plots_mapped: number; plots_walked: number; verified: number; partial: number; needs_review: number; failed: number };
    plots: {
      farm_id: string;
      farm_name: string | null;
      verdict: WalkVerdict | null;
      walked_at: string | null;
      overlap_ratio: number | null;
      perimeter_coverage: number | null;
      closure_gap_m: number | null;
    }[];
    note: string;
  };
  pack_version: string;
  generated_at: string;
  content_sha256: string;
  exporter: { organization_id: string; name: string } | null;
  shipment: {
    id: string;
    reference: string | null;
    commodity: string;
    hs_code: string;
    net_mass_kg: number;
    country_of_production: string;
    destination_country: string | null;
    buyer_name: string | null;
    created_at: string | null;
  };
  dds_support: {
    note: string;
    hs_code: string;
    description: string;
    net_mass_kg: number;
    countries_of_production: string[];
    plot_count: number;
    mapped_plot_count: number;
    total_area_ha: number;
  };
  geolocation: {
    type: "FeatureCollection";
    features: {
      type: "Feature";
      geometry: { type: "Polygon"; coordinates: number[][][] };
      properties: Record<string, string | number | null>;
    }[];
  };
  unmapped_plots: { farm_id: string; farm_name: string | null; farmer: string | null }[];
  chain_of_custody: {
    batch_id: string;
    batch_output_kg: number;
    inputs: {
      collection_event_id: string;
      quantity_kg: number;
      collected_at: string | null;
      location_recorded: boolean | null;
      farm_id: string | null;
      farm_name: string | null;
      farmer: string | null;
    }[];
  }[];
  producers: {
    farmer_id: string;
    name: string;
    community: string | null;
    state: string | null;
    has_national_id: boolean;
    farm_id: string;
    farm_area_ha: number | null;
    kg_in_shipment: number;
  }[];
  documents: { id: string; type: string; linked_to: string; filename: string | null; expiry_date: string | null; uploaded_at: string | null }[];
  compliance_assessment: {
    assessment_id: string;
    readiness_score: number;
    is_blocked: boolean;
    computed_at: string;
    rules_engine: string;
    findings: { rule_id: string; severity: Severity; title: string; message: string; remediation: string; status?: string; waiver_reason?: string | null }[];
  } | null;
  deforestation_screening: {
    status: "performed" | "partial" | "not_performed";
    is_demo: boolean;
    method: string | null;
    providers: string[];
    cutoff_date: string;
    note: string;
    summary: { plots_mapped: number; plots_screened: number; low: number; more_info_needed: number; high: number };
    plots: {
      farm_id: string;
      farm_name: string | null;
      farmer: string | null;
      risk: Risk | null;
      indicators: Record<string, string | null> | null;
      provider: string | null;
      screened_at: string | null;
    }[];
  };
}

export interface Declaration {
  id: string;
  version: number;
  declared_at: string;
  declared_by_name: string | null;
  readiness_score: number;
  dds_reference: string | null;
  dds_verification_number: string | null;
  withdrawn_at: string | null;
  withdrawn_by_name: string | null;
  withdrawn_reason: string | null;
}

/** WalkProof: a field agent's GPS walk of a farm's boundary. */
export type WalkVerdict = "verified" | "partial" | "failed" | "needs_review";
export interface BoundaryWalk {
  id: string;
  farm_id: string;
  verdict: WalkVerdict;
  summary: string;
  source: string;
  recorded_by_name: string | null;
  agent_user_id: string | null;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
  point_count: number;
  overlap_ratio: number;
  closure_gap_m: number;
  mean_deviation_m: number;
  perimeter_coverage: number;
  walked_distance_m: number;
  duration_s: number | null;
  median_accuracy_m: number | null;
  checks: { id: string; label: string; status: "pass" | "warn" | "fail"; detail: string }[];
  current_boundary: boolean;
  track: [number, number, string | null, number | null][] | null;
}

/** EUDR Art. 10/11 risk assessment. */
export type RiskLevel = "low" | "medium" | "high";
export type CountryRisk = "low" | "standard" | "high";
export type RiskConclusion = "negligible" | "not_negligible";

export interface RiskAssessment {
  id: string;
  version: number;
  country_risk: CountryRisk;
  risks: { criterion: string; level: RiskLevel; note: string }[];
  mitigation: { action: string; done: boolean }[];
  conclusion: RiskConclusion;
  summary: string;
  assessed_by_name: string | null;
  created_at: string;
}

export interface RiskDraft {
  country_risk: CountryRisk;
  criteria: { criterion: string; title: string; guidance: string; suggested_level: RiskLevel; evidence: string; suggestion: string }[];
  facts: {
    plots: number;
    mapped_plots: number;
    screened_plots: number;
    walk_verified_plots: number;
    geojson_passes_eu_check: boolean;
    open_findings: number;
  };
}

/** Result of checking the plot file against the EU Information System's GeoJSON rules. */
export interface GeoIssue {
  code: string;
  message: string;
  feature: number | null;
  farm_id: string | null;
  farm_name: string | null;
}
export interface GeoReport {
  ok: boolean;
  feature_count: number;
  size_bytes: number;
  errors: GeoIssue[];
  warnings: GeoIssue[];
  spec: string;
}

/** A private link that lets the EU importer see a declared shipment. */
export interface ShipmentShare {
  id: string;
  declaration_id: string;
  recipient_name: string;
  recipient_email: string | null;
  created_by_name: string | null;
  created_at: string;
  expires_at: string;
  revoked_at: string | null;
  view_count: number;
  last_viewed_at: string | null;
  buyer_company: string | null;
  buyer_dds_reference: string | null;
  buyer_dds_verification_number: string | null;
  buyer_submitted_at: string | null;
  url: string | null;
}

/** What the buyer sees on /share/[token]. */
export interface SharedShipment {
  recipient_name: string;
  exporter: string | null;
  expires_at: string;
  declaration: { version: number; declared_at: string; declared_by: string | null; readiness_score: number; dds_reference: string | null };
  buyer_reply: { company: string | null; dds_reference: string | null; dds_verification_number: string | null; submitted_at: string | null };
  eu_geojson_check: GeoReport;
  evidence_pack: EvidencePack;
}

// --- Due diligence statements (one DDS covering many declared shipments) -----

export type DdsState = "active" | "expiring" | "exhausted" | "expired" | "withdrawn";
export type DdsOperatorRole = "importer" | "exporter" | "trader" | "other";

export interface DdsAllocation {
  id: string;
  shipment_id: string;
  shipment_reference: string | null;
  shipment_declaration_id: string;
  declaration_version: number | null;
  quantity_kg: number;
  created_by_name: string | null;
  created_at: string;
  released_at: string | null;
  released_by_name: string | null;
  released_reason: string | null;
}

export interface DdsStatement {
  id: string;
  reference_number: string;
  verification_number: string | null;
  operator_name: string | null;
  operator_role: DdsOperatorRole;
  commodity: string;
  declared_quantity_kg: number;
  allocated_kg: number;
  remaining_kg: number;
  submitted_on: string;
  covers_until: string;
  days_left: number;
  state: DdsState;
  shipment_count: number;
  notes: string | null;
  created_by_name: string | null;
  created_at: string;
  withdrawn_at: string | null;
  withdrawn_by_name: string | null;
  withdrawn_reason: string | null;
}

export interface DdsStatementDetail extends DdsStatement {
  allocations: DdsAllocation[];
}

export type OrganizationType = "exporter" | "cooperative" | "aggregator" | "processor" | "importer" | "trader" | "other";
export type VerificationStatus = "unverified" | "pending" | "verified" | "rejected";

export interface OrganizationProfile {
  id: string;
  name: string;
  organization_type: OrganizationType;
  organization_type_label: string;
  country_code: string | null;
  verification_status: VerificationStatus;
}

export interface Partner {
  id: string;
  name: string;
  organization_type: OrganizationType;
  organization_type_label: string;
  country_code: string | null;
  verification_status: VerificationStatus;
}

export type RelationshipStatus = "invited" | "active" | "declined" | "cancelled" | "ended";
export type Side = "supplier" | "buyer";

export interface Relationship {
  id: string;
  status: RelationshipStatus;
  my_side: Side;
  partner: Partner | null;
  commodities: string[];
  message: string | null;
  invite_email: string | null;
  invited_by_name: string;
  invited_by_my_organization: boolean;
  created_at: string | null;
  responded_at: string | null;
  responded_by_name: string | null;
  ended_at: string | null;
  ended_by_name: string | null;
  end_reason: string | null;
}

export interface IncomingInvitation {
  id: string;
  from_organization: Partner;
  my_side: Side;
  commodities: string[];
  message: string | null;
  invited_by_name: string;
  created_at: string | null;
  expires_at: string | null;
}

export interface RelationshipInviteResult {
  relationship: Relationship;
  email_sent: boolean;
  invite_url: string | null;
}

export interface MembershipInvitation {
  id: string;
  organization_id: string;
  organization_name: string;
  role: Role;
  role_label: string;
  created_at: string | null;
}

/** A connected buyer who may open one declared shipment. */
export interface ShipmentGrant {
  id: string;
  shipment_id: string;
  buyer: Partner;
  include_documents: boolean;
  show_producer_names: boolean;
  granted_by_name: string;
  granted_at: string | null;
  from_link: boolean;
  revoked_at: string | null;
  revoked_by_name: string | null;
  revoke_reason: string | null;
  view_count: number;
  last_viewed_at: string | null;
  buyer_dds_reference: string | null;
  buyer_dds_verification_number: string | null;
  buyer_submitted_at: string | null;
  buyer_submitted_by_name: string | null;
}

export interface BuyerSupplier {
  relationship_id: string;
  supplier: Partner;
  commodities: string[];
  connected_since: string | null;
  shipment_count: number;
}

export interface BuyerShipment {
  grant_id: string;
  supplier: Partner;
  reference: string | null;
  commodity: string | null;
  net_mass_kg: number | null;
  declaration_version: number;
  declared_at: string | null;
  granted_at: string | null;
  include_documents: boolean;
  show_producer_names: boolean;
  my_dds_reference: string | null;
}

export interface BuyerShipmentDetail {
  grant_id: string;
  supplier: Partner;
  declaration: { version: number; declared_at: string | null; declared_by: string | null; readiness_score: number };
  my_reply: { dds_reference: string | null; dds_verification_number: string | null; submitted_at: string | null; submitted_by: string | null };
  eu_geojson_check: GeoReport | null;
  evidence_pack: EvidencePack & { shared_view?: { producer_names: string; documents: string } };
}

export type TransformationKind = "split" | "merge" | "process" | "transit_loss";

export interface LineageBatch {
  id: string;
  label: string | null;
  quantity_kg: number;
  status: BatchStatus | null;
  visible: boolean;
}

export interface Transformation {
  id: string;
  kind: TransformationKind;
  input_kg: number;
  output_kg: number;
  loss_kg: number;
  loss_percent: number;
  note: string | null;
  created_by_name: string;
  created_at: string | null;
  inputs: LineageBatch[];
  outputs: LineageBatch[];
}

export type TransferStatus = "proposed" | "accepted" | "rejected" | "cancelled";

export interface CustodyTransfer {
  id: string;
  batch_id: string;
  batch_label: string | null;
  direction: "outgoing" | "incoming";
  partner: Partner;
  sent_kg: number;
  received_kg: number | null;
  status: TransferStatus;
  note: string | null;
  proposed_by_name: string;
  proposed_at: string | null;
  responded_by_name: string | null;
  responded_at: string | null;
  response_note: string | null;
  received_batch_id: string | null;
  farm_count: number;
}

export interface BatchLineage {
  batch_id: string;
  made_by: Transformation | null;
  used_in: Transformation | null;
  transfers: CustodyTransfer[];
}

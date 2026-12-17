// Typed client for the FastAPI backend (same origin in production, proxied in dev).

export type Status = "supported" | "partially_supported" | "unsupported" | "contradicted" | "needs_review"

export interface Evidence { source_id: string; source_type: string; text: string; meta?: Record<string, string> }
export interface Calculation {
  calculation_id: string; policy: string; currency: string; direction: string
  count: number; amount: string; transaction_ids: string[]
}
export interface ReviewItem { item_id: string; kind: string; question: string; evidence_ids: string[]; reason: string }
export interface TimelineEntry {
  position: number; source_id: string; date: string; timestamp: string; precision: string
  direction: string; amount: string; currency: string; counterparty: string; status: string
  status_label: string; related_transaction_id: string; in_totals: boolean; order_uncertain: boolean
  instrument?: string; channel?: string; location?: string
}
export interface Claim {
  claim_id: string; section: string; text: string; claim_type: string; evidence_ids: string[]
  status: Status; issues: string[]; review: string; review_comment: string
}
export interface Draft {
  draft_id: string; case_id: string; system: string; version: number; created_at: string
  claims: Claim[]; review_items: ReviewItem[]; calculations: Calculation[]; timeline: TimelineEntry[]
  packet_ids: string[]; omitted_evidence: string[]; model: string; prompt_hash: string
  repaired: boolean; fallback: boolean; errors: string[]; latency_s: number; llm_calls: number
  status_counts: Record<Status, number>; parent_version: number | null; reviewer: string; label: string
  versions?: number[]
  narrative_paragraphs: { heading: string; claim_ids: string[] }[]
}
export interface CaseSummary { case_id: string; title: string; stratum: string }
export interface CaseDetail {
  case_id: string; evidence: Evidence[]; calculations: Calculation[]
  timeline: TimelineEntry[]; review_items: ReviewItem[]
}
export interface Score {
  material_claims: number; supported_rate: number | null; citation_coverage: number | null
  citation_validity: number | null; numeric_accuracy: number | null; gold_evidence_coverage: number | null
  gap_tp: number; gap_fp: number; gap_fn: number; conflict_tp: number; conflict_fp: number; conflict_fn: number
  prohibited_language: number; unsupported_inference_hits: number; aggregates_correct: boolean | null
  unsupported_or_contradicted: number; latency_s: number; llm_calls: number
}
export interface GoldComparison {
  annotation_status: string; note: string
  required_facts: { id: string; statement: string; evidence_ids: string[]; found: boolean; missing_ids: string[]; claim_ids: string[] }[]
  totals: { currency: string; direction: string; expected: string; computed: string | null; match: boolean; stated_in_claims: string[] }[]
  open_questions: { id: string; text: string; evidence_ids: string[]; found: boolean; claim_id: string | null }[]
  extra_open_questions: { claim_id: string; text: string }[]
  conflicts: { id: string; text: string; evidence_ids: string[]; found: boolean; claim_id: string | null }[]
  extra_conflicts: { claim_id: string; text: string }[]
  forbidden_statements: { statement: string; violated: boolean; claim_ids: string[] }[]
}
export interface CompareResult { system: string; source: string; draft: Draft; score: Score; comparison: GoldComparison }
export interface AskResult {
  answer: string | null; evidence: { source_id: string; source_type: string; text: string; distance: number }[]
  cited_ids: string[]; invalid_citations: string[]; uncited_sentences: number
  llm: string; error: string | null; latency_s: number; label: string
}
export interface SavedDraft { draft_id: string; system: string; versions: number[]; created_at: string }
export interface ReviewChange {
  claim_id: string; text?: string; evidence_ids?: string[]; decision?: string; comment?: string
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error((data as { detail?: string }).detail || res.statusText)
  return data as T
}
const post = <T,>(url: string, body: unknown) =>
  request<T>(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })

const enc = encodeURIComponent

export const api = {
  status: () => request<{ llm_configured: boolean; provider: string; model: string }>("/api/status"),
  systems: () => request<Record<string, string>>("/api/systems"),
  cases: () => request<CaseSummary[]>("/api/cases"),
  caseDetail: (id: string) => request<CaseDetail>(`/api/cases/${enc(id)}`),
  drafts: (caseId: string) => request<SavedDraft[]>(`/api/drafts?case_id=${enc(caseId)}`),
  draft: (caseId: string, draftId: string, version?: number) =>
    request<Draft>(`/api/drafts/${enc(caseId)}/${enc(draftId)}${version ? `?version=${version}` : ""}`),
  generate: (caseId: string, system: string) => post<Draft>("/api/drafts", { case_id: caseId, system }),
  review: (d: Draft, reviewer: string, changes: ReviewChange[]) =>
    post<Draft>(`/api/drafts/${enc(d.case_id)}/${enc(d.draft_id)}/review`, { base_version: d.version, reviewer, changes }),
  gold: (d: Draft) =>
    request<{ comparison: GoldComparison; score: Score }>(`/api/drafts/${enc(d.case_id)}/${enc(d.draft_id)}/gold?version=${d.version}`),
  compare: (caseId: string, systems: string[], regenerate = false) =>
    post<{ results: CompareResult[]; errors: Record<string, string> }>("/api/compare", { case_id: caseId, systems, regenerate }),
  ask: (caseId: string, question: string, topK: number) =>
    post<AskResult>("/api/ask", { case_id: caseId, question, top_k: topK }),
  exportUrl: (d: Draft, kind: "md" | "json") =>
    `/api/drafts/${enc(d.case_id)}/${enc(d.draft_id)}/export.${kind}?version=${d.version}`,
}

export const SECTION_TITLES: Record<string, string> = {
  reason_for_review: "Reason for review",
  customer_profile: "Customer and account",
  chronological_activity: "Transaction activity",
  activity_totals: "Completed activity totals",
  recorded_actions: "Investigator observations and actions",
  review_conclusion: "Documented outcome or follow-up",
  unresolved_information: "Open questions and conflicts",
  narrative: "Narrative",
}

export const DRAFT_METHODS: Record<string, { name: string; description: string }> = {
  B0: { name: "Rules-based template", description: "Builds a draft from case records and calculated totals using fixed rules. Runs without a language model." },
  B1: { name: "AI with full case", description: "Gives the language model all case source records and asks it to write a cited draft." },
  B2: { name: "AI with evidence search", description: "Searches the selected case and gives the language model the most relevant records. This is basic retrieval-augmented generation (RAG)." },
  P: { name: "AI with evidence checks", description: "Combines structured case facts, calculated totals and relevant notes. Checks individual statements and citations, tries one repair when needed, and can fall back to the template." },
}

export const methodName = (code: string) => DRAFT_METHODS[code]?.name ?? code

export const pct = (v: number | null | undefined) => (v == null ? "n/a" : `${Math.round(v * 100)}%`)
export const money = (currency: string, amount: string) =>
  `${currency} ${Number(amount).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`

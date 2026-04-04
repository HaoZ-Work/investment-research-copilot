export type RoleProfile = 'financial_researcher' | 'financial_data_engineer'
export type PromptKind = 'role_prompt' | 'task_template'

export interface Task {
  id: string
  title: string
  description: string
  role_profile: RoleProfile
  status: 'pending' | 'running' | 'completed' | 'failed'
  created_at: string
}

export interface AgentRun {
  id: string
  task_id: string
  status: 'pending' | 'running' | 'awaiting_approval' | 'completed' | 'failed'
  prompt_version_id: string | null
  rendered_prompt: string | null
  final_summary: string | null
  created_at: string
  completed_at: string | null
}

export interface ToolCall {
  id: string
  run_id: string
  tool_name: string
  input: Record<string, unknown>
  output: Record<string, unknown> | null
  status: 'pending' | 'running' | 'completed' | 'failed' | 'blocked'
  requires_approval: boolean
  started_at: string
  ended_at: string | null
}

export interface ApprovalRequest {
  id: string
  run_id: string
  tool_call_id: string | null
  action_type: string
  payload: Record<string, unknown>
  status: 'pending' | 'approved' | 'rejected'
  decided_by: string | null
  decided_at: string | null
  created_at: string
}

export interface PromptTemplate {
  id: string
  name: string
  task_type: string
  prompt_kind: PromptKind
  description: string | null
  created_at: string
}

export interface PromptVersion {
  id: string
  template_id: string
  version: number
  content: string
  is_active: boolean
  created_at: string
}

export interface DemoPrice {
  date: string
  ticker: string
  close: number
  returns: number
  pnl: number
}

export interface KnowledgeDocument {
  id: string
  title: string
  content_md: string
  role_profile: RoleProfile
  knowledge_scope: string
  tags: string[]
  status: 'draft' | 'published'
  created_at: string
  updated_at: string
  indexed_at: string | null
}

export interface KnowledgeSearchHit {
  document_id: string
  document_title: string
  role_profile: RoleProfile
  knowledge_scope: string
  chunk_index: number
  chunk_text: string
  score: number
  embedding_provider: string
  embedding_model: string
}

export interface KnowledgeSearchResponse {
  query: string
  role_profile: RoleProfile
  knowledge_scope: string | null
  embedding_provider: string
  embedding_model: string
  hits: KnowledgeSearchHit[]
}

export interface PromptSuggestion {
  template_id: string
  role_profile: RoleProfile
  title: string
  description: string | null
  content: string
  version_id: string
  version: number
}

export interface DatasetCatalogSummary {
  table_name: string
  display_name: string
  description: string
  owner_role: RoleProfile | string
  business_domain: string
  row_count: number
  latest_date: string | null
  freshness_status: string
  days_since_update: number | null
}

export interface DatasetColumn {
  name: string
  type: string
  nullable: boolean
  default: string | null
  description: string | null
}

export interface TickerCoverage {
  ticker: string
  days: number
  from_date: string | null
  to_date: string | null
  coverage_pct: number | null
  missing_count: number | null
  anomaly_count: number | null
}

// Prompt Eval
export interface BenchmarkTask {
  id: string
  title: string
  input_text: string
  role_profile: string
  notes: string | null
  created_at: string
}

export interface EvalRunItem {
  id: string
  eval_run_id: string
  benchmark_task_id: string | null
  benchmark_task_title?: string | null
  prompt_version_id: string
  run_id: string | null
  tool_call_count: number | null
  tool_success_rate: number | null
  final_summary_length: number | null
  task_completed: boolean | null
  duration_seconds: number | null
  status: 'pending' | 'running' | 'completed' | 'failed'
  error: string | null
  tool_names: string[]
  final_summary: string | null
}

export interface EvalRun {
  id: string
  name: string
  eval_type: 'role_prompt' | 'task_template'
  version_a_id: string
  version_b_id: string
  status: 'pending' | 'running' | 'completed' | 'failed'
  created_at: string
  completed_at: string | null
  items: EvalRunItem[]
}

export interface DatasetProfile {
  table_name: string
  display_name: string
  description: string
  owner_role: RoleProfile | string
  business_domain: string
  default_time_column: string
  default_entity_column: string
  row_count: number
  latest_date: string | null
  freshness_status: string
  days_since_update: number | null
  stale_threshold_days: number | null
  columns: DatasetColumn[]
  ticker_coverage: TickerCoverage[]
  sample_rows: Record<string, unknown>[]
  data_quality_summary: {
    missing_dates_total?: number
    anomaly_count_total?: number
    notes?: string[]
  }
}

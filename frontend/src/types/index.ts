export type RoleProfile = 'financial_researcher' | 'financial_data_engineer'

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

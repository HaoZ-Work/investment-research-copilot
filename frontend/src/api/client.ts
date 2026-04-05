import axios from 'axios'
import type {
  Task, AgentRun, ToolCall, ApprovalRequest,
  BenchmarkTask,
  DemoPrice,
  DatasetCatalogSummary,
  DatasetProfile,
  EvalRun,
  KnowledgeDocument,
  KnowledgeSearchResponse,
  PromptKind,
  PromptSuggestion,
  PromptTemplate,
  PromptVersion,
  RoleProfile,
} from '../types'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  headers: {
    'Content-Type': 'application/json',
    ...(import.meta.env.VITE_DEMO_KEY ? { 'X-Demo-Key': import.meta.env.VITE_DEMO_KEY } : {}),
  },
})

// Tasks
export const createTask = (data: { title: string; description: string; role_profile: RoleProfile }) =>
  api.post<Task>('/tasks', data).then(r => r.data)

export const listTasks = () =>
  api.get<Task[]>('/tasks').then(r => r.data)

export const getTask = (id: string) =>
  api.get<Task>(`/tasks/${id}`).then(r => r.data)

export const runTask = (taskId: string) =>
  api.post<AgentRun>(`/tasks/${taskId}/run`).then(r => r.data)

export const deleteTask = (taskId: string) =>
  api.delete(`/tasks/${taskId}`)

// Runs
export const getRun = (runId: string) =>
  api.get<AgentRun>(`/runs/${runId}`)
    .then(r => r.data)
    .catch(error => {
      if (error.response?.status === 404) {
        return api.get<AgentRun>(`/tasks/${runId}/latest-run`).then(r => r.data)
      }
      throw error
    })

export const getRunToolCalls = (runId: string) =>
  api.get<ToolCall[]>(`/runs/${runId}/tool-calls`).then(r => r.data)

// Approvals
export const listApprovals = (status = 'pending') =>
  api.get<ApprovalRequest[]>('/approvals', { params: { status } }).then(r => r.data)

export const approveRequest = (id: string) =>
  api.post<ApprovalRequest>(`/approvals/${id}/approve`, { decided_by: 'user' }).then(r => r.data)

export const rejectRequest = (id: string) =>
  api.post<ApprovalRequest>(`/approvals/${id}/reject`, { decided_by: 'user' }).then(r => r.data)

// Prompts
export const listPromptTemplates = (params?: { prompt_kind?: PromptKind; task_type?: RoleProfile }) =>
  api.get<PromptTemplate[]>('/prompts', { params }).then(r => r.data)

export const createPromptTemplate = (data: {
  name: string
  task_type: RoleProfile
  prompt_kind: PromptKind
  description?: string
}) => api.post<PromptTemplate>('/prompts', data).then(r => r.data)

export const getPromptVersions = (templateId: string) =>
  api.get<PromptVersion[]>(`/prompts/${templateId}/versions`).then(r => r.data)

export const createPromptVersion = (templateId: string, content: string) =>
  api.post<PromptVersion>(`/prompts/${templateId}/versions`, { content }).then(r => r.data)

export const activatePromptVersion = (templateId: string, versionId: string) =>
  api.post<PromptVersion>(`/prompts/${templateId}/versions/${versionId}/activate`).then(r => r.data)

export const listTaskSuggestions = (roleProfile: RoleProfile) =>
  api.get<PromptSuggestion[]>('/prompts/task-suggestions', {
    params: { role_profile: roleProfile },
  }).then(r => r.data)

// Providers
export const listProviders = () =>
  api.get<Array<{name: string; display_name: string; model: string; api: string; active: boolean}>>('/providers').then(r => r.data)

export const selectProvider = (name: string) =>
  api.post<{active: string; model: string}>('/providers/select', { name }).then(r => r.data)

// Data
export const getPrices = (ticker: string, days = 30) =>
  api.get<DemoPrice[]>('/data/prices', { params: { ticker, days } }).then(r => r.data)

export const listTickers = () =>
  api.get<string[]>('/data/tickers').then(r => r.data)

// Data Catalog
export const listCatalogTables = () =>
  api.get<DatasetCatalogSummary[]>('/catalog/tables').then(r => r.data)

export const getCatalogTable = (tableName: string) =>
  api.get<DatasetProfile>(`/catalog/tables/${tableName}`).then(r => r.data)

export const runCatalogProfile = (tableName: string) =>
  api.post<DatasetProfile>(`/catalog/tables/${tableName}/profile`).then(r => r.data)

// Knowledge docs
export const listKnowledgeDocuments = (params?: {
  role_profile?: RoleProfile
  knowledge_scope?: string
  status?: 'draft' | 'published'
}) => api.get<KnowledgeDocument[]>('/knowledge/docs', { params }).then(r => r.data)

export const createKnowledgeDocument = (data: {
  title: string
  content_md: string
  role_profile: RoleProfile
  knowledge_scope: string
  tags: string[]
  status: 'draft' | 'published'
}) => api.post<KnowledgeDocument>('/knowledge/docs', data).then(r => r.data)

export const updateKnowledgeDocument = (
  documentId: string,
  data: {
    title: string
    content_md: string
    role_profile: RoleProfile
    knowledge_scope: string
    tags: string[]
    status: 'draft' | 'published'
  },
) => api.put<KnowledgeDocument>(`/knowledge/docs/${documentId}`, data).then(r => r.data)

export const publishKnowledgeDocument = (documentId: string) =>
  api.post<KnowledgeDocument>(`/knowledge/docs/${documentId}/publish`).then(r => r.data)

export const deleteKnowledgeDocument = (documentId: string) =>
  api.delete(`/knowledge/docs/${documentId}`)

export const reindexKnowledgeDocuments = () =>
  api.post<{ status: string; chunk_count: number }>('/knowledge/reindex').then(r => r.data)

export const searchKnowledge = (data: {
  query: string
  role_profile: RoleProfile
  knowledge_scope?: string | null
  top_k?: number
}) => api.post<KnowledgeSearchResponse>('/knowledge/search', data).then(r => r.data)

// Prompt Eval
export const listBenchmarkTasks = () =>
  api.get<BenchmarkTask[]>('/eval/benchmark-tasks').then(r => r.data)

export const createEvalRun = (data: {
  name: string
  eval_type: 'role_prompt' | 'task_template'
  version_a_id: string
  version_b_id: string
}) => api.post<EvalRun>('/eval/runs', data).then(r => r.data)

export const listEvalRuns = () =>
  api.get<EvalRun[]>('/eval/runs').then(r => r.data)

export const getEvalRun = (id: string) =>
  api.get<EvalRun>(`/eval/runs/${id}`).then(r => r.data)

export const deleteEvalRun = (id: string) =>
  api.delete(`/eval/runs/${id}`)

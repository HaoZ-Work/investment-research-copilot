import axios from 'axios'
import type {
  Task, AgentRun, ToolCall, ApprovalRequest,
  PromptTemplate, PromptVersion, DemoPrice, RoleProfile,
} from '../types'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || '/api',
  headers: { 'Content-Type': 'application/json' },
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
export const listPromptTemplates = () =>
  api.get<PromptTemplate[]>('/prompts').then(r => r.data)

export const getPromptVersions = (templateId: string) =>
  api.get<PromptVersion[]>(`/prompts/${templateId}/versions`).then(r => r.data)

export const activatePromptVersion = (templateId: string, versionId: string) =>
  api.post<PromptVersion>(`/prompts/${templateId}/versions/${versionId}/activate`).then(r => r.data)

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

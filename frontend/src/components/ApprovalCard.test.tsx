import { describe, it, expect, vi, beforeEach } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import ApprovalCard from './ApprovalCard'
import type { ApprovalRequest } from '../types'

// Mock the API client so no real HTTP calls are made
vi.mock('../api/client', () => ({
  approveRequest: vi.fn(),
  rejectRequest: vi.fn(),
}))

import { approveRequest, rejectRequest } from '../api/client'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function renderWithQuery(ui: React.ReactElement) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  return render(
    <QueryClientProvider client={qc}>{ui}</QueryClientProvider>
  )
}

const pendingApproval: ApprovalRequest = {
  id: 'approval-123',
  run_id: 'run-456',
  tool_call_id: 'tc-789',
  action_type: 'write_code',
  payload: { file_path: 'report.py', content: '# report' },
  status: 'pending',
  decided_by: null,
  decided_at: null,
  created_at: '2026-04-04T08:00:00Z',
}

const approvedApproval: ApprovalRequest = {
  ...pendingApproval,
  status: 'approved',
  decided_by: 'test_user',
  decided_at: '2026-04-04T08:05:00Z',
}

const rejectedApproval: ApprovalRequest = {
  ...pendingApproval,
  status: 'rejected',
  decided_by: 'admin',
  decided_at: '2026-04-04T08:05:00Z',
}

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

describe('ApprovalCard', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders pending approval with action type and buttons', () => {
    renderWithQuery(<ApprovalCard approval={pendingApproval} />)

    expect(screen.getByText('Approval Required')).toBeInTheDocument()
    expect(screen.getByText('write_code')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /approve/i })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /reject/i })).toBeInTheDocument()
  })

  it('does not show decided badge for pending approval', () => {
    renderWithQuery(<ApprovalCard approval={pendingApproval} />)
    expect(screen.queryByText(/approved by/i)).not.toBeInTheDocument()
    expect(screen.queryByText(/rejected by/i)).not.toBeInTheDocument()
  })

  it('shows approved badge and hides buttons when approved', () => {
    renderWithQuery(<ApprovalCard approval={approvedApproval} />)

    expect(screen.getByText(/approved by test_user/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /approve/i })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /reject/i })).not.toBeInTheDocument()
  })

  it('shows rejected badge when rejected', () => {
    renderWithQuery(<ApprovalCard approval={rejectedApproval} />)
    expect(screen.getByText(/rejected by admin/i)).toBeInTheDocument()
  })

  it('calls approveRequest with correct id on approve click', async () => {
    const user = userEvent.setup()
    vi.mocked(approveRequest).mockResolvedValue(approvedApproval)

    renderWithQuery(<ApprovalCard approval={pendingApproval} />)
    await user.click(screen.getByRole('button', { name: /approve/i }))

    expect(approveRequest).toHaveBeenCalledWith('approval-123')
    expect(approveRequest).toHaveBeenCalledTimes(1)
  })

  it('calls rejectRequest with correct id on reject click', async () => {
    const user = userEvent.setup()
    vi.mocked(rejectRequest).mockResolvedValue(rejectedApproval)

    renderWithQuery(<ApprovalCard approval={pendingApproval} />)
    await user.click(screen.getByRole('button', { name: /reject/i }))

    expect(rejectRequest).toHaveBeenCalledWith('approval-123')
    expect(rejectRequest).toHaveBeenCalledTimes(1)
  })

  it('shows loading text while approve mutation is pending', async () => {
    const user = userEvent.setup()
    // Never resolves — simulates in-flight request
    vi.mocked(approveRequest).mockReturnValue(new Promise(() => {}))

    renderWithQuery(<ApprovalCard approval={pendingApproval} />)
    await user.click(screen.getByRole('button', { name: /approve/i }))

    expect(await screen.findByText(/approving/i)).toBeInTheDocument()
  })

  it('shows error message when approve fails', async () => {
    const user = userEvent.setup()
    vi.mocked(approveRequest).mockRejectedValue(new Error('500'))

    renderWithQuery(<ApprovalCard approval={pendingApproval} />)
    await user.click(screen.getByRole('button', { name: /approve/i }))

    expect(await screen.findByText(/action failed/i)).toBeInTheDocument()
  })

  it('renders payload as JSON in a pre block', () => {
    renderWithQuery(<ApprovalCard approval={pendingApproval} />)
    const pre = document.querySelector('pre')
    expect(pre).not.toBeNull()
    expect(pre!.textContent).toContain('report.py')
  })
})

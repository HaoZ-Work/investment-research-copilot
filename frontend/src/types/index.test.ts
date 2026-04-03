import { describe, expect, it } from 'vitest'

import type { Task } from './index'

describe('Task type contract', () => {
  it('accepts the API task shape used by the workspace UI', () => {
    const task: Task = {
      id: 'task-1',
      title: 'Research MSFT',
      description: 'Analyze earnings',
      role_profile: 'financial_researcher',
      status: 'pending',
      created_at: '2026-04-03T00:00:00Z',
    }

    expect(task.status).toBe('pending')
    expect(task.title).toBe('Research MSFT')
  })
})

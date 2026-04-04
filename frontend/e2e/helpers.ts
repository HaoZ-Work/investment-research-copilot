import type { APIRequestContext, Page } from '@playwright/test'

export const apiBaseURL = process.env.PLAYWRIGHT_API_URL || 'http://100.104.253.32:8010'

export async function selectE2EMockProvider(request: APIRequestContext) {
  const response = await request.post(`${apiBaseURL}/providers/select`, {
    data: { name: 'e2e-mock' },
  })
  if (!response.ok()) {
    throw new Error(`Failed to select e2e-mock provider: ${response.status()}`)
  }
}

export async function clearPendingApprovals(request: APIRequestContext) {
  const response = await request.get(`${apiBaseURL}/approvals?status=pending`)
  if (!response.ok()) {
    throw new Error(`Failed to list pending approvals: ${response.status()}`)
  }
  const approvals = await response.json() as Array<{ id: string }>
  for (const approval of approvals) {
    await request.post(`${apiBaseURL}/approvals/${approval.id}/reject`, {
      data: { decided_by: 'playwright-setup' },
    })
  }
}

export async function gotoApp(page: Page, path: string) {
  await page.goto(path, { waitUntil: 'networkidle' })
}

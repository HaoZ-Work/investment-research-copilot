import { expect, test } from '@playwright/test'

import { clearPendingApprovals, gotoApp, selectE2EMockProvider } from './helpers'

test.beforeEach(async ({ request }) => {
  await selectE2EMockProvider(request)
  await clearPendingApprovals(request)
})

test('runs a deterministic workspace task and renders final summary', async ({ page }) => {
  const taskTitle = `Playwright workspace smoke ${Date.now()}`

  await gotoApp(page, '/')
  await expect(page.getByRole('heading', { name: /An agentic copilot/i })).toBeVisible()

  await page.getByRole('link', { name: 'Launch Workspace' }).click()
  await expect(page).toHaveURL(/\/workspace$/)

  await page.getByPlaceholder('Task title...').fill(taskTitle)
  await page
    .getByPlaceholder('Describe what the agent should research or analyze...')
    .fill('workspace e2e smoke final summary')

  await page.getByRole('button', { name: 'Run Agent' }).click()

  await expect(page.getByRole('heading', { name: 'Task Result Preview' })).toBeVisible()
  await expect(page.getByText('Final Summary').last()).toBeVisible()
  await expect(page.getByText('E2E mock run completed successfully')).toBeVisible()
  await expect(page.getByText(taskTitle, { exact: true })).toBeVisible()
})

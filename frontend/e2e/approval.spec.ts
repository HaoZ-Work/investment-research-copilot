import { expect, test } from '@playwright/test'

import { clearPendingApprovals, gotoApp, selectE2EMockProvider } from './helpers'

test.beforeEach(async ({ request }) => {
  await selectE2EMockProvider(request)
  await clearPendingApprovals(request)
})

test('blocks a write tool call, lets the user approve, and completes the run', async ({ page }) => {
  const taskTitle = `Playwright approval e2e ${Date.now()}`

  await gotoApp(page, '/workspace')
  await page.getByRole('button', { name: 'Financial Data Engineer' }).click()
  await page.getByPlaceholder('Task title...').fill(taskTitle)
  await page
    .getByPlaceholder('Describe what the agent should research or analyze...')
    .fill('approval e2e insert_price_data')

  await page.getByRole('button', { name: 'Run Agent' }).click()

  await expect(page.getByText('Approval Required')).toBeVisible()
  await expect(page.getByText('write_db')).toBeVisible()

  await page.getByRole('button', { name: 'Approve' }).click()

  await expect(page.getByText('Approved write operation completed')).toBeVisible()
  await expect(page.getByText(taskTitle)).toBeVisible()
})

import { expect, test } from '@playwright/test'

import { clearPendingApprovals, gotoApp, selectE2EMockProvider } from './helpers'

test.beforeEach(async ({ request }) => {
  await selectE2EMockProvider(request)
  await clearPendingApprovals(request)
})

test('publishes a knowledge document, searches it, and pre-fills a catalog task', async ({ page }) => {
  const docTitle = `Playwright knowledge doc ${Date.now()}`
  const docBody = `# ${docTitle}\n\nPlaywright retrieval guidance for deterministic search coverage.`

  await gotoApp(page, '/knowledge')
  await expect(page.getByRole('heading', { name: 'Knowledge Docs' })).toBeVisible()

  await page.getByRole('button', { name: 'New Document' }).click()
  await page.getByPlaceholder('Document title...').fill(docTitle)
  await page.getByPlaceholder('Write Markdown knowledge content...').fill(docBody)
  await page.getByRole('button', { name: 'Save' }).click()
  await expect(page.getByRole('button', { name: new RegExp(docTitle) })).toBeVisible()

  await page.getByRole('button', { name: 'Publish & Reindex' }).click()
  await expect(page.getByRole('button', { name: new RegExp(docTitle) })).toBeVisible()

  await page.getByPlaceholder('Ask a knowledge question...').fill('Playwright retrieval guidance')
  await page.getByRole('button', { name: 'Search', exact: true }).click()
  await expect(page.getByText('Embedding index:')).toBeVisible()
  await expect(page.getByText(docTitle).last()).toBeVisible()

  await gotoApp(page, '/catalog')
  await expect(page.getByRole('heading', { name: 'Data Catalog' })).toBeVisible()
  await expect(page.getByRole('button', { name: /Demo Prices\s+demo_prices/ })).toBeVisible()

  await page.getByRole('button', { name: 'Ask Agent' }).click()
  await expect(page).toHaveURL(/\/workspace$/)
  await expect(page.getByPlaceholder('Task title...')).toHaveValue('demo_prices data quality review')
  await expect(page.getByPlaceholder('Describe what the agent should research or analyze...')).toHaveValue(
    /Review the demo_prices dataset/,
  )
})

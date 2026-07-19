import { test, expect } from '@playwright/test'

/**
 * This is the product's core claim (PRODUCT_PLAN.md §1, §3.1, §7): the site
 * never makes a network request off its own origin. We collect every request
 * fired during the initial load and while navigating across all three M0
 * routes, then assert every single one resolves to the same origin the page
 * was served from.
 */
test('every network request during load and navigation stays same-origin', async ({
  page,
}) => {
  const requestUrls: string[] = []
  page.on('request', (req) => {
    requestUrls.push(req.url())
  })

  await page.goto('/')
  await page.waitForLoadState('networkidle')
  await expect(page.locator('h1')).toBeVisible()

  await page.getByRole('link', { name: 'Start sorting' }).click()
  await expect(page).toHaveURL(/#app$/)
  await page.waitForLoadState('networkidle')

  await page.getByRole('navigation', { name: 'Primary' }).getByRole('link', { name: 'Help' }).click()
  await expect(page).toHaveURL(/#help$/)
  await page.waitForLoadState('networkidle')

  await page.getByRole('link', { name: 'Cara Cánach' }).click()
  await page.waitForLoadState('networkidle')

  // Sanity check: the test actually observed traffic (the initial document,
  // bundle, CSS, favicon, ...) — an empty list would make the assertion
  // below vacuously true and worthless.
  expect(requestUrls.length).toBeGreaterThan(0)

  const pageOrigin = new URL(page.url()).origin
  for (const url of requestUrls) {
    if (url.startsWith('data:') || url.startsWith('blob:')) continue
    expect(new URL(url).origin, `request to ${url} must be same-origin`).toBe(pageOrigin)
  }
})

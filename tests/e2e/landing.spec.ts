import { test, expect } from '@playwright/test'

test('landing renders with the H1 and footer links', async ({ page }) => {
  await page.goto('/')

  await expect(page).toHaveTitle(/sort your statements for the accountant/i)
  await expect(page.locator('h1')).toHaveText(/sort your statements for the accountant/i)

  const footer = page.locator('footer.site-footer')
  await expect(footer.getByRole('link', { name: 'Source on GitHub' })).toHaveAttribute(
    'href',
    'https://github.com/ChrisMac860/cara-canach',
  )
  await expect(footer.getByRole('link', { name: 'Buy me a coffee' })).toHaveAttribute(
    'href',
    'https://buymeacoffee.com/christopheosp',
  )
  await expect(footer).toContainText('A sorting tool, not tax advice.')
})

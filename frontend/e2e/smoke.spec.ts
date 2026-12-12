import { test, expect } from '@playwright/test';

// Credentials of an account on the backend under test. Set E2E_EMAIL and
// E2E_PASSWORD; the defaults match the documented demo administrator.
const EMAIL = process.env.E2E_EMAIL ?? 'admin@trafficvision.ai';
const PASSWORD = process.env.E2E_PASSWORD ?? 'AdminPass123!';

test('sign in, see the live dashboard and the traffic map', async ({ page }) => {
  await page.goto('/login');
  await page.fill('input[type="email"]', EMAIL);
  await page.fill('input[type="password"]', PASSWORD);
  await page.click('button[type="submit"]');

  await expect(page).toHaveURL(/\/dashboard|^\/$/);
  await expect(page).toHaveTitle(/Dashboard \| Traffic Vision AI/);

  // Feed status in the header: live (simulation or TomTom), delayed, or waiting.
  await expect(
    page.getByText(/Live Simulation|Live traffic|Traffic feed delayed|Traffic Feed: Simulation|Traffic feed: TomTom/).first(),
  ).toBeVisible();
  // The network status board.
  await expect(page.getByRole('region', { name: 'Network status board' })).toBeVisible();

  await page.goto('/traffic');
  await expect(page.locator('.maplibregl-canvas').first()).toBeVisible();
});

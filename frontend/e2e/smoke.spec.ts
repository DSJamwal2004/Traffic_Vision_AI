import { test, expect } from '@playwright/test';

test('login and view dashboard', async ({ page }) => {
  await page.goto('/login');

  // Fill in login credentials
  await page.fill('input[type="email"]', 'admin@trafficvision.ai');
  await page.fill('input[type="password"]', 'AdminPass123!');
  
  // Submit login form
  await page.click('button[type="submit"]');

  // Wait for navigation to dashboard
  await expect(page).toHaveURL(/\/dashboard|^\/$/);

  // Verify dashboard element
  await expect(page.locator('text=Traffic Feed: Simulation').first()).toBeVisible();

  // Go to traffic map
  await page.goto('/traffic');
  
  // Basic check for map container (using standard maplibregl class)
  await expect(page.locator('.maplibregl-canvas').first()).toBeVisible();
});

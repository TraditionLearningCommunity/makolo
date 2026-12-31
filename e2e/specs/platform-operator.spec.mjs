import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';
import { expectNoSeriousAxeViolations } from '../helpers/accessibility.mjs';

test('Platform is distinct, responsive, and exposes only authenticated operator routes', async ({ page }) => {
  await login(page, 'staff@e2e.makolo.test');

  for (const width of [390, 820, 1280, 1680]) {
    await page.setViewportSize({ width, height: 900 });
    const response = await page.goto('/platform/');
    expect(response.status()).toBe(200);
    await expect(page.getByRole('link', { name: /Makolo Platform/ })).toBeVisible();
    await expect(page.getByRole('heading', { name: /Vue d’ensemble/ })).toBeVisible();
    if (width <= 800) {
      await page.locator('.platform-navigation-disclosure > summary').click();
      await page.locator('.platform-account-disclosure > summary').click();
    }
    await expect(page.getByRole('navigation', { name: 'Navigation Platform' })).toBeVisible();
    await expect(page.getByRole('complementary', { name: 'Espace de travail' }).locator('.operator-who strong')).not.toBeEmpty();
    await expect(page.getByRole('button', { name: 'Se déconnecter' })).toBeVisible();
    await expectNoSeriousAxeViolations(page);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width + 1);
  }

  const operations = await page.goto('/platform/operations/');
  expect(operations.status()).toBe(200);
  await expect(page.getByRole('heading', { name: 'Opérations' })).toBeVisible();
  const investigation = await page.goto('/platform/investigate/');
  expect(investigation.status()).toBe(200);
  await expect(page.getByRole('searchbox', { name: /Titre ou référence/ })).toBeVisible();

  await page.context().clearCookies();
  await login(page, 'participant@e2e.makolo.test');
  for (const path of ['/platform/', '/platform/system/', '/platform/recognition/', '/platform/trust/']) {
    const response = await page.goto(path);
    expect(response.status()).toBe(403);
  }
});

test('Compact operator navigation and system tables retain visible keyboard destinations', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page, 'staff@e2e.makolo.test');
  await page.goto('/platform/');
  await page.locator('.platform-navigation-disclosure > summary').click();
  const nav = page.getByRole('navigation', { name: 'Navigation Platform' });
  expect(await nav.evaluate((node) => node.scrollWidth)).toBeLessThanOrEqual(
    await nav.evaluate((node) => node.clientWidth) + 1,
  );
  await expect(page.getByRole('link', { name: 'Ouvrir Confiance' })).toBeVisible();
  await nav.getByRole('link', { name: 'Système' }).click();
  await expect(page.getByRole('region', { name: 'Services observés', exact: true })).toHaveCount(1);
  const tableRegion = page.getByRole('region', { name: 'Tableau des états de service', exact: true });
  await expect(tableRegion).toHaveCount(1);
  await expect(tableRegion.getByRole('table')).toBeVisible();
  await tableRegion.focus();
  await expect(tableRegion).toBeFocused();
  await expectNoSeriousAxeViolations(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
});

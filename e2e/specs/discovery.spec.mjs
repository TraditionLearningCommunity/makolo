import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';


test('discovery finds Event and Transport by place and date @firefox', async ({ page }) => {
  await page.goto('/discover/?place=Lubumbashi&when=tomorrow');
  await expect(page.getByRole('heading', { name: 'Qu’avez-vous envie de vivre, faire ou obtenir ?' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Discovery Event E2E' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Lubumbashi → Kolwezi E2E' })).toBeVisible();
  await expect(page.getByText('Discovery Unlisted E2E')).toHaveCount(0);
  await expect(page.getByText('Discovery Private E2E')).toHaveCount(0);
  await expect(page.locator('#discovery-map')).toHaveCount(0);

  await page.getByLabel('Type', { exact: true }).selectOption('transport');
  await page.getByRole('button', { name: 'Appliquer' }).click();
  await expect(page.getByRole('heading', { name: 'Lubumbashi → Kolwezi E2E' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Discovery Event E2E' })).toHaveCount(0);
  const transportCard = page.locator('article[data-discovery-result]').filter({ hasText: 'Lubumbashi → Kolwezi E2E' });
  const transportLink = transportCard.getByRole('link', { name: 'Je réserve', exact: true });
  const exactDeparture = await transportLink.getAttribute('href');
  await transportLink.click();
  await expect(page).toHaveURL(new URL(exactDeparture, page.url()).href);
  await expect(page).toHaveURL(/\/transport\/departures\//);
  await expect(page.getByText('Tarif Discovery E2E', { exact: false }).first()).toBeVisible();
  await page.goBack();

  await page.getByLabel('Type', { exact: true }).selectOption('event');
  await page.getByRole('button', { name: 'Appliquer' }).click();
  await expect(page.getByRole('heading', { name: 'Discovery Event E2E' })).toBeVisible();
  await page.locator('article[data-discovery-result]').filter({ hasText: 'Discovery Event E2E' }).getByRole('link', { name: 'Je m’inscris', exact: true }).click();
  await expect(page).toHaveURL(/\/events\//);
  await expect(page.getByRole('heading', { name: 'Discovery Event E2E', exact: true })).toBeVisible();
});


test('global search focuses Discovery and Activity save stays independent', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.goto('/me/');
  await page.getByRole('link', { name: 'Découvrir', exact: true }).first().click();
  await page.getByRole('link', { name: 'Rechercher sur Makolo' }).click();
  await expect(page).toHaveURL(/\/discover\/\?focus=search/);
  await expect(page.locator('#discover-query')).toBeFocused();

  await page.locator('#discover-query').fill('Lubumbashi → Kolwezi E2E');
  await page.getByRole('button', { name: 'Découvrir' }).click();
  const transport = page.locator('article').filter({ hasText: 'Lubumbashi → Kolwezi E2E' }).first();
  await expect(transport).toBeVisible();
  const remove = transport.getByRole('button', { name: 'Enregistré' });
  if (await remove.count()) {
    await remove.click();
    await page.waitForLoadState('domcontentloaded');
  }
  const save = page.locator('article[data-discovery-result]').filter({ hasText: 'Lubumbashi → Kolwezi E2E' }).first().getByRole('button', { name: 'J’enregistre', exact: true });
  await expect(save).toHaveAttribute('aria-pressed', 'false');
  await save.click();
  await expect(page.locator('article[data-discovery-result]').filter({ hasText: 'Lubumbashi → Kolwezi E2E' }).first().getByRole('button', { name: 'Enregistré', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.goto('/discover/bookmarks/');
  await expect(page.getByRole('heading', { name: 'Lubumbashi → Kolwezi E2E' })).toBeVisible();
});


test('Discovery keeps results usable when MapLibre tile loading fails', async ({ page }) => {
  await page.route('https://tile.openstreetmap.org/**', route => route.fulfill({
    status: 200,
    contentType: 'image/png',
    body: 'not-a-valid-png',
  }));
  await page.goto('/discover/?q=Discovery+Event+E2E&when=tomorrow&vertical=event&lat=-11.6647&lon=27.4794&radius_km=10');

  const map = page.locator('#discovery-map');
  const fallback = page.locator('#discovery-map-fallback');
  await expect(fallback).toBeVisible();
  await expect(map).toBeHidden();
  await expect(page.getByRole('heading', { name: 'Discovery Event E2E' })).toBeVisible();
  await expect(page.locator('article[data-discovery-result]').filter({ hasText: 'Discovery Event E2E' }).getByRole('link', { name: 'Je m’inscris', exact: true })).toBeVisible();
});


test('mobile discovery is list-first and enables map only after nearby action @mobile', async ({ page, context }) => {
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: -11.6647, longitude: 27.4794 });
  await page.goto('/discover/?place=Lubumbashi&when=tomorrow');
  await expect(page.getByRole('heading', { name: 'Discovery Event E2E' })).toBeVisible();
  await expect(page.locator('#discovery-map-panel')).toHaveCount(0);

  await page.getByRole('button', { name: 'Autour de moi' }).click();
  await expect(page).toHaveURL(/lat=-11\.6647/);
  await expect(page.locator('#discover-geolocation-status')).toContainText('Résultats autour de vous.');
  await expect(page.locator('#discovery-map-panel')).toBeHidden();
  await page.getByRole('button', { name: 'Carte' }).click();
  await expect(page.locator('#discovery-map-panel')).toBeVisible();
  await expect(page.locator('#discovery-map canvas')).toBeVisible();
  await page.getByRole('button', { name: 'Liste' }).click();
  await expect(page.getByRole('heading', { name: 'Discovery Event E2E' })).toBeVisible();
});


test('nearby permission denial keeps textual Discovery usable', async ({ page, context }) => {
  await context.clearPermissions();
  await page.goto('/discover/?q=Discovery+Event+E2E&when=tomorrow');
  await expect(page.locator('#discovery-map')).toHaveCount(0);
  await page.getByRole('button', { name: 'Autour de moi' }).click();
  await expect(page.locator('#discover-geolocation-status')).toContainText('Impossible de vous localiser. Saisissez une ville ou un lieu.');
  await expect(page.getByRole('heading', { name: 'Discovery Event E2E' })).toBeVisible();
});


test('expanded Discovery previews a result without losing search context', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.setViewportSize({ width: 1200, height: 800 });
  await page.goto('/discover/?place=Lubumbashi&when=tomorrow');

  await expect(page.locator('.mk-discovery-workspace')).toHaveAttribute('data-workspace-layout', 'explore');
  await expect(page.locator('.mk-discovery-filters')).toHaveAttribute('open', '');
  const result = page.locator('article').filter({ hasText: 'Discovery Event E2E' }).first();
  const title = await result.getByRole('heading', { name: 'Discovery Event E2E', exact: true, level: 3 }).textContent();
  const originalUrl = page.url();

  await result.getByRole('button', { name: 'Aperçu' }).click();
  await expect(page).toHaveURL(originalUrl);
  await expect(page.locator('#discovery-list-panel')).toBeVisible();
  await expect(page.locator('#discover-preview-body')).toContainText(title.trim());
  await expect(page.locator('#mobile-primary-nav')).toBeHidden();

  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
});

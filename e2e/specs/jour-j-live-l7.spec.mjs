import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';

const PARTICIPANT = 'm8c.participant@e2e.makolo.test';

async function personalDayOf(page, title) {
  await page.goto(`/me/accesses/?q=${encodeURIComponent(title)}`);
  await page.getByRole('link').filter({ hasText: title }).first().click();
  await page.getByRole('link', { name: 'Voir ma préparation' }).click();
  const link = page.getByRole('link', { name: 'Jour J', exact: true });
  await expect(link).toBeVisible();
  const url = await link.getAttribute('href');
  expect(url).toMatch(/\/me\/occurrences\/[0-9a-f-]+\/day-of\/$/i);
  const response = await page.goto(url);
  expect(response?.status()).toBe(200);
  await expect(page.getByRole('heading', { name: title })).toBeVisible();
  return url;
}

test('L7 Jour J works for a non-Event without publishing Makolo Live', async ({ page }) => {
  await login(page, PARTICIPANT);
  const dayUrl = await personalDayOf(page, 'M8-C action réelle E2E');
  await expect(page.getByRole('heading', { name: 'Mon accomplissement' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Consulter Makolo Live' })).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Activer Makolo Live' })).toHaveCount(0);
  const liveUrl = dayUrl.replace(/\/day-of\/$/, '/live/');
  const live = await page.request.get(liveUrl);
  expect(live.status()).toBe(404);
  const stillDay = await page.request.get(dayUrl);
  expect(stillDay.status()).toBe(200);
});

test('L7 Jour J remains readable compact without role mode or horizontal overflow @mobile', async ({ page }) => {
  await login(page, PARTICIPANT);
  await page.setViewportSize({ width: 390, height: 844 });
  await personalDayOf(page, 'M8-C action réelle E2E');
  await expect(page.getByRole('heading', { name: 'Mon accomplissement' })).toBeVisible();
  await expect(page.locator('select[name="mode"], select[name="role"]')).toHaveCount(0);
  const dimensions = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  expect(dimensions.scrollWidth).toBeLessThanOrEqual(dimensions.clientWidth + 1);
});

import { test, expect } from '../fixtures/makolo.mjs';
import { expectNoSeriousAxeViolations } from '../helpers/accessibility.mjs';
import { login } from '../helpers/auth.mjs';

const SPACE_SLUG = 'makolo-e2e-events';

async function audit(page, path) {
  const response = await page.goto(path);
  expect(response.status()).toBeLessThan(500);
  await expectNoSeriousAxeViolations(page);
}

async function openM8cJourney(page, title) {
  await page.goto(`/me/accesses/?q=${encodeURIComponent(title)}`);
  const accessLink = page.getByRole('link').filter({ hasText: title }).first();
  await expect(accessLink).toBeVisible();
  await accessLink.click();
  await page.getByRole('link', { name: 'Voir ma préparation' }).click();
}


test('public and account entry surfaces have no serious or critical axe violations', async ({ page }) => {
  await audit(page, '/');
  await audit(page, '/login/');
  await audit(page, '/account/register/');
  await audit(page, '/discover/');
  await audit(page, '/events/festival-makolo-e2e/');
  await audit(page, '/page-e2e-a11y-404/');
});


test('participant personal space profile conversations and ticket pass axe gate', async ({ page }) => {
  await login(page, 'visual.participant@e2e.makolo.test');
  await audit(page, '/me/');
  await audit(page, '/account/profile/');
  await audit(page, '/conversations/');
  await audit(page, '/discover/');
  await audit(page, '/tickets/');
  await page.getByRole('link', { name: /Invitation E2E/i }).first().click();
  await expectNoSeriousAxeViolations(page);
});


test('scanner Space Now and Operations surfaces pass axe gate', async ({ page }) => {
  await login(page, 'scanner@e2e.makolo.test');
  await audit(page, '/scanner/event/festival-makolo-e2e/');

  await page.context().clearCookies();
  await login(page, 'owner@e2e.makolo.test');
  await audit(page, '/spaces/');
  await audit(page, `/spaces/${SPACE_SLUG}/overview/`);

  await page.context().clearCookies();
  await login(page, 'staff@e2e.makolo.test');
  await audit(page, '/operations/');

  await page.context().clearCookies();
  await login(page, 'participant@e2e.makolo.test');
  const response = await page.goto('/events/new/');
  expect(response.status()).toBe(200);
  await expectNoSeriousAxeViolations(page);
});


test('Subscription Profile Space and Staff surfaces pass axe gate', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await audit(page, '/subscription/');

  await page.context().clearCookies();
  await login(page, 'owner@e2e.makolo.test');
  await audit(page, `/spaces/${SPACE_SLUG}/subscription/`);

  await page.context().clearCookies();
  await login(page, 'staff@e2e.makolo.test');
  await audit(page, '/operations/subscriptions/catalog/');
});


test('Journey preparation and Occurrence Live pass the mature axe gate', async ({ page }) => {
  await login(page, 'm8c.participant@e2e.makolo.test');

  await openM8cJourney(page, 'M8-C préparation E2E');
  await expect(page.getByText('Tout est prêt.', { exact: true })).toBeVisible();
  await expectNoSeriousAxeViolations(page);

  await openM8cJourney(page, 'M8-C Live publié E2E');
  await page.getByRole('link', { name: 'Ouvrir Makolo Live' }).click();
  await expect(page.getByRole('heading', { name: 'Faits accessibles' })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
  await page.getByRole('link', { name: 'Retour au Jour J', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Mon accomplissement' })).toBeVisible();
  await expectNoSeriousAxeViolations(page);
});

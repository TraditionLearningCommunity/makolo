import { expect, test } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';

const PARTICIPANT = 'm8c.participant@e2e.makolo.test';

async function openActiveJourneyFromAccess(page, title) {
  await page.goto(`/me/accesses/?q=${encodeURIComponent(title)}`);
  const accessLink = page.getByRole('link').filter({ hasText: title }).first();
  await expect(accessLink).toBeVisible();
  await accessLink.click();
  await page.getByRole('link', { name: 'Voir ma préparation' }).click();
}

async function openEndedJourneyFromHistory(page, title) {
  await page.goto(`/me/history/?type=accesses&q=${encodeURIComponent(title)}`);
  const item = page.locator('article').filter({ hasText: title }).first();
  await expect(item).toBeVisible();
  await item.getByRole('link', { name: 'Voir la démarche' }).click();
}

// On the occurrence's civil day, the compact marker is the Web handoff.
// Before/after it stays passive per N3; the authorized owner API still supplies
// the canonical Jour J read for this regression (never infer it from a date).
async function openCanonicalDayOf(page) {
  await expect(page.locator('.mk-journey-day')).toBeVisible();
  const marker = page.getByRole('link', { name: 'Jour J', exact: true });
  if (await marker.count()) {
    await marker.click();
  } else {
    await expect(page.locator('.mk-journey-day')).toHaveText(/Jour (?:−\d+|J \+\d+)/);
    const path = new URL(page.url()).pathname;
    const journeyId = path.match(/\/([0-9a-f-]+)\/$/i)?.[1];
    expect(journeyId).toBeTruthy();
    const detail = await page.request.get(`/api/v1/me/journeys/${journeyId}/`);
    expect(detail.status()).toBe(200);
    const apiLink = (await detail.json()).data.links.day_of;
    expect(apiLink).toMatch(/^\/api\/v1\/me\/occurrences\/[0-9a-f-]+\/day-of\/$/i);
    await page.goto(apiLink.replace('/api/v1', ''));
  }
  await expect(page).toHaveURL(/\/me\/occurrences\/[0-9a-f-]+\/day-of\/$/i);
  await expect(page.getByRole('heading', { name: 'Mon accomplissement' })).toBeVisible();
}

test.describe('M8-C action rituals', () => {
  test.beforeEach(async ({ page }) => {
    await login(page, PARTICIPANT);
  });

  test('preparation is immediately understandable', async ({ page }) => {
    await openActiveJourneyFromAccess(page, 'M8-C préparation E2E');
    await expect(page.getByRole('heading', { name: 'M8-C préparation E2E', exact: true })).toBeVisible();
    await expect(page.getByText('Tout est prêt.', { exact: true })).toBeVisible();
    await expect(page.getByLabel('Date et lieu de la démarche').getByText('Maison de l’action E2E', { exact: true })).toBeVisible();
    await expect(page.getByText('Présentez-vous à l’accueil principal.', { exact: true })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Ouvrir Makolo Live' })).toHaveCount(0);
  });

  test('imminent occurrence hands off to real-world action', async ({ page }) => {
    await openActiveJourneyFromAccess(page, 'M8-C départ E2E');
    await openCanonicalDayOf(page);
    await expect(page.locator('header').filter({ has: page.getByRole('heading', { name: 'M8-C départ E2E', exact: true }) }).getByText(/Arrivée\s*·/)).toBeVisible();
    await expect(page.getByText('Rejoignez Accueil principal.', { exact: true }).filter({ visible: true }).first()).toBeVisible();
    await expect(page.getByText(/Maison de l’action E2E/).filter({ visible: true }).first()).toBeVisible();
    await expect(page.getByText('Accès utilisable', { exact: true })).toBeVisible();
    await expect(page.getByRole('link', { name: 'Consulter Makolo Live' })).toHaveCount(0);
  });

  test('live occurrence makes the called queue action dominant', async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    await openActiveJourneyFromAccess(page, 'M8-C Live publié E2E');
    await openCanonicalDayOf(page);
    const actions = page.getByRole('region', { name: 'Ce que je peux faire maintenant' });
    await expect(actions.getByText(/C’est votre tour.*Guichet live/)).toBeVisible();
    await expect(page.getByText(/Zone A · Place 7/)).toBeVisible();
    await page.getByRole('link', { name: 'Consulter Makolo Live' }).click();
    await expect(page.getByRole('heading', { name: 'Faits accessibles' })).toBeVisible();
    await expect(page.getByText(/Guichet live/).filter({ visible: true }).first()).toBeVisible();
    await expect(page.getByRole('link', { name: 'Retour au Jour J', exact: true })).toBeVisible();
    await expect(page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).resolves.toBeLessThanOrEqual(1);
  });

  test('ended occurrence removes live movement instructions', async ({ page }) => {
    await openEndedJourneyFromHistory(page, 'M8-C fin E2E');
    await openCanonicalDayOf(page);
    await expect(page.locator('header').filter({ has: page.getByRole('heading', { name: 'M8-C fin E2E', exact: true }) }).getByText(/Terminé\s*·/)).toBeVisible();
    await expect(page.getByText('Cette occurrence est terminée.', { exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: 'Ce que je peux faire maintenant' })).toHaveCount(0);
    await expect(page.getByRole('link', { name: 'Présenter mon QR' })).toHaveCount(0);
    await expect(page.getByText('Présentez-vous à l’accueil principal.', { exact: true })).toHaveCount(0);
    await expect(page.getByRole('link', { name: 'Consulter Makolo Live' })).toHaveCount(0);
    const closed = await page.request.get(page.url().replace('/day-of/', '/live/'));
    expect(closed.status()).toBe(404);
    await expect(page.getByRole('link', { name: 'Mon historique' })).toBeVisible();
  });
});

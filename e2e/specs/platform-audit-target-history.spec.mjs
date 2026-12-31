import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';
import { expectNoSeriousAxeViolations } from '../helpers/accessibility.mjs';

test('Platform operator can examine a target and return to its bounded control journal', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page, 'staff@e2e.makolo.test');
  await page.goto('/platform/investigate/');
  await page.getByRole('searchbox', { name: 'Titre ou référence' }).fill('Makolo E2E Events');
  await page.getByRole('button', { name: 'Rechercher' }).click();
  // The same dedicated investigation owner route exists for each organization.
  const organizations = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Organisations', exact: true }) });
  const organization = organizations.locator('.module').filter({ hasText: 'Makolo E2E Events' });
  await expect(organization).toHaveCount(1);
  await organization.getByRole('link', { name: 'Examiner', exact: true }).click();
  await page.getByRole('link', { name: 'Consulter l’historique des interventions de contrôle' }).click();
  await expect(page.getByRole('heading', { name: 'Interventions de contrôle : Makolo E2E Events' })).toBeVisible();
  await expect(page.getByText(/Nom actuel de la cible/)).toBeVisible();
  const journal = page.getByRole('region', { name: 'Interventions de contrôle liées à cette cible' });
  await expect(journal).toHaveCount(1);
  await journal.focus();
  await expect(journal).toBeFocused();
  await expectNoSeriousAxeViolations(page);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(391);
  const targetJournal = page.url();
  await page.getByRole('link', { name: 'Examiner cette cible' }).click();
  await expect(page.getByRole('heading', { name: 'Makolo E2E Events', exact: true })).toBeVisible();
  await page.context().clearCookies();
  await login(page, 'participant@e2e.makolo.test');
  expect((await page.goto(targetJournal)).status()).toBe(403);
});

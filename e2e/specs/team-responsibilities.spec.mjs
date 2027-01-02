import { test, expect } from '../fixtures/makolo.mjs';
import { login, logout } from '../helpers/auth.mjs';


test('owner manages Space and Activity responsibilities without conflating membership', async ({ page }) => {
  test.setTimeout(60_000); // Three authenticated context switches with real owner mutations.
  await login(page, 'owner@e2e.makolo.test');
  await page.goto('/spaces/makolo-e2e-events/team/');

  const financeMember = page.locator('article').filter({ hasText: 'finance@e2e.makolo.test' });
  await expect(financeMember).toBeVisible();
  await financeMember.getByRole('link', { name: 'Gérer les rôles et droits' }).click();
  await expect(page.locator('#main-content').getByRole('heading', { name: /Rôles et autorisations de/i })).toBeVisible();

  await page.getByLabel("Responsabilité dans l'Espace").selectOption('marketing');
  await page.getByRole('button', { name: 'Enregistrer' }).click();
  await expect(page.getByText(/Responsabilité dans l'Espace mise à jour/i)).toBeVisible();
  await page.getByRole('link', { name: /Équipe/ }).filter({ hasText: '← Équipe' }).click();
  // Roles accumulate; both active grants must be visible on this member card.
  const badges = financeMember.getByRole('group', { name: 'Rôles actifs dans cet Espace' });
  await expect(badges.getByText('Finance', { exact: true })).toBeVisible();
  await expect(badges.getByText('Marketing / Communication', { exact: true })).toBeVisible();
  await financeMember.getByRole('link', { name: 'Gérer les rôles et droits' }).click();
  const activeRoles = page.getByRole('list', { name: 'Rôles actifs dans cet Espace' });
  await expect(activeRoles.getByRole('listitem')).toHaveText(['Finance', 'Marketing / Communication']);

  await page.getByLabel('Activité').selectOption({ label: 'Festival Makolo E2E' });
  await page.getByLabel('Responsabilité', { exact: true }).selectOption('activity-manager');
  await page.getByRole('button', { name: 'Ajouter', exact: true }).click();
  await expect(page.getByText(/Responsabilité sur l'activité ajoutée/i)).toBeVisible();
  const activityResponsibility = page.locator('form').filter({ has: page.locator('input[name=action][value=activity-revoke]') }).locator('..').filter({ hasText: 'Festival Makolo E2E' }).filter({ hasText: 'Responsable de l’activité' });
  await expect(activityResponsibility).toHaveCount(1);
  await expect(activityResponsibility).toBeVisible();

  await logout(page);
  await login(page, 'finance@e2e.makolo.test');
  await page.goto('/spaces/makolo-e2e-events/access/grant/');
  await expect(page.locator('#main-content').getByRole('heading', { name: 'Accorder un accès', exact: true })).toBeVisible();
  const activities = page.getByLabel('Activité').locator('option:not([value=""])');
  await expect(activities).toHaveCount(1);
  await expect(activities).toHaveText('Festival Makolo E2E');
  expect((await page.request.get('/spaces/makolo-e2e-events/payments/')).status()).toBe(200);

  await logout(page);
  await login(page, 'owner@e2e.makolo.test');
  await page.goto('/spaces/makolo-e2e-events/team/');
  await page.locator('article').filter({ hasText: 'finance@e2e.makolo.test' }).getByRole('link', { name: 'Gérer les rôles et droits' }).click();
  await expect(activityResponsibility).toHaveCount(1);
  page.once('dialog', dialog => dialog.accept());
  await activityResponsibility.getByRole('button', { name: 'Retirer ce rôle' }).click();
  await expect(page.getByText(/Responsabilité sur l'activité retirée/i)).toBeVisible();
  await expect(activityResponsibility).toHaveCount(0);

  await page.getByLabel("Responsabilité dans l'Espace").selectOption('finance');
  await page.getByRole('button', { name: 'Enregistrer' }).click();
  await expect(page.getByText(/Responsabilité dans l'Espace mise à jour/i)).toBeVisible();
  await logout(page);
  await login(page, 'finance@e2e.makolo.test');
  expect((await page.request.get('/spaces/makolo-e2e-events/access/grant/')).status()).toBe(403);
  expect((await page.request.get('/spaces/makolo-e2e-events/payments/')).status()).toBe(200);
});

import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';

async function expectNoHorizontalOverflow(page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
}


test('participant Maintenant, Moi, history and Access QR stay usable on mobile @mobile', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.goto('/me/');
  await expect(page.getByRole('heading', { name: /Qu’est-ce qui compte maintenant/i })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  await page.goto('/me/ongoing/');
  const registration = page.getByRole('article').filter({ has: page.getByRole('heading', { name: 'Inscription communautaire E2E', exact: true }) });
  await expect(registration).toHaveCount(1);
  await expect(registration.getByRole('heading', { name: 'Inscription communautaire E2E', exact: true })).toBeVisible();
  await expect(registration.getByRole('link', { name: 'Voir mon accès', exact: true })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  const mobileNav = page.locator('#mobile-primary-nav');
  await expect(mobileNav).toBeVisible();
  await mobileNav.getByRole('link', { name: 'Moi', exact: true }).click();
  await expect(page).toHaveURL('/me/moi/');
  await expect(page.getByRole('heading', { name: 'Passeport Makolo' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Mes collectifs' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Mes ressources' })).toBeVisible();
  await page.getByRole('region', { name: 'Mon historique', exact: true }).getByRole('link', { name: 'Retrouver mon parcours', exact: true }).click();
  await expect(page.getByRole('main').getByRole('heading', { name: 'Historique', exact: true })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Retour à Moi' })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  await page.getByRole('link', { name: 'Retour à Moi' }).click();
  await expect(page).toHaveURL('/me/moi/');
  await page.getByRole('region', { name: 'Mes accès', exact: true }).getByRole('link', { name: /Mes droits et invitations/ }).click();
  await expect(page).toHaveURL('/me/accesses/');
  const access = page.getByRole('link').filter({ hasText: 'Inscription communautaire E2E' });
  await expect(access).toHaveCount(1);
  await expect(access).toBeVisible();
  await access.click();
  await expect(page.getByRole('img', { name: /QR de votre confirmation/i })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  await page.goto('/account/profile/');
  await expect(page.getByRole('heading', { name: 'Mon profil' })).toBeVisible();
  await expect(page.getByRole('button', { name: /Enregistrer mon profil/i })).toBeVisible();
  // Settings are an explicit owner depth, reachable from Profile.
  await page.getByRole('link', { name: 'Gérer mes préférences' }).click();
  await expect(page).toHaveURL(/\/account\/settings\/#regional$/);
  await expect(page.getByRole('heading', { name: 'Apparence' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
});


test('scanner and Operations remain reachable at phone width @mobile', async ({ page }) => {
  await login(page, 'scanner@e2e.makolo.test');
  await page.goto('/scanner/event/festival-makolo-e2e/');
  await expect(page.getByText('Lire un QR depuis une image')).toBeVisible();
  await expect(page.getByLabel('Code du billet')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Vérifier le billet' })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  await page.context().clearCookies();
  await login(page, 'staff@e2e.makolo.test');
  await page.goto('/operations/');
  await expect(page.getByRole('heading', { name: 'Makolo Operations Center' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

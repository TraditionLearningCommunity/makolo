import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';

const SPACE_SLUG = 'makolo-e2e-events';
const PREVIEW_SPACE_SLUG = 'makolo-e2e-subscription-preview';

async function expectNoHorizontalOverflow(page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
}


test('Profile can inspect Subscription, preview without mutation and request an eligible transition', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.goto('/subscription/');

  await expect(page.getByRole('heading', { name: 'Mon abonnement' })).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Makolo Base — Profil', level: 2 })).toBeVisible();
  const target = page.locator('article').filter({ hasText: 'Makolo E2E Profil Plus' });
  await expect(target).toBeVisible();
  await target.getByRole('link', { name: 'Voir les détails' }).click();

  await expect(page.getByRole('heading', { name: 'Ce qui changerait' })).toBeVisible();
  await expect(page.getByText('Aperçu sans engagement')).toBeVisible();
  await page.getByRole('link', { name: 'Retour sans modifier' }).click();
  await expect(page.getByRole('heading', { name: 'Makolo Base — Profil', level: 2 })).toBeVisible();
  await expect(page.getByText('Changement en cours', { exact: true })).toHaveCount(0);
  await target.getByRole('link', { name: 'Voir les détails' }).click();
  await page.getByRole('button', { name: 'Confirmer le changement' }).click();

  await page.waitForURL('/subscription/');
  await expect(page.getByText('Makolo E2E Profil Plus').first()).toBeVisible();
  await expect(page.getByText(/1 \/ 2 conditions remplies/)).toBeVisible();
  await page.getByText('Conditions du changement', { exact: true }).click();
  await expect(page.getByText(/Confirmer votre choix · En attente/)).toBeVisible();
});


test('Space owner sees canonical usage and can request a Space plan change', async ({ page }) => {
  await login(page, 'owner@e2e.makolo.test');
  await page.goto(`/spaces/${SPACE_SLUG}/subscription/`);

  await expect(page.getByRole('heading', { name: 'Abonnement de l’Espace' })).toBeVisible();
  await expect(
    page.getByText('Abonnement de Makolo E2E Events', { exact: true }),
  ).toBeVisible();
  const target = page.locator('article').filter({ hasText: 'Makolo E2E Espace Plus' });
  await expect(target).toBeVisible();
  await target.getByRole('link', { name: 'Voir les détails' }).click();
  await expect(page.getByRole('heading', { name: 'Ce qui changerait' })).toBeVisible();
  await page.getByRole('button', { name: 'Confirmer le changement' }).click();

  await page.waitForURL(`/spaces/${SPACE_SLUG}/subscription/`);
  await expect(page.getByText('Makolo E2E Espace Plus').first()).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Makolo E2E Espace Plus', level: 2 })).toBeVisible();
  await expect(page.getByText('La nouvelle formule de l’Espace est active.')).toBeVisible();
  const history = page.getByRole('region', { name: 'Historique des changements' });
  await expect(history.getByText('Makolo Base — Espace → Makolo E2E Espace Plus')).toBeVisible();
  await expect(history.getByText('Terminée', { exact: true })).toBeVisible();
  await page.getByText('Capacités et limites', { exact: true }).click();
  const members = page.getByText('Membres d’équipe actifs', { exact: true }).locator('../..');
  await expect(members).toContainText('10');
  await expect(members).toContainText(/utilisé|usage|sur 10|disponible/i);
});


test('Space viewer can inspect and preview but never receives mutation controls', async ({ page }) => {
  await login(page, 'subscription.viewer@e2e.makolo.test');
  await page.goto(`/spaces/${PREVIEW_SPACE_SLUG}/subscription/`);

  await expect(page.getByRole('heading', { name: 'Abonnement de l’Espace' })).toBeVisible();
  const target = page.locator('article').filter({ hasText: 'Makolo E2E Espace Plus' });
  await expect(target).toBeVisible();
  await target.getByRole('link', { name: 'Voir les détails' }).click();
  await expect(page.getByRole('heading', { name: 'Ce qui changerait' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Confirmer le changement' })).toHaveCount(0);
  await expect(page.getByText(/Vous pouvez consulter cet aperçu/)).toBeVisible();
  const previewURL = page.url();
  const csrf = await page.context().cookies().then(cookies => cookies.find(cookie => cookie.name === 'makolo_csrftoken')?.value);
  expect(csrf).toBeTruthy();
  const denied = await page.request.post(previewURL.replace('/preview/', '/change/'), {
    form: { csrfmiddlewaretoken: csrf, idempotency_key: 'e2e-viewer-denied' },
    headers: { Referer: previewURL, 'X-CSRFToken': csrf },
    maxRedirects: 0,
  });
  expect(denied.status()).toBe(403);
  await page.getByRole('link', { name: 'Retour sans modifier' }).click();
  await expect(page.getByText('Changement en cours', { exact: true })).toHaveCount(0);
});


test('TeamMembership alone does not open the Space Subscription console', async ({ page }) => {
  await login(page, 'subscription.member@e2e.makolo.test');
  const response = await page.goto(`/spaces/${SPACE_SLUG}/subscription/`);
  expect(response?.status()).toBe(403);
});


test('Platform Mandate can create a private Staff Plan draft and publish through the business service UI', async ({ page }) => {
  await login(page, 'staff@e2e.makolo.test');
  await page.goto('/operations/subscriptions/catalog/');

  await expect(page.getByRole('heading', { name: 'Offres' })).toBeVisible();
  const code = `e2e.staff.${Date.now()}`;
  const createPlan = page.getByRole('heading', { name: 'Créer une offre' }).locator('..');
  await createPlan.locator('input[name="code"]').fill(code);
  await createPlan.locator('select[name="plan_type"]').selectOption('base');
  await createPlan.locator('select[name="subject_type"]').selectOption('profile');
  await createPlan.locator('input[name="is_active"]').check();
  const planReason = createPlan.getByLabel('Motif de préparation', { exact: true });
  await expect(planReason).toHaveJSProperty('required', true);
  await planReason.fill('Préparation synthétique de l’offre E2E');
  await createPlan.getByRole('button', { name: 'Créer l’offre' }).click();

  await expect(page.getByRole('heading', { name: code })).toBeVisible();
  const draftForm = page.getByRole('heading', { name: 'Nouvelle version v1', exact: true }).locator('..');
  await draftForm.locator('input[name="name"]').fill('Plan interne E2E Staff');
  await draftForm.locator('input[name="short_description"]').fill('Plan navigateur réservé à la release gate.');
  await draftForm.locator('select[name="catalog_visibility"]').selectOption('internal');
  await draftForm.locator('select[name="acquisition_mode"]').selectOption('staff_only');
  await draftForm.locator('input[name="display_order"]').fill('90');
  const draftReason = draftForm.getByLabel('Motif de préparation', { exact: true });
  await expect(draftReason).toHaveJSProperty('required', true);
  await draftReason.fill('Préparation synthétique de la version E2E');
  await expect(draftForm.locator('input[name="expected_revision"]')).toHaveValue(/^[0-9a-f]{64}$/);
  await draftForm.getByRole('button', { name: 'Créer le brouillon', exact: true }).click();

  // The workshop title identifies the managed version; the nested catalogue
  // preview intentionally repeats its title, as the actual holder card will.
  await expect(page.getByRole('heading', {
    name: 'Plan interne E2E Staff', level: 2, exact: true,
  })).toBeVisible();
  const preview = page.getByRole('region', { name: 'Aperçu de la fiche catalogue' });
  await expect(preview.getByRole('article', { name: 'Présentation de la version' })
    .getByRole('heading', {
      name: 'Plan interne E2E Staff', level: 3, exact: true,
    })).toBeVisible();
  await expect(preview.getByText('Cette version n’est pas proposée au catalogue public actuellement.', {
    exact: true,
  })).toBeVisible();
  const privateVisibility = preview.getByText(
    'Les réglages actuels ne permettent pas une présence dans le catalogue public en libre-service.',
    { exact: true },
  );
  await expect(privateVisibility).toBeVisible();
  await expect(page.getByText('draft').first()).toBeVisible();
  await page.getByText('Préparer la publication', { exact: true }).click();
  await page.getByLabel('Raison de la publication').fill('Publication synthétique E2E');
  await page.getByLabel('Je confirme la publication de cette version.').check();
  await page.getByRole('button', { name: 'Publier cette offre' }).click();
  await expect(page.getByText('published').first()).toBeVisible();
  await expect(page.getByText('Cette version est historique et consultable')).toBeVisible();
  await expect(privateVisibility).toBeVisible();
});


test('Subscription Profile and Space surfaces stay usable at phone width @mobile', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.goto('/subscription/');
  await expect(page.getByRole('heading', { name: 'Mon abonnement' })).toBeVisible();
  await expectNoHorizontalOverflow(page);

  await page.context().clearCookies();
  await login(page, 'owner@e2e.makolo.test');
  await page.goto(`/spaces/${SPACE_SLUG}/subscription/`);
  await expect(page.getByRole('heading', { name: 'Abonnement de l’Espace' })).toBeVisible();
  await expectNoHorizontalOverflow(page);
});

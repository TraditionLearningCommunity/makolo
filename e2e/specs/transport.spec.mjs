import { test, expect } from '@playwright/test';
import { E2E_PASSWORD, login, logout } from '../helpers/auth.mjs';

const PARTICIPANT = 'participant@e2e.makolo.test';
const RESERVATION = 'reservation.participant@e2e.makolo.test';
const INVITEE = 'invitee.participant@e2e.makolo.test';
const MANAGER = 'event.manager@e2e.makolo.test';
const SCANNER = 'scanner@e2e.makolo.test';

const money = (amount) => new RegExp(`${amount}[,.]00\\s+USD`);

async function searchTransport(page, date = '2031-06-15') {
  await page.goto('/transport/');
  await page.locator('select[name="origin"]').selectOption({ label: 'Lubumbashi · Agence Mulykap Lubumbashi E2E' });
  await page.locator('select[name="destination"]').selectOption({ label: 'Kolwezi · Agence Mulykap Kolwezi E2E' });
  await page.locator('input[name="date"]').fill(date);
  await page.getByRole('button', { name: 'Rechercher' }).click();
  await expect(page.getByRole('heading', { name: /Lubumbashi.*Kolwezi/ })).toBeVisible();
}

test('Transport search blocks identical origin and destination before request', async ({ page }) => {
  await page.goto('/transport/');
  await page.locator('select[name="origin"]').selectOption({ label: 'Lubumbashi · Agence Mulykap Lubumbashi E2E' });
  await page.locator('select[name="destination"]').selectOption({ label: 'Lubumbashi · Agence Mulykap Lubumbashi E2E' });
  await page.locator('input[name="date"]').fill('2031-06-15');
  await expect(page.getByRole('button', { name: 'Rechercher' })).toBeDisabled();
  await expect(page.getByText('Le départ et la destination doivent être différents.')).toBeVisible();
});

test('Transport upfront: search, auth continuation, payment, ticket QR and early boarding guard', async ({ page }, testInfo) => {
  await searchTransport(page);
  await expect(page.getByText(money('15'))).toBeVisible();
  await page.locator('a').filter({ hasText: '08:00' }).first().click();
  const promoCard = page
    .locator('div.rounded-3xl')
    .filter({ has: page.getByText('Promo web E2E', { exact: true }) })
    .filter({ hasText: money('15') });
  await expect(promoCard).toHaveCount(1);
  await promoCard.getByRole('link', { name: 'Acheter le billet' }).click();

  await expect(page).toHaveURL(/\/login\/\?next=\/transport\/departures\/[^/]+\/book\/[^/]+\/$/);
  await page.getByLabel('Adresse e-mail').fill(PARTICIPANT);
  await page.getByLabel('Mot de passe', { exact: true }).fill(E2E_PASSWORD);
  await page.getByRole('button', { name: 'Se connecter' }).click();
  await expect(page.getByText('Votre voyage')).toBeVisible();
  await expect(page.getByText('Promo web E2E')).toBeVisible();
  await expect(page.getByText('Pour qui est ce billet ?')).toBeVisible();

  await page.getByRole('button', { name: 'Continuer' }).click();
  await expect(page.getByRole('heading', { name: /PAY-/ })).toBeVisible();
  await page.getByRole('button', { name: 'Simuler un paiement réussi' }).click();
  await expect(page.getByText('Réussi')).toBeVisible();
  await page.getByRole('link', { name: 'Voir cet accès' }).click();
  await expect(page.getByText('Lubumbashi → Kolwezi E2E')).toBeVisible();
  await expect(page.getByText('Billet', { exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Imprimer / enregistrer en PDF' })).toBeVisible();
  const qr = page.getByRole('img', { name: /QR de votre billet/i });
  await expect(qr).toBeVisible();
  const qrPath = testInfo.outputPath('transport-ticket.png');
  await qr.screenshot({ path: qrPath });

  await logout(page);
  await login(page, SCANNER);
  await page.goto('/spaces/mulykap-transport-e2e/control/');
  await page.getByRole('link', { name: /Lubumbashi → Kolwezi E2E/ }).click();
  await expect(page.locator('#qr-image')).toBeEnabled();
  await page.locator('#qr-image').setInputFiles(qrPath);
  // The deterministic departure is in 2031: the real scanner must recognize
  // the authentic ticket while clearly explaining that control is not open yet.
  await expect(page.locator('#result-title')).toHaveText('Contrôle pas encore ouvert');
  await expect(page.locator('#result-message')).toHaveText('Ce billet sera valable à partir du 15/06/2031 à 08:00.');
});

test('Transport on-site makes a repeat purchase explicit and supports a guest holder', async ({ page }) => {
  await login(page, RESERVATION);
  await searchTransport(page);
  await page.locator('a').filter({ hasText: '14:00' }).first().click();
  const departureUrl = page.url();
  await expect(page.getByText('À payer sur place')).toBeVisible();
  const fareCard = page
    .locator('div.rounded-3xl')
    .filter({ has: page.getByText('Payer à l’agence E2E', { exact: true }) });
  await fareCard.getByRole('link', { name: 'Réserver' }).click();
  await page.getByRole('button', { name: 'Continuer' }).click();
  await expect(page.getByText('Billet', { exact: true })).toBeVisible();
  await expect(page).not.toHaveURL(/\/payments\//);

  await page.goto(departureUrl);
  await expect(page.getByText('Vous avez déjà acheté 1 billet pour ce départ.')).toBeVisible();
  await expect(page.getByRole('link', { name: 'Voir mon billet' })).toBeVisible();
  const repeatCard = page
    .locator('div.rounded-3xl')
    .filter({ has: page.getByText('Payer à l’agence E2E', { exact: true }) });
  await repeatCard.getByRole('link', { name: 'Acheter un autre billet' }).click();

  await page.getByLabel('Pour une autre personne').check();
  await page.locator('input[name="guest_name"]').fill('Jacques Invité E2E');
  await page.locator('input[name="guest_email"]').fill('jacques.invite@example.test');
  await page.getByRole('button', { name: 'Continuer' }).click();
  await expect(page.getByText('Billet acheté pour Jacques Invité E2E')).toBeVisible();
  await expect(page.getByText('Titulaire : Jacques Invité E2E')).toBeVisible();
  await expect(page).not.toHaveURL(/\/payments\//);

  await page.goto('/me/accesses/');
  await expect(page.getByRole('heading', { name: 'Billets achetés pour d’autres personnes' })).toBeVisible();
  await expect(page.getByText('Titulaire : Jacques Invité E2E')).toBeVisible();
});

test('Transport flexible Offer stores the chosen on-site mode without online payment', async ({ page }) => {
  await login(page, INVITEE);
  await searchTransport(page);
  await page.locator('a').filter({ hasText: '08:00' }).first().click();
  const flexibleCard = page
    .locator('div.rounded-3xl')
    .filter({ has: page.getByText('Flexible E2E', { exact: true }) })
    .filter({ hasText: money('22') });
  await expect(flexibleCard.getByText('Paiement en ligne ou sur place')).toBeVisible();
  await flexibleCard.getByRole('link', { name: 'Acheter le billet' }).click();
  await page.getByLabel('Réserver et payer sur place').check();
  await page.getByRole('button', { name: 'Continuer' }).click();
  await expect(page.getByText('Billet', { exact: true })).toBeVisible();
  await expect(page.getByText(/22[,.]00 USD à payer sur place/)).toBeVisible();
  await expect(page).not.toHaveURL(/\/payments\//);
});

test('Transport manager can create and publish a departure from Space Console', async ({ page }) => {
  await login(page, MANAGER);
  await page.goto('/spaces/mulykap-transport-e2e/transport/');
  await expect(page.getByRole('heading', { name: 'Routes, Départs et Véhicules' })).toBeVisible();
  const vehiclesSection = page.getByRole('heading', { name: 'Véhicules', exact: true }).locator('..');
  await expect(vehiclesSection.getByText('Autocar E2E 52', { exact: true })).toBeVisible();

  await page.locator('summary').filter({ hasText: 'Ajouter un Véhicule' }).click();
  const vehicleForm = page.locator('form[action$="/transport/vehicles/new/"]');
  await vehicleForm.locator('input[name="label"]').fill('Minibus Manager E2E');
  await vehicleForm.locator('input[name="passenger_capacity"]').fill('12');
  await vehicleForm.getByRole('button', { name: 'Ajouter' }).click();
  await expect(vehiclesSection.getByText('Minibus Manager E2E', { exact: true })).toBeVisible();

  const departureForm = page.locator('form[action$="/transport/departures/new/"]');
  await departureForm.locator('select[name="route"]').selectOption({ label: 'Lubumbashi → Kolwezi E2E' });
  await departureForm.locator('input[name="title"]').fill('Trajet Manager E2E');
  await departureForm.locator('input[name="start_at"]').fill('2031-06-20T09:00');
  await departureForm.locator('input[name="end_at"]').fill('2031-06-20T13:00');
  await departureForm.locator('select[name="vehicle"]').selectOption({ label: 'Minibus Manager E2E · 12 places' });
  await departureForm.locator('input[name="capacity"]').fill('12');
  await departureForm.locator('input[name="fare_name"]').fill('Standard Manager E2E');
  await departureForm.locator('input[name="unit_price"]').fill('18');
  await departureForm.locator('select[name="payment_mode"]').selectOption('on_site');
  await departureForm.getByRole('button', { name: 'Créer et publier' }).click();
  await expect(page.getByText('20/06/2031 09:00')).toBeVisible();

  await searchTransport(page, '2031-06-20');
  await expect(page.getByText('09:00')).toBeVisible();
  await expect(page.getByText(money('18'))).toBeVisible();
});

test('Transport traveler flow remains usable on mobile viewport', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await searchTransport(page);
  const morningResult = page.locator('a').filter({ hasText: '08:00' }).first();
  await expect(morningResult.getByText('Mulykap Transport E2E', { exact: true })).toBeVisible();
  await morningResult.click();
  await expect(page.getByRole('heading', { name: /Lubumbashi.*Kolwezi/ })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Acheter le billet' }).first()).toBeVisible();
});

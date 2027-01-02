import { execFileSync } from 'node:child_process';
import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';

// Discovery baselines deliberately cover the richer universal-card presentation and the
// reviewed light/dark, nearby and participant-dashboard states. Update them only after
// reviewing rendered CI artifacts; never relax the visual diff gate to accept a change.
const shot = async (page, name, options = {}, collectDifferences = false) => {
  // Soft screenshot assertions still fail the test; collecting each named
  // delta avoids repeated CI runs when a shared visual primitive changes.
  const comparison = collectDifferences ? expect.soft(page) : expect(page);
  await comparison.toHaveScreenshot(name, {
    fullPage: true,
    animations: 'disabled',
    caret: 'hide',
    maxDiffPixelRatio: 0.01,
    ...options,
  });
};

async function usePublicLight(page) {
  await page.goto('/');
  await page.evaluate(() => localStorage.setItem('theme', 'light'));
  await page.reload();
  await expect(page.locator('html')).not.toHaveClass(/dark/);
}

async function stabilizePublicHome(page) {
  await page.evaluate(() => {
    const themePreference = document.getElementById('public-theme-preference');
    if (themePreference) themePreference.style.display = 'none';
  });
}

async function setAccountAppearance(page, value) {
  const labels = { light: 'Clair', dark: 'Sombre' };
  await page.goto('/account/settings/#appearance');
  await page.getByLabel(labels[value], { exact: true }).check();
  await page.getByRole('button', { name: 'Appliquer l’apparence' }).click();
  await expect(page.locator('html')).toHaveAttribute('data-theme-preference', value);
  if (value === 'dark') {
    await expect(page.locator('html')).toHaveClass(/dark/);
  } else {
    await expect(page.locator('html')).not.toHaveClass(/dark/);
  }
}

async function stableScanner(page) {
  await page.evaluate(() => {
    document.documentElement.style.scrollBehavior = 'auto';
    document.documentElement.style.overflowAnchor = 'none';
    document.body.style.overflowAnchor = 'none';
  });
  await expect(page.locator('#camera-state')).not.toContainText('Initialisation');
  await page.getByRole('button', { name: 'Arrêter' }).click();
  await expect(page.locator('#camera-state')).toHaveText('Caméra arrêtée');
  await page.keyboard.press('Escape');
  await page.evaluate(() => {
    document.activeElement?.blur();
    window.scrollTo(0, 0);
  });
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
}

// The E2E fixture intercepts map tiles, so this waits for a deterministic MapLibre render.
async function stableDiscoveryMap(page) {
  const mapContainer = page.locator('#discovery-map');
  await expect(mapContainer).toBeVisible();
  await mapContainer.scrollIntoViewIfNeeded();
  await page.waitForFunction(() => window.__makoloDiscoveryMap?.getSource('discovery-results'));
  await page.evaluate(() => {
    window.__makoloDiscoveryMap.resize();
    window.__makoloDiscoveryMap.triggerRepaint();
  });
  await expect(mapContainer.locator('canvas')).toBeVisible();
  await page.evaluate(() => new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  const field = await page.evaluate(() => {
    const list = document.querySelector('#discovery-list-panel').getBoundingClientRect();
    const map = document.querySelector('#discovery-map-panel').getBoundingClientRect();
    return { listRight: list.right, listTop: list.top, mapLeft: map.left, mapTop: map.top };
  });
  // Wide Discovery is one owner field beside its spatial view.
  expect(field.mapLeft, JSON.stringify(field)).toBeGreaterThan(field.listRight);
  expect(Math.abs(field.mapTop - field.listTop), JSON.stringify(field)).toBeLessThanOrEqual(1);
}

async function enableDiscoveryNearby(page) {
  const context = page.context();
  await context.grantPermissions(['geolocation']);
  await context.setGeolocation({ latitude: -11.6647, longitude: 27.4794 });
  await page.getByRole('button', { name: 'Autour de moi' }).click();
  await expect(page).toHaveURL(/lat=-11\.6647/);
  await expect(page).toHaveURL(/lon=27\.4794/);
  await expect(page.locator('#discover-geolocation-status')).toHaveText('Résultats autour de vous.');
  const nearby = page.getByRole('region', { name: 'Explorer autour de vous' });
  await expect(nearby).toBeVisible();
  await expect(nearby).toContainText('Rayon 10 km');
}

async function assertDesktopShellStable(page) {
  await expect(page.locator('aside.mk-sidebar').first()).toBeVisible();
  await expect(page.getByRole('button', { name: 'Ouvrir la navigation', exact: true })).toBeHidden();
  await expect(page.getByRole('dialog', { name: 'Navigation Makolo' })).toBeHidden();

  const layout = await page.evaluate(() => {
    const offenders = [...document.querySelectorAll('body *')]
      .map((element) => {
        const rect = element.getBoundingClientRect();
        return {
          tag: element.tagName.toLowerCase(),
          id: element.id || '',
          className: typeof element.className === 'string' ? element.className.slice(0, 160) : '',
          left: Math.round(rect.left),
          right: Math.round(rect.right),
          width: Math.round(rect.width),
        };
      })
      .filter(({ left, right, width }) => width > 0 && (left < -1 || right > window.innerWidth + 1))
      .slice(0, 12);
    return {
      viewportWidth: window.innerWidth,
      scrollWidth: document.documentElement.scrollWidth,
      overflow: document.documentElement.scrollWidth - window.innerWidth,
      offenders,
    };
  });
  expect(layout.overflow, JSON.stringify(layout)).toBeLessThanOrEqual(1);
}


test.beforeAll(() => {
  execFileSync('python', ['manage.py', 'prepare_e2e'], { stdio: 'inherit' });
  execFileSync('python', ['manage.py', 'prepare_transport_e2e'], { stdio: 'inherit' });
  execFileSync('python', ['manage.py', 'prepare_discovery_e2e', '--visual-fixture'], { stdio: 'inherit' });
});

// The visual-only data is deliberately different from the ordinary relative
// dates. Restore the canonical E2E seed sequence on a fresh reset (no second
// migrate/collectstatic), so subsequent specs cannot inherit the visual cohort.
test.afterAll(() => {
  execFileSync('python', ['manage.py', 'prepare_e2e'], { stdio: 'inherit' });
  execFileSync('python', ['manage.py', 'shell', '-c',
    'from accounts.models import User; from authorization.constants import SystemRoleCode; from authorization.services import grant_activity_role; from events.models import Event; scanner = User.objects.get(email="scanner@e2e.makolo.test"); event = Event.objects.select_related("activity", "organizer").get(slug="festival-makolo-e2e"); grant_activity_role(profile=scanner, activity=event.activity, role_code=SystemRoleCode.ACTIVITY_SCANNER, granted_by=event.organizer, source="e2e-fixture")',
  ], { stdio: 'inherit' });
  execFileSync('python', ['manage.py', 'shell', '-c',
    'import importlib; from django.apps import apps; importlib.import_module("authorization.migrations.0015_dossier_scope").seed_dossier_authority(apps, None)',
  ], { stdio: 'inherit' });
  for (const command of [
    'prepare_transport_e2e', 'prepare_discovery_e2e', 'prepare_services_e2e',
    'prepare_subscriptions_e2e', 'prepare_m2_e2e', 'prepare_m4_e2e', 'prepare_m8c_e2e',
  ]) {
    execFileSync('python', ['manage.py', command], { stdio: 'inherit' });
  }
});


test.skip('representative light desktop surfaces @visual', async ({ page }) => {
  await usePublicLight(page);
  await stabilizePublicHome(page);
  await shot(page, 'home-light-desktop.png');
  await page.goto('/discover/');
  await expect(page.locator('#discovery-map')).toHaveCount(0);
  await shot(page, 'discovery-light-desktop.png');
  await enableDiscoveryNearby(page);
  await stableDiscoveryMap(page);
  await shot(page, 'discovery-nearby-light-desktop.png');

  await login(page, 'visual.participant@e2e.makolo.test');
  await setAccountAppearance(page, 'light');
  await page.goto('/me/');
  await shot(page, 'participant-dashboard-light-desktop.png');
  await page.goto('/tickets/');
  await page.getByRole('link', { name: /Invitation E2E/i }).first().click();
  await shot(page, 'ticket-light-desktop.png', {
    mask: [page.getByRole('img', { name: 'QR du ticket' })],
  });

  await page.context().clearCookies();
  await login(page, 'new.organizer@e2e.makolo.test');
  await setAccountAppearance(page, 'light');
  await page.goto('/spaces/');
  await shot(page, 'organizer-dashboard-light-desktop.png');

  await page.context().clearCookies();
  await login(page, 'scanner@e2e.makolo.test');
  await setAccountAppearance(page, 'light');
  await page.goto('/scanner/event/festival-makolo-e2e/');
  await stableScanner(page);
  await assertDesktopShellStable(page);
  await shot(page, 'scanner-light-desktop.png');

  await page.context().clearCookies();
  await login(page, 'staff@e2e.makolo.test');
  await setAccountAppearance(page, 'light');
  await page.goto('/operations/');
  await shot(page, 'operations-light-desktop.png', {
    mask: [page.getByText(/^Mis à jour /)],
  });
});


test('representative dark desktop surfaces @visual', async ({ page }) => {
  // Four existing 7-second comparisons plus login/navigation. Keep every
  // functional assertion hard and the individual snapshot settings intact.
  test.setTimeout(90_000);
  await login(page, 'visual.participant@e2e.makolo.test');
  await setAccountAppearance(page, 'dark');
  await page.goto('/me/');
  await shot(page, 'participant-dashboard-dark-desktop.png', {}, true);
  await page.goto('/discover/');
  await expect(page.locator('#discovery-map')).toHaveCount(0);
  await shot(page, 'discovery-dark-desktop.png', {}, true);
  await enableDiscoveryNearby(page);
  await stableDiscoveryMap(page);
  await shot(page, 'discovery-nearby-dark-desktop.png', {}, true);

  await page.context().clearCookies();
  await login(page, 'scanner@e2e.makolo.test');
  await setAccountAppearance(page, 'dark');
  await page.goto('/scanner/event/festival-makolo-e2e/');
  await stableScanner(page);
  await assertDesktopShellStable(page);
  await shot(page, 'scanner-dark-desktop.png', {}, true);
});


test.skip('representative mobile surfaces @visual @mobile @mobile-only', async ({ page }) => {
  await usePublicLight(page);
  await stabilizePublicHome(page);
  await shot(page, 'home-light-mobile.png');
  await page.goto('/discover/');
  await expect(page.locator('#discovery-map-panel')).toHaveCount(0);
  await shot(page, 'discovery-light-mobile.png');

  await login(page, 'visual.participant@e2e.makolo.test');
  await setAccountAppearance(page, 'light');
  await page.goto('/me/');
  await shot(page, 'participant-dashboard-light-mobile.png');

  await page.context().clearCookies();
  await login(page, 'scanner@e2e.makolo.test');
  await setAccountAppearance(page, 'light');
  await page.goto('/scanner/event/festival-makolo-e2e/');
  await stableScanner(page);
  await shot(page, 'scanner-light-mobile.png');
});

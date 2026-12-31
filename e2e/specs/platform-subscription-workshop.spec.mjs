import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';
import { expectNoSeriousAxeViolations } from '../helpers/accessibility.mjs';

for (const width of [390, 820, 1280]) {
  test(`Subscription owner workshop stays in Platform at ${width}px`, async ({ page }) => {
    await page.setViewportSize({ width, height: 844 });
    await login(page, 'staff@e2e.makolo.test');
    await page.goto('/platform/subscriptions/');
    await page.getByRole('link', { name: 'Gestion des abonnements' }).click();
    await expect(page.getByRole('heading', { name: 'Abonnements', level: 1 })).toBeVisible();
    const tabs = page.getByRole('navigation', { name: 'Ateliers des abonnements' });
    await expect(tabs.getByRole('link', { name: 'Vue d’ensemble' })).toHaveAttribute('aria-current', 'page');
    await expect(page.locator('#mobile-primary-nav')).toHaveCount(0);
    await expect(page.locator('script[src*="workspace-runtime.js"]')).toHaveCount(0);
    await expect(page.locator('.platform-workshop')).toHaveAttribute('hx-history', 'false');
    const hub = await page.request.get('/operations/subscriptions/');
    expect(hub.headers()['cache-control']).toContain('no-store');
    await tabs.getByRole('link', { name: 'Catalogue' }).click();
    await expect(tabs.getByRole('link', { name: 'Catalogue' })).toHaveAttribute('aria-current', 'page');
    await expect(page.getByRole('heading', { name: 'Abonnements', level: 1 })).toBeVisible();
    // Visibility of the navigation and heading can precede the stylesheet
    // responses after the document navigation. Measure the rendered layout,
    // not the temporary mix of owner and Platform styles during loading.
    await expect(page).toHaveURL(/\/operations\/subscriptions\/catalog\/$/);
    await page.waitForLoadState('load');
    const layoutAssets = await page.evaluate(async () => {
      await document.fonts.ready;
      const activeStyles = [...document.querySelectorAll('link[rel="stylesheet"]')]
        .filter(link => link.sheet && !link.disabled &&
          (!link.media || window.matchMedia(link.media).matches))
        .map(link => new URL(link.href).pathname);
      return {
        makolo: activeStyles.some(path => /\/dist\/makolo(?:\.[a-f0-9]+)?\.css$/.test(path)),
        platform: activeStyles.some(path => /\/css\/platform(?:\.[a-f0-9]+)?\.css$/.test(path)),
        workshop: activeStyles.some(path => /\/css\/platform-workshop(?:\.[a-f0-9]+)?\.css$/.test(path)),
      };
    });
    expect(layoutAssets).toEqual({ makolo: true, platform: true, workshop: true });
    await expect(page.getByRole('searchbox', { name: 'Rechercher une offre' })).toBeVisible();
    const layout = await page.evaluate(expectedWidth => {
      const scrollWidth = document.documentElement.scrollWidth;
      if (scrollWidth <= expectedWidth + 1) return { scrollWidth, overflows: [] };
      return {
        scrollWidth,
        overflows: Array.from(document.querySelectorAll('.platform-workshop *'))
          .map(element => ({ element, rect: element.getBoundingClientRect() }))
          .filter(({ rect }) => rect.right > expectedWidth + 1)
          .slice(0, 12)
          .map(({ element, rect }) => ({
            tag: element.tagName, className: element.getAttribute('class'),
            right: Math.round(rect.right), width: Math.round(rect.width),
          })),
      };
    }, width);
    expect(layout.scrollWidth, JSON.stringify(layout.overflows)).toBeLessThanOrEqual(width + 1);
    await expectNoSeriousAxeViolations(page);
    await tabs.getByRole('link', { name: 'Support' }).click();
    await expect(tabs.getByRole('link', { name: 'Support' })).toHaveAttribute('aria-current', 'page');
    if (width <= 800) await page.locator('.platform-navigation-disclosure > summary').click();
    await expect(page.getByRole('navigation', { name: 'Navigation Platform' })).toBeVisible();
    await page.getByRole('link', { name: 'Retour à Makolo Platform' }).click();
    await expect(page.getByRole('link', { name: 'Gestion des abonnements' })).toBeVisible();
  });
}

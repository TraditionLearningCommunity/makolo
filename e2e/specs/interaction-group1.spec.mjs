import { staticAsset } from '../helpers/static-assets.mjs';
import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';

const primary = [
  { path: '/me/', surface: 'now' },
  { path: '/discover/', surface: 'discover' },
  { path: '/me/ongoing/', surface: 'ongoing' },
  { path: '/me/moi/', surface: 'me' },
  { path: '/mark/', surface: 'mark' },
];

test('Group 1: every principal Web surface shares a single interaction stylesheet', async ({ page }) => {
  test.setTimeout(90_000);
  await login(page, 'participant@e2e.makolo.test');
  for (const item of primary) {
    await page.goto(item.path);
    await expect(staticAsset(page, 'css/makolo-interactions.css')).toHaveCount(1);
    await expect(staticAsset(page, 'js/makolo-interactions-f2.js')).toHaveCount(1);
    if (item.surface === 'discover') {
      await expect(page.locator('.mk-discovery-workspace')).toBeVisible();
    } else {
      await expect(page.locator('[data-mk-surface="' + item.surface + '"]')).toBeVisible();
    }
  }
});

test('Group 1: Discover uses shared action skins but preserves owner-backed GET search', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.goto('/discover/');
  const search = page.locator('#discovery-search-form');
  await expect(search).toHaveAttribute('method', 'get');
  const action = search.getByRole('button', { name: 'Découvrir' });
  await expect(action).toHaveClass(/mk-action-button/);
  await expect(action).toHaveAttribute('data-variant', 'primary');
  const presentation = await action.evaluate((button) => ({
    minHeight: parseFloat(getComputedStyle(button).minHeight),
    background: getComputedStyle(button).backgroundColor,
  }));
  expect(presentation.minHeight).toBeGreaterThanOrEqual(44);
  expect(presentation.background).not.toBe('rgba(0, 0, 0, 0)');
  await expect(page.locator('.mk-discovery-workspace[data-mk-query-local="true"]')).toHaveCount(0);
});

test('Group 1: Now and Ongoing retain owner actions with shared presentation', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.goto('/me/');
  const nowLegacy = page.locator('[data-mk-surface="now"] .mk-now-cta:not(.mk-action-button)');
  await expect(nowLegacy).toHaveCount(0);
  const directActions = page.locator('[data-mk-surface="now"] form[data-now-direct]');
  expect(await directActions.evaluateAll((forms) => forms.every(
    (form) => form.method.toLowerCase() === 'post' &&
      Boolean(form.querySelector('input[name="csrfmiddlewaretoken"]'))
  ))).toBe(true);
  await page.goto('/me/ongoing/');
  const ongoingLegacy = page.locator('[data-mk-surface="ongoing"] .mk-ongoing-unit__primary:not(.mk-action-button)');
  await expect(ongoingLegacy).toHaveCount(0);
  await expect(page.locator('[data-mk-surface="ongoing"]')).toBeVisible();
});

test('Group 1: Moi and Mark use canonical text/primary action components', async ({ page }) => {
  await login(page, 'participant@e2e.makolo.test');
  await page.goto('/me/moi/');
  await expect(staticAsset(page, 'css/me-n1.css', 'head')).toHaveCount(1);
  await expect(staticAsset(page, 'css/me-n1.css', 'main')).toHaveCount(0);
  const passport = page.getByRole('link', { name: /Modifier mon passeport/ });
  await expect(passport).toHaveClass(/mk-action-button/);
  await expect(passport).toHaveAttribute('data-variant', 'link');
  await page.goto('/mark/');
  // Mark retains its dedicated compose control, not the former generic Continue.
  const send = page.getByRole('button', { name: 'Envoyer votre demande', exact: true });
  await expect(send).toHaveClass(/mk-mark-send/);
  await expect(send).toHaveAttribute('type', 'submit');
  await expect(page.locator('form[data-mk-mark-form]')).toHaveAttribute('method', 'post');
  await expect(send).toBeDisabled();
  await page.getByRole('textbox', { name: 'Votre demande', exact: true }).fill('Retrouve mon billet');
  await expect(send).toBeEnabled();
});

test('Group 1: mobile Web keeps action targets accessible @mobile', async ({ page }) => {
  test.setTimeout(60_000);
  await login(page, 'participant@e2e.makolo.test');
  for (const [path,role,accessible] of [
    ['/discover/', 'button', 'Découvrir'],
    ['/me/moi/', 'link', /Modifier mon passeport/],
    ['/mark/', 'button', 'Envoyer votre demande'],
  ]) {
    await page.goto(path);
    const action = page.getByRole(role, { name: accessible }).first();
    await expect(action).toBeVisible();
    const dimensions = await action.evaluate(async (node) => {
      // Measure the settled target, not a fractional translateY during page entrance.
      const pageEntrance = node.closest('.mk-page');
      if (pageEntrance) {
        const entranceAnimations = pageEntrance.getAnimations().filter(animation =>
          ['mk-page-in', 'mk-page-in-accessible'].includes(animation.animationName));
        await Promise.all(entranceAnimations.map(animation => animation.finished));
      }
      const box = node.getBoundingClientRect();
      return { height: box.height, width: box.width };
    });
    expect(dimensions.height).toBeGreaterThanOrEqual(44);
    expect(dimensions.width).toBeGreaterThanOrEqual(44);
  }
});

test('Group 1: public Discover receives the same shared control CSS and behavior', async ({ page }) => {
  await page.goto('/discover/');
  await expect(staticAsset(page, 'css/makolo-interactions.css')).toHaveCount(1);
  await expect(staticAsset(page, 'js/makolo-interactions.js')).toHaveCount(1);
  await expect(staticAsset(page, 'js/makolo-interactions-f2.js')).toHaveCount(1);
  const search = page.locator('#discovery-search-form');
  await expect(search).toHaveAttribute('method', 'get');
  const action = search.getByRole('button', { name: 'Découvrir' });
  await expect(action).toHaveAttribute('data-variant', 'primary');
  await expect(action).toHaveClass(/mk-action-button/);
  const minimum = await action.evaluate((node) => parseFloat(getComputedStyle(node).minHeight));
  expect(minimum).toBeGreaterThanOrEqual(44);
});

test('Group 1: primary shared actions keep contrast and focus in both themes', async ({ page }) => {
  test.setTimeout(90_000);
  await login(page, 'scanner@e2e.makolo.test');
  const originalTheme = await page.locator('html').getAttribute('data-theme-preference');
  const labels = { light: 'Clair', dark: 'Sombre', system: 'Système' };
  expect(Object.keys(labels)).toContain(originalTheme);
  const targets = [
    ['/scanner/event/festival-makolo-e2e/', 'link', 'Smart Access Live'],
    ['/scanner/event/festival-makolo-e2e/', 'button', 'Vérifier le billet'],
    ['/discover/', 'button', 'Découvrir'],
  ];
  async function appearance(theme) {
    await page.goto('/account/settings/#appearance');
    await page.getByLabel(labels[theme], { exact: true }).check();
    await page.getByRole('button', { name: 'Appliquer l’apparence' }).click();
    await expect(page.locator('html')).toHaveAttribute('data-theme-preference', theme);
  }
  async function sample(action) {
    return action.evaluate(async node => {
      const entrance = node.closest('.mk-page');
      await Promise.all((entrance?.getAnimations() ?? []).filter(animation =>
        ['mk-page-in', 'mk-page-in-accessible'].includes(animation.animationName)
      ).map(animation => animation.finished));
      await Promise.all(node.getAnimations().filter(animation =>
        ['background-color', 'color', 'border-color'].includes(animation.transitionProperty)
      ).map(animation => animation.finished));
      const s = getComputedStyle(node);
      const box = node.getBoundingClientRect();
      const rgb = value => {
        if (/^#[0-9a-f]{6}$/i.test(value)) {
          return [1, 3, 5].map(offset => Number.parseInt(value.slice(offset, offset + 2), 16));
        }
        const parts = value.match(/[\d.]+/g)?.map(Number) ?? [];
        if (parts.length < 3 || (parts.length === 4 && parts[3] !== 1)) {
          throw Error('Unexpected transparent/non-RGB control color: ' + value);
        }
        return parts.slice(0, 3);
      };
      const luminance = color => rgb(color).map(value => {
        const channel = value / 255;
        return channel <= .04045 ? channel / 12.92 : ((channel + .055) / 1.055) ** 2.4;
      }).reduce((sum, value, index) => sum + value * [.2126, .7152, .0722][index], 0);
      const contrast = (left, right) => {
        const pair = [luminance(left), luminance(right)].sort((a, b) => b - a);
        return (pair[0] + .05) / (pair[1] + .05);
      };
      const surface = s.getPropertyValue('--mk-surface-solid').trim();
      return {
        color: s.color, background: s.backgroundColor,
        textContrast: contrast(s.color, s.backgroundColor),
        borderContrast: s.borderTopColor === 'rgba(0, 0, 0, 0)'
          ? null : contrast(s.borderTopColor, surface),
        outlineColor: s.outlineColor, outlineContrast: contrast(s.outlineColor, surface),
        width: box.width, height: box.height, focused: node.matches(':focus-visible'),
        outline: s.outlineStyle, outlineWidth: parseFloat(s.outlineWidth),
        outlineOffset: parseFloat(s.outlineOffset),
      };
    });
  }
  try {
    for (const theme of ['light', 'dark']) {
      await appearance(theme);
      for (const [path, role, name] of targets) {
        await page.goto(path);
        const action = page.getByRole(role, { name, exact: true }).first();
        await expect(action).toHaveAttribute('data-variant', 'primary');
        await expect(action).toBeVisible();
        await expect(action).toBeEnabled();
        const normal = await sample(action);
        expect(normal.textContrast, JSON.stringify({ theme, name, normal })).toBeGreaterThanOrEqual(4.5);
        expect(normal.width).toBeGreaterThanOrEqual(44);
        expect(normal.height).toBeGreaterThanOrEqual(44);
        if (theme === 'dark') expect(normal.borderContrast).toBeGreaterThanOrEqual(3);
        await action.hover();
        const hover = await sample(action);
        expect(hover.background).not.toBe(normal.background);
        expect(hover.textContrast, JSON.stringify({ theme, name, hover })).toBeGreaterThanOrEqual(4.5);
        expect(hover.width).toBe(normal.width);
        expect(hover.height).toBe(normal.height);
        await page.keyboard.press('Tab');
        await action.focus();
        const focus = await sample(action);
        expect(focus.focused).toBe(true);
        expect(focus.outline).not.toBe('none');
        expect(focus.outlineWidth).toBeGreaterThanOrEqual(2);
        expect(focus.outlineOffset).toBeGreaterThanOrEqual(2);
        expect(focus.outlineContrast).toBeGreaterThanOrEqual(3);
        expect(focus.textContrast).toBeGreaterThanOrEqual(4.5);
        console.log(JSON.stringify({ theme, name, normal, hover, focus }));
      }
    }
  } finally {
    // The scanner Profile is a shared test fixture, even across workers.
    await appearance(originalTheme);
    await page.reload();
    await expect(page.locator('html')).toHaveAttribute('data-theme-preference', originalTheme);
  }
});

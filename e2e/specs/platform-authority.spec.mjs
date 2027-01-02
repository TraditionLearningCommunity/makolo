import { test, expect } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';
import { expectNoSeriousAxeViolations } from '../helpers/accessibility.mjs';

test('operator inspects own Platform mandates and their current rights on Web', async ({page}) => {
  await login(page, 'staff@e2e.makolo.test');
  for (const width of [390, 820, 1366]) {
    await page.setViewportSize({width,height:900});
    await page.goto('/platform/');
    await page.getByRole('link',{name:'Mes responsabilités'}).click();
    await expect(page.getByRole('heading',{name:'Mes responsabilités'})).toBeVisible();
    const region=page.getByRole('region',{name:'Tableau des mandats en vigueur'});
    await expect(region.getByRole('table')).toBeVisible();
    await expect(region.getByRole('rowheader',{name:/Administrateur Makolo/})).toBeVisible();
    await expect(page.getByRole('heading',{name:'Droits effectifs sur Makolo Platform'})).toBeVisible();
    await region.focus();
    await expect(region).toBeFocused();
    expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(width+1);
    await expectNoSeriousAxeViolations(page);
  }
});

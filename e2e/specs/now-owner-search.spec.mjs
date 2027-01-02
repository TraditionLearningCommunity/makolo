import { expect, test } from '../fixtures/makolo.mjs';
import { login } from '../helpers/auth.mjs';

const SPACE = '/spaces/makolo-e2e-events/';

test('Now Space owner search preserves criteria and partial coverage @mobile', async ({ page }) => {
  await login(page, 'owner@e2e.makolo.test');
  await page.setViewportSize({width:390,height:844});
  await page.goto(SPACE);
  const tools = page.locator('form[data-now-tools]');
  await expect(tools).toBeVisible();
  const search = tools.getByRole('searchbox');
  const absent = 'sans-correspondance-e2e-now-7241';
  await search.fill(absent);
  await tools.getByRole('button', {name:'Rechercher les situations'}).click();
  await expect(page).toHaveURL(url => url.searchParams.get('q') === absent);
  await expect(page.locator('#now-infinite')).toHaveAttribute('data-coverage','partial');
  await expect(tools).toBeVisible();
  await expect(search).toHaveValue(absent);

  await tools.getByRole('radio',{name:'Makolo Live'}).check();
  await expect(page).toHaveURL(url => url.searchParams.get('q') === absent &&
    url.searchParams.get('category') === 'live' &&
    url.searchParams.get('responsibility') === 'all');
  await expect(page.locator('#now-infinite')).toHaveAttribute('data-targeted','1');
  await expect(page.locator('#now-infinite')).toHaveAttribute('data-coverage','partial');
  await expect(page.getByText('Tout est en ordre. ✓',{exact:true})).toHaveCount(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
});

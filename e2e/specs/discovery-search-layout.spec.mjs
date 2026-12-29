import { test, expect } from '../fixtures/makolo.mjs';

async function assertSearchTextClearsIcon(page) {
  await page.goto('/discover/');
  const query = page.locator('#discover-query');
  await expect(query).toBeVisible();
  const geometry = await query.evaluate(input => {
    const icon = input.parentElement.querySelector('svg, i[data-lucide="search"]');
    const fieldBox = input.getBoundingClientRect();
    const iconBox = icon.getBoundingClientRect();
    const style = getComputedStyle(input);
    const textLeft = fieldBox.left + parseFloat(style.borderLeftWidth) + parseFloat(style.paddingLeft);
    return { iconWidth: iconBox.width, gap: textLeft - iconBox.right };
  });
  expect(geometry.iconWidth).toBeGreaterThan(0);
  expect(geometry.gap).toBeGreaterThanOrEqual(8);
}

test('Discovery leading search icon leaves space for input text', async ({ page }) => {
  await assertSearchTextClearsIcon(page);
});

test('Discovery leading search icon leaves space for input text @mobile', async ({ page }) => {
  await assertSearchTextClearsIcon(page);
});

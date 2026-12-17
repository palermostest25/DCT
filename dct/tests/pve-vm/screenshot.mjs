// Real screenshots of the DCT panel from the disposable Proxmox VE test VM.
// Usage: node screenshot.mjs OUTPUT_DIR   (PVE web interface forwarded to https://127.0.0.1:8006)
import { chromium } from 'playwright';
import { mkdirSync } from 'node:fs';

const out = process.argv[2];
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const page = await browser.newPage({ ignoreHTTPSErrors: true, viewport: { width: 1440, height: 860 }, colorScheme: 'light' });
await page.goto('https://127.0.0.1:8006/', { waitUntil: 'networkidle' });
await page.locator('input[name="username"]').fill('root');
await page.locator('input[name="password"]').fill(process.env.PVE_PASSWORD);
await page.keyboard.press('Enter');
// The no-subscription notice.
await page.getByRole('button', { name: 'OK' }).click({ timeout: 20000 }).catch(() => {});
await page.locator('.x-tree-node-text', { hasText: /^pve$/ }).first().click();
await page.locator('.x-treelist-item-text', { hasText: /^DCT$/ }).first().click();
await page.getByText('Installed version').waitFor({ timeout: 60000 });
await page.waitForTimeout(1500);
await page.screenshot({ path: `${out}/dct-panel.png` });
await page.getByRole('button', { name: 'Switch to Original DCT' }).click();
await page.getByText('What will happen').waitFor({ timeout: 300000 });
await page.waitForTimeout(800);
await page.screenshot({ path: `${out}/dct-switch-plan.png` });
await page.getByRole('button', { name: 'Cancel' }).click();
await page.locator('.x-treelist-item-text', { hasText: /^Updates$/ }).first().click();
await page.waitForTimeout(3000);
await page.screenshot({ path: `${out}/pve-updates.png` });
await browser.close();

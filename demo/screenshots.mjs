// Opens every dashboard of the demo, reports panels with errors or no data, and saves pictures.
// Usage: node demo/screenshots.mjs [--car 2] [--no-images] [--out docs/images]
import { mkdirSync, readFileSync, readdirSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const { chromium } = createRequire(process.env.PLAYWRIGHT_FROM ?? import.meta.url)('playwright');
const base = process.env.GRAFANA_URL ?? `http://127.0.0.1:${process.env.DEMO_PORT ?? 13900}`;
const args = process.argv.slice(2);
const option = (name, fallback) => (args.includes(name) ? args[args.indexOf(name) + 1] : fallback);
const car = option('--car', '1');
const out = resolve(root, option('--out', 'docs/images'));
const images = !args.includes('--no-images');
mkdirSync(out, { recursive: true });

const flatten = (panels) => panels.flatMap((p) => [p, ...flatten(p.panels ?? [])]);
const browser = await chromium.launch({
  executablePath: process.env.CHROMIUM || undefined,
  args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
});
let problems = 0;

for (const file of readdirSync(join(root, 'dashboards')).filter((f) => f.endsWith('.json')).sort()) {
  const dashboard = JSON.parse(readFileSync(join(root, 'dashboards', file)));
  const panels = new Map(flatten(dashboard.panels).map((p) => [String(p.id), p]));
  const context = await browser.newContext({
    viewport: { width: 1600, height: 1000 }, timezoneId: 'Europe/Berlin', locale: 'en-GB',
  });
  const page = await context.newPage();
  const errors = new Set();
  const rows = new Map();
  const slow = new Map();
  page.on('pageerror', (e) => errors.add(`page: ${e.message}`));
  page.on('response', async (response) => {
    if (!response.url().includes('/api/ds/query')) return;
    const id = response.request().headers()['x-panel-id'];
    const name = id ? `${id} ${panels.get(id)?.title}` : 'variable';
    const body = await response.json().catch(() => ({}));
    slow.set(name, response.request().timing().responseStart);
    for (const [ref, result] of Object.entries(body.results ?? {})) {
      if (result.error) errors.add(`${name} [${ref}]: ${result.error}`);
      const count = (result.frames ?? []).reduce((n, f) => n + (f.data?.values?.[0]?.length ?? 0), 0);
      rows.set(name, (rows.get(name) ?? 0) + count);
    }
    if (body.message && !body.results) errors.add(`${name}: ${body.message}`);
  });
  await page.goto(`${base}/d/${dashboard.uid}?theme=dark&kiosk&var-car_id=${car}`, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(5000);
  const height = await page.evaluate(() => Math.max(
    document.documentElement.scrollHeight,
    ...[...document.querySelectorAll('*')]
      .filter((e) => e.scrollHeight > e.clientHeight + 50 && getComputedStyle(e).overflowY !== 'visible')
      .map((e) => e.scrollHeight)));
  await page.setViewportSize({ width: 1600, height: Math.min(height + 40, 12000) });
  await page.waitForTimeout(2000);
  await page.waitForLoadState('networkidle', { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(3000);

  const empty = [...rows].filter(([, n]) => n === 0).map(([name]) => name);
  const shown = await page.evaluate(() => [...document.querySelectorAll('[data-testid^="data-testid Panel header"]')]
    .filter((e) => /\bNo data\b|Panel plugin not found|error occurred/i.test(e.innerText) && e.innerText.length < 400)
    .map((e) => e.getAttribute('data-testid').slice(25)));
  const top = [...slow].sort((a, b) => b[1] - a[1])[0];
  console.log(`${dashboard.uid}: ${rows.size} panels with queries, slowest ${top?.[0]} ${Math.round(top?.[1] ?? 0)} ms`);
  for (const e of errors) console.log(`  ERROR ${e}`);
  for (const e of new Set([...empty, ...shown])) console.log(`  EMPTY ${e}`);
  problems += errors.size;
  if (images) await page.screenshot({ path: join(out, `${dashboard.uid.replace('drive-atlas-', '')}.png`) });
  await context.close();
}
await browser.close();
process.exit(problems ? 1 : 0);

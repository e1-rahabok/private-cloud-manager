// Page test T-PCMSEC-003d: every PCM page loads under the Content-Security-Policy with no console error from it, and its scripts run, in a real browser.
// GENERATED from spec/requirements/security.md. Do not edit by hand (D-070).
// Run from the repository root:  node pcm/core/tests/security-headers.page.test.mjs
import { spawn } from 'node:child_process';
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');

const ROOT = new URL('../../../', import.meta.url).pathname;
const PORT = 8794;
const NOW = encodeURIComponent('2026-10-19T10:05:00+08:00');
const PAGES = ['/exec', '/noc', '/noc/wall', '/noc/alerts', '/noc/shift', '/noc/alert/inc-fr-s-02', '/l2', '/capacity', '/capacity/clusters',
  '/capacity/demand', '/capacity/what-if', '/capacity/plan', '/capacity/waste', '/docs', '/docs/threshold/th-cluster-perf-red'];
const server = spawn('python3', ['-m', 'pcm.core.server', '--port', String(PORT)], { cwd: ROOT, stdio: 'inherit', env: { ...process.env, PCM_DB: ':memory:' } });
for (let i = 0; i < 60; i++) { try { await fetch(`http://127.0.0.1:${PORT}/exec`); break; } catch { await new Promise(r => setTimeout(r, 250)); } }
const browser = await chromium.launch();
let failed = 0;
try {
  for (const path of PAGES) {
    const page = await browser.newPage();
    const problems = [];
    page.on('console', m => { if (m.type() === 'error') problems.push('console: ' + m.text()); });
    page.on('pageerror', e => problems.push('script error: ' + e.message));
    await page.addInitScript(() => document.addEventListener('securitypolicyviolation', e => (window.__csp = window.__csp || []).push(e.violatedDirective + ' ' + e.blockedURI)));
    const r = await page.goto(`http://127.0.0.1:${PORT}${path}?now=${NOW}`, { waitUntil: 'networkidle' });
    const csp = r.headers()['content-security-policy'] || '';
    const violations = await page.evaluate(() => window.__csp || []);
    // Scripts run: the demo switcher (a script of the same origin) added its element, and the page's own inline script filled the page.
    await page.waitForSelector('#demo-switcher', { timeout: 10000 }).catch(() => problems.push('the switcher script did not run'));
    const text = (await page.innerText('body')).trim();
    if (!/frame-ancestors 'none'/.test(csp)) problems.push('no policy on the response');
    if (r.headers()['x-content-type-options'] !== 'nosniff') problems.push('no nosniff');
    if (violations.length) problems.push('policy violations: ' + violations.join('; '));
    if (text.length < 80 || /^loading/i.test(text)) problems.push('the page did not fill: ' + text.slice(0, 60));
    const ok = r.status() === 200 && !problems.length;
    if (!ok) failed++;
    console.log(`${ok ? 'PASS' : 'FAIL'} T-PCMSEC-003d ${path}${ok ? '' : ' - ' + r.status() + ' ' + problems.join(' | ')}`);
    await page.close();
  }
} finally {
  await browser.close(); server.kill();
}
console.log(failed ? `${failed} FAILED` : 'all passed');
process.exit(failed ? 1 : 0);

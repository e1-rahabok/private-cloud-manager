// Page tests for the public demo (T-PUBLIC-001a, T-PUBLIC-003a, T-PUBLIC-003b), in a real browser.
// GENERATED from spec/requirements/public-demo.md. Do not edit by hand (D-070).
// Run from the repository root:  node pcm/core/tests/public.page.test.mjs
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');

const ROOT = new URL('../../../', import.meta.url).pathname;
const NOW = encodeURIComponent('2026-10-19T10:05:00+08:00');
const E2_PORT = 8791, CLOSED_PORT = 8792, OPEN_PORT = 8793;
// A fake Agent E2: it records what PCM sends and the secret it sends it with.
const seen = [];
const fake = createServer((req, res) => {
  let b = ''; req.on('data', c => { b += c; }); req.on('end', () => {
    const send = d => { res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify(d)); };
    if (req.url === '/v1/health') return send({ ok: true, model: 'fake-model' });
    const body = JSON.parse(b || '{}');
    if (req.url === '/v1/topic') return send({ continues: false, by: 'first' });
    if (req.url === '/v1/suggest') return send({ questions: ['Why is Cluster Performance low?'], situation: null });
    seen.push({ url: req.url, auth: req.headers.authorization || null, body });
    send({ type: 'answer', content: 'Fine.', lead: 'A short opening.', questions: [], sources: [], model: 'fake-model', knowledge_commit: 'abc1234', usage: { prompt_tokens: 100, completion_tokens: 50 } });
  });
});
await new Promise(r => fake.listen(E2_PORT, '127.0.0.1', r));
const start = (port, extra) => spawn('python3', ['-m', 'pcm.core.server', '--port', String(port)], { cwd: ROOT, stdio: 'inherit',
  env: { ...process.env, PCM_DEPLOYMENT_MODE: 'public', PCM_DB: ':memory:', PCM_AGENT_E2_URL: `http://127.0.0.1:${E2_PORT}`, PCM_AGENT_E2_SECRET: 'demo-secret', ...extra } });
const closed = start(CLOSED_PORT, {}), open = start(OPEN_PORT, { PCM_PUBLIC_QUESTIONS: 'open' });
for (const port of [CLOSED_PORT, OPEN_PORT]) {
  for (let i = 0; i < 60; i++) { try { await fetch(`http://127.0.0.1:${port}/exec`); break; } catch { await new Promise(r => setTimeout(r, 250)); } }
}
const results = [];
const check = (id, ok, detail = '') => { results.push(ok); console.log(`${ok ? 'PASS' : 'FAIL'} ${id}${detail ? ' - ' + detail : ''}`); };
const browser = await chromium.launch();
try {
  const base = p => `http://127.0.0.1:${p}`;
  // T-PUBLIC-001a: every synthetic page opens with its title; the drop-down holds six roles and no live entry; the live address answers 404; noindex.
  const page = await browser.newPage();
  const titles = {};
  for (const path of ['/exec', '/noc/wall', '/noc/alert/inc-fr-s-02', '/l2', '/capacity', '/docs/threshold/th-cluster-perf-red']) {
    const r = await page.goto(`${base(OPEN_PORT)}${path}?now=${NOW}`);
    await page.waitForSelector('#demo-switcher');
    titles[path] = { status: r.status(), title: await page.title(), robots: r.headers()['x-robots-tag'] };
  }
  const options = await page.$$eval('#demo-switcher option', os => os.map(o => o.textContent));
  const live = [await fetch(`${base(OPEN_PORT)}/live/l2`), await fetch(`${base(OPEN_PORT)}/api/live/l2/`)];
  check('T-PUBLIC-001a', Object.values(titles).every(t => t.status === 200 && t.title && /noindex/.test(t.robots || '')) && options.length === 6
    && !options.some(o => /live/i.test(o)) && live.every(r => r.status === 404 && /noindex/.test(r.headers.get('x-robots-tag') || '')), JSON.stringify({ options }));
  // T-PUBLIC-003b, closed: the panel shows the notice and the stored explanations; no call reached Agent E2.
  const before = seen.length;
  const p2 = await browser.newPage();
  await p2.goto(`${base(CLOSED_PORT)}/l2?now=${NOW}`);
  await p2.click('#e2top'); await p2.waitForSelector('#e2q');
  await p2.waitForSelector('#e2 .e2down');
  const downText = await p2.innerText('#e2 .e2down');
  check('T-PUBLIC-003b-panel', /open soon/i.test(downText) && !/not available/i.test(downText), downText);
  await p2.fill('#e2q', 'Why is Cluster Performance low in Lyon?'); await p2.press('#e2q', 'Enter');
  await p2.waitForSelector('#e2 [data-closed]', { timeout: 15000 });
  const closedText = await p2.innerText('#e2 [data-closed]');
  check('T-PUBLIC-003b', /open soon/i.test(closedText) && seen.length === before, closedText);
  // T-PUBLIC-003a: open, a question gets an answer with the AI note; PCM sent the demo's own secret and synthetic facts only; the page holds no key.
  const p3 = await browser.newPage();
  await p3.goto(`${base(OPEN_PORT)}/l2?now=${NOW}`);
  await p3.click('#e2top'); await p3.waitForSelector('#e2q');
  await p3.fill('#e2q', 'Why is Cluster Performance low in Lyon?'); await p3.press('#e2q', 'Enter');
  await p3.waitForSelector('#e2 .e2a:not([data-closed])', { timeout: 60000 });
  const answerText = await p3.innerText('#e2 .e2a');
  const html = await p3.content();
  const asked = seen.filter(s => s.url === '/v1/answer');
  check('T-E2-016d-empty', /no sources/i.test(await p3.innerText('#e2 .e2a')) && !(await p3.$('#e2 .e2src details')) && !/Sources \(0\)|0 sources/i.test(answerText), 'an answer that cites no file shows No sources');
  check('T-PUBLIC-001a-note', /written by AI from a knowledge base that is still being reviewed/i.test(answerText), answerText.slice(0, 80));
  check('T-PUBLIC-003a', asked.length === 1 && asked.every(s => s.auth === 'Bearer demo-secret') && !/demo-secret|vck_|VCFOPS/i.test(html)
    && !JSON.stringify(asked.map(s => s.body)).match(/vcfops|\/live\//i));
} finally {
  await browser.close(); closed.kill(); open.kill(); fake.close();
}
const failed = results.filter(r => !r).length;
console.log(failed ? `${failed} FAILED` : 'all passed');
process.exit(failed ? 1 : 0);

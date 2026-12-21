#!/usr/bin/env node
/**
 * smoke_viewer.mjs — Smoke test automatizado del visor web Three.js con Playwright.
 *
 * Levanta un servidor HTTP local sobre la raiz del repo, carga index.html en Chromium,
 * espera a que cargue el GLB, captura las 10 camaras + puertas abiertas (piloto y ambas),
 * y falla (exit code != 0) si ocurre cualquier error de consola, pageerror o peticion fallida.
 *
 * Uso:
 *   node scripts/smoke_viewer.mjs --out blender/audit_out/baseline/viewer_smoke [--no-fail]
 */
import fs from 'node:fs';
import path from 'node:path';
import http from 'node:http';
import { execFileSync } from 'node:child_process';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
let playwright;
try {
  playwright = require('playwright');
} catch {
  const globalRoot = execFileSync('npm', ['root', '-g'], { encoding: 'utf8' }).trim();
  playwright = require(path.join(globalRoot, 'playwright'));
}

const args = process.argv.slice(2);
const noFail = args.includes('--no-fail');
const outIdx = args.indexOf('--out');
const outDir = path.resolve(outIdx >= 0 && args[outIdx + 1] ? args[outIdx + 1] : 'blender/audit_out/baseline/viewer_smoke');
fs.mkdirSync(outDir, { recursive: true });

const repoRoot = path.resolve('.');
const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.wasm': 'application/wasm',
  '.json': 'application/json',
  '.svg': 'image/svg+xml',
};

const server404s = [];
const server = http.createServer((req, res) => {
  const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
  const rel = urlPath === '/' ? 'index.html' : urlPath.replace(/^\/+/, '');
  const full = path.resolve(repoRoot, rel);
  if (!full.startsWith(repoRoot) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
    server404s.push(urlPath);
    res.writeHead(404);
    res.end('Not Found');
    return;
  }
  const ext = path.extname(full).toLowerCase();
  res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
  fs.createReadStream(full).pipe(res);
});

await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
const { port } = server.address();
const baseUrl = `http://127.0.0.1:${port}/index.html`;

const consoleErrors = [];
const pageErrors = [];
const failedRequests = [];

function findChromiumExecutable() {
  const candidates = [
    process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH,
    '/opt/ms-playwright',
    '/usr/bin/chromium',
    '/usr/bin/chromium-browser',
    '/usr/bin/google-chrome',
  ].filter(Boolean);
  for (const c of candidates) {
    if (fs.existsSync(c) && fs.statSync(c).isFile()) return c;
    if (fs.existsSync(c) && fs.statSync(c).isDirectory()) {
      const dirs = fs.readdirSync(c).filter((d) => d.startsWith('chromium-')).sort().reverse();
      for (const d of dirs) {
        for (const sub of ['chrome-linux64/chrome', 'chrome-linux/chrome']) {
          const p = path.join(c, d, sub);
          if (fs.existsSync(p)) return p;
        }
      }
    }
  }
  return undefined;
}

const launchOpts = {
  headless: true,
  args: [
    '--use-gl=angle',
    '--use-angle=swiftshader',
    '--enable-webgl',
    '--ignore-gpu-blocklist',
    '--no-sandbox',
  ],
};
const fallbackExe = findChromiumExecutable();
if (fallbackExe) launchOpts.executablePath = fallbackExe;

const browser = await playwright.chromium.launch(launchOpts);

async function waitFrames(page, nFrames = 14) {
  await page.evaluate(
    (n) =>
      new Promise((resolve) => {
        let count = 0;
        function step() {
          if (++count >= n) resolve();
          else requestAnimationFrame(step);
        }
        requestAnimationFrame(step);
      }),
    nFrames
  );
}

try {
  const page = await browser.newPage({
    viewport: { width: 1280, height: 720 },
    deviceScaleFactor: 1,
    reducedMotion: 'reduce',
  });
  page.on('console', (msg) => {
    if (msg.type() === 'error') {
      consoleErrors.push(msg.text());
    }
  });
  page.on('pageerror', (err) => {
    pageErrors.push(err.message || String(err));
  });
  page.on('requestfailed', (req) => {
    failedRequests.push(`${req.method()} ${req.url()} -> ${req.failure()?.errorText || 'failed'}`);
  });
  page.on('response', (res) => {
    if (res.status() >= 400) {
      failedRequests.push(`${res.status()} ${res.url()}`);
    }
  });

  console.log(`[smoke_viewer] Loading ${baseUrl} ...`);
  await page.goto(baseUrl, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForFunction(
    () => {
      const ov = document.getElementById('loader-overlay');
      return ov && ov.classList.contains('done');
    },
    { timeout: 90000 }
  );
  await waitFrames(page, 3);

  const statsText = await page.textContent('#mesh-stats');
  console.log(`[smoke_viewer] Loaded! HUD stats: ${statsText?.trim()}`);

  const cameras = ['hero', 'side', 'rear', 'front', 'wheel', 'engine', 'exhaust', 'interior', 'doors', 'top'];
  for (let i = 0; i < cameras.length; i++) {
    const cam = cameras[i];
    const btn = page.locator(`.cam-btn[data-cam="${cam}"]`);
    await btn.scrollIntoViewIfNeeded();
    await btn.click();
    await waitFrames(page, 2);
    const shotPath = path.join(outDir, `cam_${String(i + 1).padStart(2, '0')}_${cam}.png`);
    await page.screenshot({ path: shotPath, animations: 'disabled', timeout: 90000 });
    console.log(`[smoke_viewer] Captured ${path.basename(shotPath)}`);
  }

  // Explicit door open check from hero angle (both doors open)
  await page.locator('.cam-btn[data-cam="hero"]').scrollIntoViewIfNeeded();
  await page.click('.cam-btn[data-cam="hero"]');
  await page.click('#btn-door-both');
  await waitFrames(page, 2);
  const openShot = path.join(outDir, 'cam_11_hero_doors_both.png');
  await page.screenshot({ path: openShot, animations: 'disabled', timeout: 90000 });
  console.log(`[smoke_viewer] Captured ${path.basename(openShot)}`);

  // Reset doors closed and verify 4K Gallery tab loads all 12 thumbnails cleanly (0 broken images)
  await page.click('#btn-door-closed');
  await waitFrames(page, 2);
  await page.click('#tab-gallery');
  await page.waitForTimeout(600);
  const brokenThumbs = await page.evaluate(() => {
    return Array.from(document.querySelectorAll('#gallery-grid img'))
      .filter((im) => !im.complete || im.naturalWidth === 0)
      .map((im) => im.src);
  });
  if (brokenThumbs.length > 0) {
    failedRequests.push(`Broken gallery thumbs: ${brokenThumbs.join(', ')}`);
  }
  await page.click('#close-gallery');
  await waitFrames(page, 2);
} finally {
  await browser.close();
  server.close();
}

// Build a quick contact sheet of the captured viewer cameras via Python PIL
try {
  execFileSync(
    'python3',
    [
      '-c',
      `
import glob, os
from PIL import Image, ImageDraw
files = sorted(glob.glob(os.path.join(${JSON.stringify(outDir)}, 'cam_*.png')))
if files:
    cols, cw, ch = 3, 480, 270
    rows = (len(files) + cols - 1) // cols
    sheet = Image.new('RGB', (cols * cw, rows * ch), (14, 16, 20))
    draw = ImageDraw.Draw(sheet)
    for i, fp in enumerate(files):
        r, c = divmod(i, cols)
        im = Image.open(fp).convert('RGB').resize((cw - 6, ch - 24), Image.Resampling.LANCZOS)
        sheet.paste(im, (c * cw + 3, r * ch + 22))
        draw.text((c * cw + 6, r * ch + 4), os.path.basename(fp), fill=(230, 235, 245))
    out_s = os.path.join(${JSON.stringify(outDir)}, 'viewer_smoke_sheet.jpg')
    sheet.save(out_s, quality=88)
    print('[smoke_viewer] Sheet saved ->', out_s)
`,
    ],
    { stdio: 'inherit' }
  );
} catch (e) {
  console.warn('[smoke_viewer] Could not generate contact sheet:', e.message);
}

console.log('='.repeat(72));
console.log(`VIEWER SMOKE REPORT: consoleErrors=${consoleErrors.length}, pageErrors=${pageErrors.length}, failedRequests=${failedRequests.length}, server404s=${server404s.length}`);
for (const e of consoleErrors) console.log('  [CONSOLE ERROR]', e);
for (const e of pageErrors) console.log('  [PAGE ERROR]   ', e);
for (const e of failedRequests) console.log('  [HTTP FAILED]  ', e);
for (const u of server404s) console.log('  [LOCAL 404]    ', u);
console.log('='.repeat(72));

const failed = consoleErrors.length > 0 || pageErrors.length > 0 || failedRequests.length > 0 || server404s.length > 0;
if (failed) {
  console.log('RESULT: FAIL');
  if (!noFail) process.exit(1);
} else {
  console.log('RESULT: PASS');
}

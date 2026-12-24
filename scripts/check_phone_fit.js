#!/usr/bin/env node
// Check every HTML page under writeups/ for sideways scroll at phone width.
//
// Opens each page in headless Chromium at 390 px wide and lists pages whose
// document is wider than the screen. Pages that declare a fixed 1440 px design
// board (<meta name="viewport" content="width=1440"> or data-hk-board="1440")
// are exempt.
//
//   node scripts/check_phone_fit.js                 # every page
//   node scripts/check_phone_fit.js --json out.json [files...]
//
// Exit code 1 if any page that is not exempt overflows.
const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');
const { chromium } = require('playwright');

const ROOT = path.resolve(__dirname, '..');
const WIDTH = 390;
const EXEMPT = /name="viewport"\s+content="width=1440|data-hk-board="1440"/i;

function walk(dir, out = []) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) { if (e.name !== 'kit' && e.name !== 'house-kit') walk(p, out); }
    else if (e.name.endsWith('.html')) out.push(p);
  }
  return out;
}

const probe = () => {
  const w = document.documentElement.clientWidth;
  const sw = Math.max(document.documentElement.scrollWidth, document.body ? document.body.scrollWidth : 0);
  const out = [];
  if (sw > w + 1) {
    for (const el of document.querySelectorAll('body *')) {
      const r = el.getBoundingClientRect();
      if (r.right <= w + 1 || r.width === 0) continue;
      let p = el.parentElement, clipped = false;
      while (p && p !== document.body) {
        if (/(auto|scroll|hidden|clip)/.test(getComputedStyle(p).overflowX)) { clipped = true; break; }
        p = p.parentElement;
      }
      if (clipped) continue;
      const cls = typeof el.className === 'string' && el.className ? '.' + el.className.split(' ')[0] : '';
      out.push(`${el.tagName.toLowerCase()}${cls}:${Math.round(r.right)}`);
      if (out.length > 4) break;
    }
  }
  return { w, sw, culprits: out };
};

(async () => {
  const args = process.argv.slice(2);
  let json = null;
  const ji = args.indexOf('--json');
  if (ji >= 0) { json = args[ji + 1]; args.splice(ji, 2); }
  const files = args.length ? args.map(f => path.resolve(f)) : walk(path.join(ROOT, 'writeups')).sort();
  const browser = await chromium.launch();
  const page = await (await browser.newContext({ viewport: { width: WIDTH, height: 844 } })).newPage();
  const over = [], exempt = [], rows = [];
  for (const f of files) {
    const rel = path.relative(ROOT, f);
    if (EXEMPT.test(fs.readFileSync(f, 'utf8').slice(0, 4000))) { exempt.push(rel); continue; }
    let r;
    try {
      await page.goto(pathToFileURL(f).href, { waitUntil: 'load', timeout: 30000 });
      r = await page.evaluate(probe);
    } catch (e) { r = { w: WIDTH, sw: -1, culprits: ['error: ' + String(e).slice(0, 120)] }; }
    rows.push({ page: rel, ...r });
    if (r.sw > r.w + 1 || r.sw < 0) { over.push(rel); console.log(`OVERFLOW ${rel}: ${r.sw}px  ${r.culprits.join(', ')}`); }
  }
  await browser.close();
  console.log(`\n${files.length} pages, ${exempt.length} exempt (1440 boards), ${over.length} overflow at ${WIDTH}px`);
  if (json) fs.writeFileSync(json, JSON.stringify({ width: WIDTH, checked: rows.length, exempt, overflow: over, rows }, null, 1));
  process.exit(over.length ? 1 : 0);
})();

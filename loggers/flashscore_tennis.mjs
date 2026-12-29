// Flashscore tennis results puller, browser side (Kirk 12/10, Sean 12/9 23:40 ET: results for ALL tennis incl. Challenger / ITF).
// READ-ONLY page/text reads: it opens https://www.flashscore.com/tennis/ (allowed by robots.txt; the disallowed /tennis/finished/,
// /tennis/live/, /tennis/scheduled/ are never opened) and individual /match/tennis/... pages, and reads text. It clicks NOTHING (no odds,
// no tabs, no calendar). Polite: one listing + at most MAX_DETAIL match pages per run, PAUSE_MS between page loads, one tab.
// Usage: node loggers/flashscore_tennis.mjs list OUT.json           -> {"rows": [{mid, url, home, away, header, cls, time}], "n": N}
//        node loggers/flashscore_tennis.mjs detail TARGETS.json OUT.json  -> {"details": [{mid, url, title, status, parts, crumbs, names}]}
// Parsing and the results log live in loggers/flashscore_tennis.py (tested); this file only reads the page.
import { chromium } from 'playwright';
import { readFileSync, writeFileSync } from 'node:fs';

import { LIST_JS, DETAIL_JS } from './flashscore_extract.mjs';

const PAUSE_MS = 2000, MAX_DETAIL = 120;   // 12/10: 2 runs a day instead of 12, so read more per run
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function main() {
  const [mode, a1, a2] = process.argv.slice(2);
  const browser = await chromium.launch();
  try {
    const page = await (await browser.newContext({ timezoneId: 'America/New_York', userAgent: 'Mozilla/5.0 (sharp-tracker results reader; read-only)' })).newPage();
    if (mode === 'list') {
      await page.goto('https://www.flashscore.com/tennis/', { waitUntil: 'domcontentloaded', timeout: 60000 });
      await page.waitForSelector('[id^="g_2_"]', { timeout: 45000 });
      await sleep(3000);
      const rows = await page.evaluate(LIST_JS);
      writeFileSync(a1, JSON.stringify({ rows, n: rows.length, at: new Date().toISOString() }));
      console.log(`[flashscore] listing: ${rows.length} matches`);
      if (!rows.length) process.exit(3);
    } else if (mode === 'detail') {
      const T = JSON.parse(readFileSync(a1, 'utf8')).targets.slice(0, MAX_DETAIL); const out = [];
      for (const t of T) {
        try {
          await page.goto(t.url, { waitUntil: 'domcontentloaded', timeout: 45000 });
          await page.waitForSelector('.smh__part', { timeout: 20000 }).catch(() => {});
          await sleep(1500);
          out.push({ mid: t.mid, url: t.url, ...(await page.evaluate(DETAIL_JS)) });
        } catch (e) { out.push({ mid: t.mid, url: t.url, error: String(e).slice(0, 200) }); }
        await sleep(PAUSE_MS);
      }
      writeFileSync(a2, JSON.stringify({ details: out, at: new Date().toISOString() }));
      console.log(`[flashscore] details: ${out.length} pages, ${out.filter(x => x.error).length} errors`);
    } else { console.error('usage: list OUT | detail TARGETS OUT'); process.exit(2); }
  } finally { await browser.close(); }
}

if (process.argv[1] && process.argv[1].endsWith('flashscore_tennis.mjs')) main().catch(e => { console.error(e); process.exit(1); });

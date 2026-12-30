/* Winners Circle skin (shipped Dec 9): kit masthead. The fair-price strip was removed 12/10 (Sean); fair prices stay on the Games tab. */
(function () {
  if (!window.PK) return;
  const hdr = document.querySelector('header.hdr');
  PK.mount(hdr, PK.mast({
    word: 'Winners', em: ' Circle', href: './', tagline: 'Sharp tracker · fair prices from the sharpest books',
    icon: '<img class="wc-badge" src="portal/wc-badge.svg" width="48" height="48" alt="">',
    util: [['Today', '?tab=today'], ['Bet tracker', '?tab=tracker'], ['Systems', '?tab=systems'], ['Market moves', '?tab=moves']],
  }), 'before');
  const tb = document.getElementById('theme'), ud = document.querySelector('.pk-util .pk-wrap');
  if (tb && ud) ud.appendChild(tb);   // the reader's Day/Night switch lives on in the utility bar
  // 12/10 (Sean): the fair-price strip under the masthead is gone (he found it odd at the top of the board). The same fair prices
  // (data/state/dashboard.json) are still on the Games tab, which is where they are read.
})();

/* Results desk (Dec 8, ideas borrowed as concepts from Rusty Bill's Props Lab, drawn in our portal style):
   freshness wire line, one stand-alone card back per lane (never summed), recorded price + venue + time + CLV on every bet,
   plain fine print. Shown on the Bet tracker tab only. Data: data/state/bet_log.json (board_status 'bet' rows, as placed). */
(function () {
  if (!window.PK) return;
  const E = PK.esc, ET = { timeZone: 'America/New_York' };
  const fmt = iso => iso ? new Date(iso).toLocaleString('en-US', { ...ET, weekday: 'short', month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) + ' ET' : 'n/a';
  const am = p => p == null ? '—' : (p > 0.5 ? '−' + Math.round(100 * p / (1 - p)) : '+' + Math.round(100 * (1 - p) / p));
  const sg = (v, d = 2) => v == null ? '—' : (v > 0 ? '+' : v < 0 ? '−' : '') + Math.abs(v).toFixed(d);
  const cls = v => v > 0 ? 'pk-up' : v < 0 ? 'pk-down' : '';
  // keep in step with sharp/bet_log.py TIER_1125_RULES (tier_recheck.py lane())
  const LABS = new Set(['bounce15_1h', 'nhl_pl_fav_gap', 'nhl_pl_fav_strong_opp', 'nhl_pl_dog_bigml', 'nba_1h_under_hot_over', 'cfb_road_dog_low_total', 'cbb_under_good_over_drop', 'cfb_road_streak_dog', 'nba_under_good_home_over_small', 'wind1014_cold']);
  const lane = r => {
    const s = r.src, c = r.cat || '', sp = r.sport;
    if (s === 'system' || s === 'curve') { if (LABS.has(r.rule)) return 'Bet Labs live systems'; return { 'system A': 'Tracker system A', 'system B': 'Tracker system B', 'lean C': 'Tracker lean C' }[c] || 'Tracker ' + c; }
    if (s === 'sharp') return sp === 'soccer' ? 'Soccer sharp A/B' : sp === 'nba' && c === 'sharp B' ? 'NBA sharp B' : 'Sharp flags, other sports (before the 11/10 paper switch)';
    return { tennis: 'Tennis (serve dog)', props: 'Props lane', mma: 'MMA lean C' }[s] || 'Other (' + s + ')';
  };
  const risk = r => r.price > 0.5 ? r.size * r.price / (1 - r.price) : r.size;
  let BL = null, host = null;
  // 12/29 (Sean: "NHL Sharp we havent been betting but want to see it with all mains on tracker"): a TRACKED lane shown as its own card
  // beside the bet lanes. Never bet, so it has no stake: every flag of its whole history at 1 unit flat (bet_log units_1u), and its rows
  // leave the 'other sports' card so no flag shows twice. List: bet_log record_lanes.main_tracked (sharp/lane_tiers.MAIN_TRACKED).
  const mainTracked = () => (BL && BL.record_lanes && Array.isArray(BL.record_lanes.main_tracked)) ? BL.record_lanes.main_tracked : ['sharp A nhl'];
  const trkName = l => { const m = /^sharp ([ABC]) (\w+)$/.exec(l || ''); return m ? `${m[2].toUpperCase()} sharp ${m[1]}` : String(l).replace(/_/g, ' '); };
  const TRK_BADGE = () => typeof RF === 'function' ? RF('paper', 'TRACKED', 'Tracked: counted at 1 unit flat to watch how it trends; never bet') : '<span class="pk-stamp pass">TRACKED</span>';
  function block(name, L, i, trk) {
    const G = L.filter(r => [0, 0.5, 1].includes(r.won) && r.units != null && r.price > 0 && risk(r) > 0);
    const w = G.filter(r => r.won === 1).length, l = G.filter(r => r.won === 0).length, p = G.length - w - l;
    const u = G.reduce((a, r) => a + r.units, 0), rk = G.reduce((a, r) => a + risk(r), 0);
    const C = G.filter(r => typeof r.clv_nv === 'number'), clv = C.length ? C.reduce((a, r) => a + r.clv_nv, 0) / C.length : null;
    const pend = L.length - G.length;
    return `<section class="pk-cardback rd-lane">
  <div class="pk-cb-head"><span class="pk-cb-no">No. ${i + 1}</span><span class="pk-cb-name">${E(name)}</span></div>
  <p class="pk-cb-bio">${trk ? TRK_BADGE() + ' not bet · every flag at 1 unit flat · ' : ''}${G.length} graded ${trk ? 'flags' : 'bets'} · ${pend} ungraded or void · first ${E((G.map(r => r.start).sort()[0] || '').slice(0, 10) || 'n/a')}</p>
  <div class="pk-tw"><table class="pk-table rd-stat"><thead><tr><th>Record</th><th>Win rate</th><th>Net units</th><th>ROI</th><th>Avg. CLV</th></tr></thead>
  <tbody><tr><td>${w}–${l}${p ? '–' + p : ''}</td><td>${G.length ? (100 * w / Math.max(1, w + l)).toFixed(1) + '%' : '—'}</td>
  <td class="${cls(u)}">${sg(u)}u</td><td class="${cls(u)}">${rk ? sg(100 * u / rk, 1) + '%' : '—'}</td>
  <td class="${cls(clv)}">${clv == null ? '—' : sg(clv) + ' pts'} <span class="pk-unit">(${C.length})</span></td></tr></tbody></table></div>
</section>`;
  }
  function render() {
    if (!BL) return;
    // 12/19 (Sean, [records paper fix]): only lanes live now count (bet_log in_record, sharp/lane_tiers.py section 17); old builds keep every 'bet' row
    // 12/29 (Sean): the reader's book filter (portal/book_filter.js): the same saved choice as the rest of the page; every book on = the rows as built
    const all = window.BookFilter ? BookFilter.view(BL.rows || [], BookFilter.get()) : (BL.rows || []);
    const MT = mainTracked();
    const rows = all.filter(r => r.board_status === 'bet' && r.in_record !== false && !MT.includes(r.rec_lane));
    const by = {}; rows.forEach(r => (by[lane(r)] = by[lane(r)] || []).push(r));
    const names = Object.keys(by).sort((a, b) => by[b].length - by[a].length);
    const trkCards = MT.map(l => [trkName(l), all.filter(r => r.rec_lane === l && r.in_record === true && r.counted !== false).map(r => Object.assign({}, r, {size: 1, units: r.units_1u}))]).filter(([, L]) => L.length);
    const latest = rows.map(r => r.flagged).filter(Boolean).sort().pop();
    const recent = rows.filter(r => r.flagged).sort((a, b) => b.flagged.localeCompare(a.flagged)).slice(0, 12);
    // 12/17 racing flags: checkered flag + check W, X L, grey dash P (index.html RFres); the old stamps stay as the fallback
    const res = r => typeof RFres === 'function' && [0, 0.5, 1].includes(r.won) ? RFres(r.won) : r.won === 1 ? '<span class="pk-stamp play">W</span>' : r.won === 0 ? '<span class="pk-stamp">L</span>' : r.won === 0.5 ? '<span class="pk-stamp pass">Push</span>' : '<span class="pk-stamp lean">Open</span>';
    const lanesHtml = `<div id="rd-desk" class="rd-desk">
  <p class="rd-wire"><b>Data as of</b> ${E(fmt(BL.built))}<span>·</span><b>Latest bet recorded</b> ${E(fmt(latest))}<span>·</span>Reload for the latest</p>
  <section class="pk-mod"><h2>Results by lane <small>each lane stands alone · never added together · live lanes, plus tracked lanes marked TRACKED (never bet): paper and retired lanes are not counted</small></h2>
    <div class="pk-modbd"><p class="rd-rule"><b>Staking rule.</b> Sizes are the board's units as placed. A favorite bets to win its size; plus money risks its size. ROI = net units ÷ units risked. CLV = no-vig closing probability minus the probability we paid, in points; the count of bets with a close is in brackets.</p>
    <div class="rd-lanes">${names.map((n, i) => block(n, by[n], i)).join('')}${trkCards.map(([n, L], i) => block(n, L, names.length + i, true)).join('')}</div></div></section>
</div>`;
    const recHtml = `<div id="rd-rec" class="rd-desk">
  <section class="pk-mod"><h2>Recorded bets <small>newest first · price, venue and time as recorded</small></h2>
    <div class="pk-tw"><table class="pk-table rd-rec"><thead><tr><th>Bet</th><th>Lane</th><th>Recorded price</th><th>Result</th><th>Units</th><th>CLV</th></tr></thead><tbody>
    ${recent.map(r => `<tr><td class="rd-bet">${E(r.bet || r.game)}${r.game && !(r.bet || '').includes(r.game) ? `<span>${E(r.game)} · ${E((r.sport || '').toUpperCase())}</span>` : ''}</td><td>${E(lane(r))}</td>
      <td class="rd-price"><b>${am(r.price)}</b> · ${E(r.venue || '?')}<span>${E(fmt(r.flagged))}</span></td><td>${res(r)}</td>
      <td class="${cls(r.units)}">${r.won == null ? '—' : sg(r.units) + 'u'}</td><td class="${cls(r.clv_nv)}">${typeof r.clv_nv === 'number' ? sg(r.clv_nv) + ' pts' : '—'}</td></tr>`).join('')}
    </tbody></table></div></section>
  <div class="pk-cartoon rd-fine"><span><b>The fine print.</b> Prices are the ones we recorded when the board flagged each bet, with the venue and the time (ET). Prices move, so the price open now may differ or the market may be closed. Results use the sizes shown. Samples per lane are small, and past results don't predict future results. This is a personal tracker, not betting advice. Bet legally and only what you can afford to lose.</span></div>
</div>`;
    document.getElementById('rd-desk')?.remove(); document.getElementById('rd-rec')?.remove();
    // 12/10 (Sean): page order = filters + graph, results by rule, results by lane, then the recorded / full bet list.
    // Anchors come from index.html renderBetLog (#bl-rules after the by-rule tables, #bl-list before the full list).
    const a = document.getElementById('bl-rules'), b = document.getElementById('bl-list');
    if (a) PK.mount(a, lanesHtml, 'after'); else PK.mount(document.getElementById('view'), lanesHtml, 'prepend');
    if (b) PK.mount(b, recHtml, 'before'); else document.getElementById('rd-desk')?.insertAdjacentHTML('afterend', recHtml);
  }
  function sync() {
    const on = document.querySelector('#tabs button.on');
    const isTracker = on ? /tracker/i.test(on.textContent) : new URLSearchParams(location.search).get('tab') === 'tracker';
    const d = document.getElementById('rd-desk');
    if (isTracker && !d) render(); else if (!isTracker && d) { d.remove(); document.getElementById('rd-rec')?.remove(); }
  }
  fetch('data/state/bet_log.json', { cache: 'no-store' }).then(r => r.json()).then(d => { BL = d; sync(); }).catch(() => {});
  const t = document.getElementById('tabs');
  if (t) new MutationObserver(sync).observe(t, { subtree: true, attributes: true, attributeFilter: ['class'], childList: true });
  const v = document.getElementById('view');   // the tracker re-renders #view on every filter change: re-place the desk each time
  if (v) new MutationObserver(sync).observe(v, { childList: true });
})();

/* Flair (Dec 10): pixel sprites on the folder tabs, the black title bars and the lane-box headers. Hand-placed sprites from
   pk-icons.js + wc-art.js; decoration only (aria-hidden), the labels stay text. Re-applied after every board redraw. */
(function () {
  if (!window.pkIcon) return;
  const TAB = { 'today': 'ticket', 'bet tracker': 'checker', 'games': 'target', 'systems': 'star', 'bet labs': 'trophy', 'market moves': 'watch', 'more': 'chip' };
  const SEC = [[/result|record|graded|ledger|lane/i, 'checker'], [/move|steam|flow|tape/i, 'watch'], [/price|odds|offer|edge|fair/i, 'chip'], [/bet|card|slip|signal|not betting/i, 'ticket']];
  const put = (el, name, cls) => { if (!el || el.querySelector(':scope > svg.wc-spr')) return; const t = document.createElement('span');
    t.innerHTML = pkIcon(name, 'wc-spr' + (cls ? ' ' + cls : '')); el.insertBefore(t.firstChild, el.firstChild); };
  function deck() {
    document.querySelectorAll('#tabs button').forEach(b => { const k = (b.textContent || '').trim().toLowerCase().replace(/\s*\(.*$/, ''); if (TAB[k]) put(b, TAB[k]); });
    document.querySelectorAll('.pk-mod > h2, .sec-h > .name').forEach(h => { const hit = SEC.find(([re]) => re.test(h.textContent || '')); if (hit) put(h, hit[1]); });
    document.querySelectorAll('.pk-cb-head').forEach(h => put(h, 'chip'));
  }
  let busy = false;
  const run = () => { if (busy) return; busy = true; requestAnimationFrame(() => { deck(); busy = false; }); };
  new MutationObserver(run).observe(document.body, { childList: true, subtree: true });
  document.addEventListener('DOMContentLoaded', run); run();
})();

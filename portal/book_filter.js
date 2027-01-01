// Book filter (Sean, Dec 29: "just BC I can't bet at DK doesnt mean we shouldnt include for people who can ... build the stuff to be able
// to filter results w/o certain books"). The page's half of sharp/book_filter.py; the rule is docs/PRICE_RULES.md.
//
// A row's prices by book at the flag: row.px.flag = {t, by: {venue: cost}, read: [venues read]} (cost = implied probability, exchange fee in).
// A row with no px stored one venue only: its own venue and price. For a chosen set of books and exchanges a graded row is
//   ok        a chosen venue had the line at the flag: it counts, at the best chosen price
//   no_line   every chosen venue was read and none had it: left out
//   past      the best chosen price was past the bet-to: the board refused it, so it is left out of the record too
//   A book's price is a flag price only when read in the 20 minutes up to the flag (sharp/book_filter.py MAX_AGE); older or later = no price.
//   unknown   a chosen venue was never read on that row: not countable, left out (never a win or a loss)
// Every book on (the default, and what a new visitor sees) returns the rows untouched, so the page then reads exactly as it did.
// One saved choice (this browser only) for BOTH the upcoming board and the bet history. An open row keeps its own flag price and
// gets row.bfq = quote(): the best chosen book's price at the flag, the bet-to (the row's flag price + 3 points, never past -250)
// and block = why it is not a bet for this reader (no price at the chosen books, or the chosen price is past the bet-to).
// The filter changes the prices a reader can bet, never which signals fire: reference books (Pinnacle, BetOnline...) are not in it.
// DISPLAY ONLY: changes no file and no board call.
// tests/test_book_filter_1229.py runs this file in node against three rows worked by hand.
(function (root) {
  'use strict';
  const BOOKS = ['DK', 'FD', 'Caesars'], EXCHANGES = ['Novig', 'Kalshi', 'Polymarket', 'ProphetX'];
  const ALL = BOOKS.concat(EXCHANGES);
  const LABEL = {DK: 'DraftKings', FD: 'FanDuel', Caesars: 'Caesars', Novig: 'Novig', Kalshi: 'Kalshi', Polymarket: 'Polymarket', ProphetX: 'ProphetX'};
  const CANON = {dk: 'DK', draftkings: 'DK', 'draft kings': 'DK', fd: 'FD', fanduel: 'FD', caesars: 'Caesars', williamhill_us: 'Caesars', czr: 'Caesars',
                 novig: 'Novig', kalshi: 'Kalshi', polymarket: 'Polymarket', pm: 'Polymarket', prophetx: 'ProphetX'};
  const KEY = 'wc_books_v1';
  // 12/29 (Sean: "The public bet [to] I would put +3 instead of +6"): the public bet-to = the flag price + 3 points of price, never
  // past -250 (0.714); a flag already past -250 shows itself. Same numbers as portal/act_now.js BET_TO_PTS / HARD_CEILING.
  const BET_TO_PTS = 0.03, BET_TO_CEIL = 0.714;
  // Jan 1 (Sean: 6% across the board): and never more than 6% worse than the flag price. A record counts a flag by the rule of its day (sharp/book_filter.py has the same two).
  const WORSE = 0.06, WORSE_FROM = '2027-01-02T05:00:00Z';
  const am = p => { if (!(p > 0 && p < 1)) return '—'; const a = p >= 0.5 ? -Math.round(100 * p / (1 - p)) : Math.round(100 * (1 - p) / p); return (a > 0 ? '+' : '') + a; };
  const amIn = p => Math.abs(p - BET_TO_CEIL) < 1e-9 ? '-250' : p > 0.5 ? String(-Math.floor(100 * p / (1 - p) + 1e-6)) : '+' + Math.ceil(100 * (1 - p) / p - 1e-6);      // a limit, never shown past itself
  const canon = v => CANON[String(v == null ? '' : v).trim().toLowerCase()] || null;
  const okP = p => typeof p === 'number' && p > 0 && p < 1;
  const r4 = x => Math.round(x * 1e4) / 1e4;

  function momentPx(row, moment) {
    const m = row && row.px && row.px[moment || 'flag'], v = canon(row && row.venue);
    const own = (moment || 'flag') === 'flag' && v && okP(row.price) ? {[v]: row.price} : {};
    if (m && m.by && typeof m.by === 'object') {
      const by = {}; for (const [k, c] of Object.entries(m.by)) if (canon(k) && okP(c)) by[canon(k)] = c;
      Object.assign(by, own);      // the row's own recorded price is always the flag price at its venue (a sharp flag's Polymarket price is not on the tape)
      return {by, read: [...new Set([...(m.read || []).map(canon).filter(Boolean), ...Object.keys(by)])]};
    }
    return {by: own, read: Object.keys(own)};
  }

  function priceFor(row, chosen, moment) {
    const ch = (chosen || []).map(canon).filter(Boolean), m = momentPx(row, moment);
    const have = Object.keys(m.by).filter(v => ch.includes(v)).sort();
    if (have.length) { const v = have.reduce((a, b) => m.by[b] < m.by[a] ? b : a); return {status: 'ok', price: r4(m.by[v]), venue: v}; }
    return {status: ch.length && ch.every(c => m.read.includes(c)) ? 'no_line' : 'unknown', price: null, venue: null};
  }

  // A row in a filtered RECORD: as priceFor, but a chosen price past the bet-to is 'past': the board refused it at these books, so the record
  // leaves it out too (Kirk 12/29). The row's own venue is always inside its own bet-to.
  function counted(row, chosen, moment) {
    const x = priceFor(row, chosen, moment), bt = betTo(row && row.price, row && row.flagged);
    return x.status === 'ok' && bt != null && x.price > bt + 1e-9 ? {status: 'past', price: null, venue: null} : x;
  }

  // 1 unit flat: a favourite is bet to win 1u, even or plus money risks 1u (index.html flat1)
  function flatUnits(p, won) {
    if (![0, 0.5, 1].includes(won) || !okP(p)) return null;
    if (won === 0.5) return 0;
    return p > 0.5 ? (won === 1 ? 1 : -p / (1 - p)) : (won === 1 ? (1 - p) / p : -1);
  }
  const flatRisk = p => p > 0.5 ? p / (1 - p) : 1;

  function record(rows, chosen, moment) {
    const o = {n: 0, graded: 0, w: 0, l: 0, p: 0, units: 0, risked: 0, no_line: 0, unknown: 0, past: 0, venues: {}};
    for (const r of rows || []) {
      const x = counted(r, chosen, moment);
      if (x.status !== 'ok') { o[x.status]++; continue; }
      o.n++; o.venues[x.venue] = (o.venues[x.venue] || 0) + 1;
      const u = flatUnits(x.price, r.won); if (u == null) continue;
      o.graded++; o.units += u; o.risked += flatRisk(x.price); o[r.won === 1 ? 'w' : r.won === 0 ? 'l' : 'p']++;
    }
    o.units = Math.round(o.units * 1e3) / 1e3; o.risked = Math.round(o.risked * 1e3) / 1e3;
    o.roi = o.risked ? Math.round(1000 * o.units / o.risked) / 10 : null;
    return o;
  }

  const isAll = chosen => ALL.every(v => (chosen || []).includes(v));
  const betTo = (p, flagged) => { if (!okP(p)) return null; if (p >= BET_TO_CEIL) return r4(p); const b = r4(Math.min(p + BET_TO_PTS, BET_TO_CEIL)); return typeof flagged === 'string' && flagged && flagged < WORSE_FROM ? b : Math.min(b, Math.floor(p * (1 + WORSE) * 1e4 + 1e-6) / 1e4); };

  // An OPEN row for this reader: {status, price, venue, betTo, inside, block}. block = null when a chosen book is inside the bet-to.
  function quote(row, chosen) {
    const x = priceFor(row, chosen), bt = betTo(row && row.price);
    if (!(chosen || []).length) return {status: 'unknown', price: null, venue: null, betTo: bt, inside: false, block: 'no book or exchange is switched on'};
    if (x.status !== 'ok') return {status: x.status, price: null, venue: null, betTo: bt, inside: false,
      block: x.status === 'no_line' ? 'none of your books had this line at the flag' : 'no price recorded at your books'};
    const inside = bt == null || x.price <= bt + 1e-9;
    return {status: 'ok', price: x.price, venue: x.venue, betTo: bt, inside, block: inside ? null : `past the bet-to at your books (${LABEL[x.venue]} ${am(x.price)}, ${row.price > 250 / 350 + 5e-5 ? 'flagged at ' : 'bet to '}${amIn(bt)})`};
  }

  // The rows the page should use. An open row is copied with bfq = quote() (its own price and venue stay the flag's); a graded row the
  // filter prices is copied with the chosen book's FLAG price (units re-scaled at the row's own stake, 1u-flat units and the
  // price-against-fair figures recomputed); a graded row it cannot price is left out (leftOut() counts those). Never a later price.
  function view(rows, chosen) {
    if (!Array.isArray(rows) || isAll(chosen)) return rows;
    const out = [];
    for (const r of rows) {
      if (r.won == null) { out.push(Object.assign({}, r, {bfq: quote(r, chosen)})); continue; }
      const x = counted(r, chosen);
      if (x.status !== 'ok') continue;
      if (x.venue === canon(r.venue) && Math.abs(x.price - r.price) < 5e-5) { out.push(r); continue; }
      const f0 = flatUnits(r.price, r.won), f1 = flatUnits(x.price, r.won), c = Object.assign({}, r, {price: x.price, venue: x.venue, bf: {venue: r.venue, price: r.price}});
      if (typeof r.units === 'number' && f0 && f1 != null) c.units = Math.round(1e3 * r.units * f1 / f0) / 1e3;
      if (f1 != null && r.units_1u != null) c.units_1u = Math.round(1e3 * f1) / 1e3;
      if (typeof r.nv_close === 'number') c.clv_nv = Math.round(1e4 * (r.nv_close - x.price)) / 100;
      if (typeof r.close === 'number') c.clv = Math.round(1e4 * (r.close - x.price)) / 100;
      if (typeof r.fair_at_flag === 'number') c.edge = Math.round(1e4 * (r.fair_at_flag - x.price)) / 100;
      out.push(c);
    }
    return out;
  }

  // graded rows the filter leaves out, and why: {unknown, no_line, lanes: {lane: {unknown, no_line}}}
  function leftOut(rows, chosen, keep) {
    const o = {unknown: 0, no_line: 0, past: 0, lanes: {}};
    if (!Array.isArray(rows) || isAll(chosen)) return o;
    for (const r of rows) {
      if (r.won == null || (keep && !keep(r))) continue;
      const x = counted(r, chosen); if (x.status === 'ok') continue;
      o[x.status]++; const k = r.rec_lane || r.lane || r.rule || '?'; (o.lanes[k] = o.lanes[k] || {unknown: 0, no_line: 0, past: 0})[x.status]++;
    }
    return o;
  }

  // the first day each venue has a recorded flag price on any row: {venue: 'YYYY-MM-DD'} (a venue with none is absent)
  function starts(rows) {
    const o = {};
    for (const r of rows || []) { const d = String(r.flagged || '').slice(0, 10); if (d.length !== 10) continue;
      for (const v of Object.keys(momentPx(r).by)) if (!o[v] || d < o[v]) o[v] = d; }
    return o;
  }

  // the reader's saved choice (this browser only); nothing saved or unreadable -> every book on. A saved empty list = nothing on.
  function get() {
    try { const v = JSON.parse(root.localStorage.getItem(KEY) || 'null'); if (Array.isArray(v)) { const c = v.map(canon).filter(Boolean); return ALL.filter(x => c.includes(x)); } } catch (e) {}
    return ALL.slice();
  }
  function set(chosen) {
    const c = ALL.filter(x => (chosen || []).map(canon).includes(x));
    try { if (isAll(c)) root.localStorage.removeItem(KEY); else root.localStorage.setItem(KEY, JSON.stringify(c)); } catch (e) {}
    return c;
  }
  const words = chosen => isAll(chosen) ? 'every book and exchange' : (chosen || []).map(v => LABEL[v] || v).join(', ') || 'no book or exchange';
  const PRESETS = [['All books', ALL], ['No DraftKings', ALL.filter(v => v !== 'DK')], ['FanDuel only', ['FD']], ['Exchanges only', EXCHANGES]];
  const same = (a, b) => a.length === b.length && a.every(v => b.includes(v));

  // The control: one toggle per book and exchange (a check mark or a cross plus the name: shape and label carry it, never colour alone),
  // and four presets. on(v) / preset(i) are the names of the page's handlers.
  function controlHtml(chosen, on, preset) {
    const t = v => { const k = chosen.includes(v); return `<button type="button" class="bf-t${k ? ' on' : ''}" role="switch" aria-checked="${k}" aria-label="${LABEL[v]}: ${k ? 'counted' : 'left out'}" onclick="${on}('${v}')"><span class="bf-m" aria-hidden="true">${k ? '&#10003;' : '&#10005;'}</span>${LABEL[v]}</button>`; };
    return `<div class="bf" role="group" aria-label="Books and exchanges counted in the records">
      <span class="bf-h">Your books</span>
      <span class="bf-g"><span class="bf-l">Sportsbooks</span>${BOOKS.map(t).join('')}</span>
      <span class="bf-g"><span class="bf-l">Exchanges</span>${EXCHANGES.map(t).join('')}</span>
      <span class="bf-g bf-p"><span class="bf-l">Quick sets</span>${PRESETS.map(([l, s], i) => `<button type="button" class="bf-q${same(s, chosen) ? ' on' : ''}" onclick="${preset}(${i})">${l}</button>`).join('')}</span>
    </div>`;
  }

  const api = {BOOKS, EXCHANGES, ALL, LABEL, PRESETS, BET_TO_PTS, BET_TO_CEIL, canon, momentPx, priceFor, counted, betTo, quote, flatUnits, flatRisk, record, view, leftOut, starts, isAll, get, set, words, am, controlHtml};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  root.BookFilter = api;
})(typeof window !== 'undefined' ? window : globalThis);

// Expert agreement badge + paper summary (Sean, Dec 22: "highlight the system expert agreements more prominently on the Winners Circle side").
// DISPLAY ONLY. Reads expert_agree.json, which tools/betting/consensus_log.py writes on the Mac (private copy of the page only since 12/26) (the Action expert
// feed blocks GitHub's servers). A row "agrees" when an Action expert's public pick is on the same game, full-game market and side
// (consensus_log.agree_hit: same league/market/side, start within 2 h, team names match). It never changes a lane, a size, a bet or a file.
// Colorblind-safe: blue / black / grey only, plus a star-in-circle icon and the words "EXPERT AGREES".
(function (root) {
  'use strict';
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'})[c]);
  const mkN = m => { m = String(m || '').toLowerCase(); return /^spreads?$/.test(m) ? 'spread' : /^totals?$/.test(m) ? 'total' : /^(h2h|ml|moneyline)$/.test(m) ? 'ml' : m; };
  const ICON = '<svg class="xa-ic" viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="7.2" fill="currentColor"/><path d="M8 3.1l1.45 3 3.3.42-2.42 2.28.62 3.27L8 10.48l-2.95 1.59.62-3.27-2.42-2.28 3.3-.42z" fill="#fff"/></svg>';

  // {byId: {bet_log id: entry}, byKey: {'event_id|market|side': entry}}; a key with several rows keeps the one with the most experts
  function index(XA) {
    const byId = {}, byKey = {};
    for (const [id, e] of Object.entries((XA && XA.rows) || {})) {
      byId[id] = e;
      const k = e.key, o = byKey[k];
      if (!o || (e.live && !o.live) || (e.live === o.live && (e.experts || []).length > (o.experts || []).length)) byKey[k] = e;
    }
    return {byId, byKey};
  }
  // a bet_log row (or anything with id / event_id / market / side) -> entry or null
  function forRow(I, r) {
    if (!I || !r) return null;
    return (r.id != null && I.byId[String(r.id)]) || forKey(I, r.event_id, r.market, r.side);
  }
  function forKey(I, ev, mk, side) {
    if (!I || !ev || !side) return null;
    return I.byKey[`${ev}|${mkN(mk)}|${side}`] || null;
  }
  const names = e => (e.experts || []).map(n => String(n).replace(/\s*[\u{1F300}-\u{1FAFF}☀-➿]+/gu, '').trim()).filter(Boolean);
  const am = o => o == null ? '' : (o > 0 ? '+' : '') + o;
  // live = the row is on a live lane (the rows the system_expert paper track counts): solid blue. Other rows: grey outline, same words.
  function badge(e, opts) {
    if (!e) return '';
    const N = [...new Set(names(e))], o = opts || {};
    const picks = (e.picks || []).map(p => `${names({experts: [p.expert]})[0] || 'expert'}: ${p.play || ''} ${am(p.odds)}`.trim()).join('; ');
    const title = `${e.live ? 'Live-lane row' : 'Not a live-lane row'} with an Action expert on the same side. ${picks}. Paper track only: nothing about the bet, lane or size changes.`;
    return `<div class="xa ${e.live ? 'xa-live' : 'xa-other'}${o.compact ? ' xa-compact' : ''}" title="${esc(title)}" data-xa="1">${ICON}<span class="xa-t">EXPERT AGREES:</span> <span class="xa-n">${esc(N.join(', ') || 'expert')}</span>${o.compact ? '' : `<span class="xa-p">${esc(picks)}</span>`}</div>`;
  }
  // summary block. s = expert_agree.json summary (same numbers as consensus/report.md)
  function summary(XA) {
    const s = XA && XA.summary;
    if (!s) return '';
    const u = s.units != null ? (s.units >= 0 ? '+' : '') + s.units.toFixed(1) + 'u' : '—';
    const roi = s.roi_pct != null ? (s.roi_pct >= 0 ? '+' : '') + s.roi_pct.toFixed(1) + '%' : '—';
    const clv = s.clv_avg_pts != null ? `CLV ${(s.clv_avg_pts >= 0 ? '+' : '') + s.clv_avg_pts.toFixed(1)} pts` + (s.clv_90 ? ` <span class="xa-dim">(90% range ${s.clv_90[0] >= 0 ? '+' : ''}${s.clv_90[0].toFixed(2)} to ${s.clv_90[1] >= 0 ? '+' : ''}${s.clv_90[1].toFixed(2)}, ${s.clv_n} with a close)</span>` : '') : 'CLV —';
    const now = Date.now(), n = Object.values(XA.rows || {}).filter(e => !e.start || Date.parse(e.start) > now - 4 * 3.6e6).length;     // games still on the board (it drops them 4 h after the start)
    const bar = s.bar === 'PASSES' ? `passed the pre-set bar (${s.bar_n}+ graded, CLV range above 0)` : `collecting to ${s.bar_n} graded (pre-set bar: ${s.bar_n} graded and the CLV range above 0)`;
    return `<div class="xa-sum" role="note" aria-label="System plus expert agreement, paper track">${ICON}<div><b>System + expert agreement (paper):</b> ${s.w}-${s.l}${s.p ? '-' + s.p : ''}, ${u}, ${roi}, ${clv}, ${s.graded} graded${s.since ? ` since ${esc(s.since)}` : ''}, ${bar}.
      <div class="xa-dim">Paper track only, not counted in the record and not a lane: it never changes what gets bet or the size. ${n} open board row${n === 1 ? '' : 's'} carry the badge now; expert picks as of ${esc(XA.experts_fetched || XA.built || '?')}.</div></div></div>`;
  }
  // stable: rows with an agreement first when on, order kept otherwise
  function topFirst(list, has, on) {
    if (!on) return list;
    return list.map((x, i) => [x, i]).sort((a, b) => (has(b[0]) ? 1 : 0) - (has(a[0]) ? 1 : 0) || a[1] - b[1]).map(p => p[0]);
  }
  // inject a badge into an already-built board row string (Detailed view): right after the bet cell opens, ahead of the bet words
  function markRowHtml(I, rowHtml) {
    const at = a => (new RegExp(`data-${a}="([^"]*)"`).exec(rowHtml) || [])[1] || '';
    const e = forKey(I, at('ev'), at('mk'), at('side'));
    if (!e || /data-xa="1"/.test(rowHtml)) return rowHtml;
    return rowHtml.replace(/^<tr class="erow([^"]*)"/, '<tr class="erow$1 xa-row" data-xarow="1"').replace(/<td class="c-bet">/, '<td class="c-bet">' + badge(e, {compact: true}));
  }
  const api = {index, forRow, forKey, badge, summary, topFirst, markRowHtml, ICON};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.ExpertAgree = api;
})(typeof window !== 'undefined' ? window : this);

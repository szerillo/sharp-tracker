// Board: ACT NOW / COMING UP / NOT BETTING (Sean, Dec 20 ~1 AM: "Make the board more actionable; a lot of stuff we aren't betting gets
// left up there ... sort Systems + Sharp by flags ... Queue up the B2B props ... Precheck them 90 mins out, then confirm 60 mins out").
// Design: docs/BOARD_ACTIONABLE_1220.md. DISPLAY ONLY: reads the same files the page already loads (bet_log.json, props_live.json,
// curve_live.json) plus props_precheck.json (and, on the private copy, the expert picks). Writes nothing, changes no field, places nothing.
//
// verdict() is a line-by-line port of tools/betting/rec_filter.py assess() + alert_filter.classify() + lane_gate.verdict() (the Dec 18
// board-rec rule, BOARD_REC_CHECKLIST.md). The one part a browser cannot do is the player-line Kalshi read on props: the placer runs it
// before every order (rec_filter / block_check), and prop rows say so. Keep in step with those files.
(function (root) {
  'use strict';
  const STAKE_TIERS = new Set(['system A', 'system B', 'sharp A', 'sharp B', 'tennis']);
  const LEAN_C_BET_LANES = new Set(['nba_threes_under_gap', 'nhl_saves_under_gap', 'nhl_sog_under_gap', 'nhl_prop_under_gap', 'nfl_pass_td_gap',
    'nfl_cold_home']);      // 12/28 (Sean): tier C, his reply per bet
  // 12/30 (Sean): every side and total the board calls a bet is one, tier C too. A lane's own line (bet_log lane_settings, published from tools/betting/lane_settings.json)
  // decides: auto / hand = a bet, alerts = watching, paper / off = not on the board. Same as alert_filter.py. An older bet log without it = the list above.
  const GAME_LINE = /^(?:(?:[12]h|[1-4]q|[1-3]p)_)?(?:ml|spread|total|tt_home|tt_away|team_total)$/;
  const isGameLine = r => !String(r.id || '').startsWith('pr:') && r.cat !== 'tennis' && !['tennis', 'mma', 'ufc', 'boxing'].includes(String(r.sport || '').toLowerCase()) && GAME_LINE.test(String(r.market || '').toLowerCase());
  function laneSetting(r, S) {
    const L = S && S.lanes; if (!L) return null;
    const ln = lane(r); return L[`${ln}@${String(r.sport || '').toLowerCase()}`] || L[`${ln}#${String(r.side || '').toLowerCase()}`] || L[ln] || null;
  }
  // 12/30: does our own code bet this row? The lane's published state says so; with no states in the bet log, the two game-line lanes with a placer. Such a row never reads
  // 'place it now': that could be a second bet. This page can't see our orders, so it doesn't say whether one was made.
  // 12/30: a prop on a lane that is a bet (auto or hand) is one, whatever tier the tracker writes on it: 'lean C' back-to-back threes and rebounds read 'watching only' while our code bet
  // them. Same as tools/betting bet_pings.bet_prop
  const betProp = (r, ls) => String(r.id || '').startsWith('pr:') && !!ls && ['auto', 'hand'].includes(ls.mode);
  const AUTO_HOW = 'our code bets this one automatically: do not place it now. Bet it by hand only after a "NOT PLACED" ping (this page can\'t see whether it was placed)';
  function ourCodeBets(r, ls, S) {
    if (ls) return ls.mode === 'auto';
    return !(S && S.lanes) && (r.rule === 'nfl_rain_under' || (r.src === 'sharp' && String(r.sport).toLowerCase() === 'soccer' && r.market === 'total' && r.side === 'under'));
  }
  const PAPER_WORDS = {paper: 'paper lane (tracked, not bet)', off: 'lane is off the board (tracked, not bet)'};
  // 12/25 (Sean 12/24: "continue to show them on the tracker with the filters in place so I can monitor what pops up, definitely don't
  // auto-bet those anymore"): NHL assists rows stay on the board with every filter, labelled TRACK_WORDS, and never reach ACT NOW.
  // Same test as tools/betting autobet_scope.watch_only: the lane name, or the stat itself on an NHL row.
  const TRACK_WORDS = 'tracking, not bet';
  // review r1: the label must carry the filter result. "every filter passed" only when the latest edge recheck passed; else the reason.
  function trackWords(pl) {
    const eg = edgeOf(pl);
    return {reason: eg.ok ? TRACK_WORDS + ' (NHL assists: every filter passed, edge still there)' : `${TRACK_WORDS}; ${eg.reason}`, edge: eg.text};
  }
  function watchOnly(r) {
    const ln = String(r.lane || lane(r) || ''), mk = String(r.market || ''), parts = String(r.id || r.key || '').split('|');
    const assists = mk === 'player_assists' || mk === 'prop_assists' || parts.includes('player_assists');
    const sp = String(r.sport || '').toLowerCase();      // review r1: an assists row with no sport is treated as NHL (never a bet by accident)
    return ln.startsWith('nhl_assists') || (assists && (sp === 'nhl' || sp === ''));
  }
  const BOARD_PAPER_LANES = new Set(['kalshi_nhl_flow']);
  const NO_ALERT_LANES = new Set(['sharp A nhl', 'nba_momentum', 'tennis_hot_fav']);
  const OPP_SYSTEM = ['s:', 'cv:', 'kf:', 'ms:'];
  const PROPS_SPLIT = {player_total_saves: 'nhl_saves_under_gap', player_shots_on_goal: 'nhl_sog_under_gap'};
  const PROP_GAME_HOLD = 'Kalshi moved the other way';
  const EXPERT_NAME = ((typeof globalThis !== 'undefined' ? globalThis : root).TRACKER_PRIVATE || {}).experts || {};     // 12/26: handle -> name, set only by the private copy of this page on Sean's Mac
  const TAILED = new Set(Object.keys(EXPERT_NAME));
  const EXPERT_FRESH_MIN = 30;       // the expert job tails a pick within minutes; after this it has placed it or reported NOT PLACED
  const HARD_CEILING = 0.714;
  // Jan 1 (Sean: 6% across the board): a price after fees is never more than 6% worse than the win chance in the flag price, and a prop lane keeps its own cents when
  // that is tighter. The numbers come with the lane settings (sharp/lane_settings.json price_limits, from tools/betting/price_limit.py on Sean's Mac): the pings and
  // the placers read the same ones. LIMITS is used only when that file has none.
  const LIMITS = {max_worse_pct: 6, props: {default: 3, lanes: {}}};
  const num = (v, hi) => typeof v === 'number' && v >= 0 && v <= hi;
  const limitsOf = S => S && S.price_limits && typeof S.price_limits === 'object' ? S.price_limits : LIMITS;
  const worsePct = S => num(limitsOf(S).max_worse_pct, 6) ? limitsOf(S).max_worse_pct : 6;
  const six = (p, S) => Math.floor(p * (1 + worsePct(S) / 100) * 1e4 + 1e-6) / 1e4;
  const propCents = (ln, S) => { const t = limitsOf(S).props || {}, L = t.lanes || {}, v = ln != null && Object.prototype.hasOwnProperty.call(L, ln) ? L[ln] : t.default; return num(v, 5) ? v : 3; };
  // 12/29 (Sean: "The public bet [to] I would put +3 instead of +6"): the BET TO shown on every public row = the flag price + 3 points of
  // price, never past -250; a flag already past -250 shows itself. Advice text only: it gates no order. Same numbers as
  // portal/book_filter.js and, once installed, bet_pings.good_to (the ping's Max) and action_api_log.BETTO_PTS (the Action note).
  // Jan 1: and never past `own`, the limit of its lane (laneCap): a 2-cent lane never shows 3.
  const BET_TO_PTS = 0.03;
  const betTo = (p, own) => { p = +p; if (!(p > 0 && p < 1) || past250(p)) return null; const b = p >= HARD_CEILING ? p : Math.min(p + BET_TO_PTS, HARD_CEILING, own == null ? six(p) : own); return Math.round(b * 1e4) / 1e4; };
  const okP = p => typeof p === 'number' && p > 0 && p < 1;
  // Jan 1: past -250 (exactly -250 is not) nothing shows a bet-to, and our own bet is skipped unless our fair price beats the price: the placer's rule, tools/betting/heavy_fav.py
  const past250 = p => +p > 250 / 350 + 5e-5;
  const fairOf = r => r.limit_fair && typeof r.limit_fair === 'object' ? r.limit_fair.p : r.fair != null ? r.fair : r.fair_at_flag;
  const heavySkip = (p, f) => past250(p) && !(okP(f) && f > p), HEAVY = 'past -250: skipped';
  // the limit of one row, the same number its placer and its ping use (tools/betting/price_limit.py row_cap; tests/test_price_limit_0101.py holds the two together)
  function laneCap(r, price, ln, S) {
    const p = +price; if (!(p > 0 && p < 1)) return null;
    const top = Math.min(six(p, S), HARD_CEILING);
    if (isProp(r)) return Math.min(r4(p + propCents(ln, S) / 100), top);
    if (r.sport === 'soccer' && /^sharp [AB]/.test(String(r.cat || ''))) {      // soccer sharp: never past the tracker's fair price; none known = the flag price itself
      const lf = r.limit_fair && typeof r.limit_fair === 'object' ? r.limit_fair.p : okP(r.fair) ? r.fair : r.fair_at_flag;
      return okP(lf) ? Math.min(r4(lf), r4(p + 0.05), top) : Math.min(r4(p), top);
    }
    return top;
  }
  // 12/29 (Sean): the reader's book filter (portal/book_filter.js). build() gets I.books (the chosen list) only when a filter is on; an
  // open bet-log row then carries row.bfq (BookFilter.view). A row whose chosen books have no price, or only a price past the bet-to, is
  // NOT BETTING with that reason; nothing else about the verdict changes (reference books still make the flag).
  const BF = () => (typeof globalThis !== 'undefined' ? globalThis : root).BookFilter || root.BookFilter;
  function readerQuote(I, row) {
    if (!Array.isArray(I.books)) return null;
    if (row && row.bfq) return row.bfq;
    const b = BF(); return b ? b.quote(row, I.books) : null;
  }

  const r4 = x => Math.round(x * 1e4) / 1e4;
  const arr = v => typeof v === 'string' ? [v] : Array.isArray(v) ? v.map(String) : [];
  const ctxOf = r => (r && r.ctx && typeof r.ctx === 'object' && !Array.isArray(r.ctx)) ? r.ctx : {};
  const isProp = r => !!r && (String(r.id || '').startsWith('pr:') || /^(prop_|player_)/.test(String(r.market || '')));
  const kalshiAgainst = ctx => { for (const [k, v] of Object.entries(ctx || {})) { if (k.toLowerCase().includes('kalshi') && ['against', 'opp', 'opposed'].includes(String(v).toLowerCase())) return true; if (k.toLowerCase() === 'corr_opp' && v && (!Array.isArray(v) || v.length)) return true; } return false; };
  const startMs = r => { const t = Date.parse(String((r && r.start) || '')); return isNaN(t) ? null : t; };

  function lane(r) {
    if (r.src === 'watch' || String(r.cat || '').endsWith('watch')) return null;
    if (r.lane) return r.lane;
    if (r.src === 'sharp') return `${r.cat} ${r.sport}`;
    if (r.rule === 'nhl_prop_under_gap') { const p = String(r.id || '').split('|'); return PROPS_SPLIT[p[1]] || 'nhl_prop_under_gap'; }
    return r.rule;
  }

  function laneGate(r, lanes) {
    const ln = lane(r), cat = String(r.cat || '');
    if (ln == null || cat.startsWith('paper') || cat.endsWith('watch')) return [false, `paper/watch row (cat ${cat || '?'})`];
    if ((String(ln).startsWith('tennis') || r.sport === 'tennis') && !['ATP main', 'WTA main'].includes(r.tour_level)) return [false, `tennis level ${r.tour_level || 'missing'}: live only at verified ATP/WTA main draw`];
    if (['paper', 'retired'].includes(r.lane_tier)) return [false, `lane ${ln} is ${r.lane_tier}: ${r.lane_why || ''}`.trim()];
    if (!lanes || !Array.isArray(lanes.live) || !lanes.reset_from) return [false, 'LIVE_LANES unavailable; fail closed'];
    if (String(r.start || '') < lanes.reset_from) return [true, `lane ${ln}: game before the reset, keeps its board call`];
    if (!lanes.live.includes(ln)) return [false, `lane ${ln} not in LIVE_LANES`];
    if (ln.startsWith('tennis_') && (cat !== 'tennis' || r.lane_tier !== 'live')) return [false, `lane ${ln}: tennis live only at ATP main (board call ${cat})`];
    return [true, `lane ${ln} live`];
  }

  function hardFlags(r) {
    const ctx = ctxOf(r), tags = new Set(Array.isArray(r.tags) ? r.tags.map(String) : []), opp = arr(r.corr_opp), out = [];
    const c2 = {}; for (const [k, v] of Object.entries(ctx)) if (k.toLowerCase() !== 'corr_opp') c2[k] = v;
    if (!isProp(r) && (kalshiAgainst(c2) || tags.has('Kalshi move against') || r.kalshi_warn || opp.some(x => x.startsWith('w:') && x.endsWith('|kmove')))) out.push('Kalshi moved the other way');
    if (tags.has('system against') || opp.some(x => OPP_SYSTEM.some(p => x.startsWith(p)))) out.push('a system or lean is on the other side of this game');
    if (r.counted === false) out.push('the tracker cancelled it (conflicting systems / not counted)');
    if (tags.has('same-market conflict')) out.push('conflicting bets in the same market');
    if (opp.some(x => x.startsWith('pr:'))) out.push('our own prop row is on the other side of this player');
    return out;
  }

  function softFlags(r) {
    const ctx = ctxOf(r), tags = new Set(Array.isArray(r.tags) ? r.tags.map(String) : []), copp = arr(r.corr_opp), out = [];
    const opp = r.opp && typeof r.opp === 'object' ? r.opp : null;
    const nAcc = (opp && opp.n) || (parseInt(ctx.sharps_against, 10) || 0);
    if (nAcc) { let s = `${nAcc} sharp account${nAcc !== 1 ? 's' : ''} on the other side`; if (opp && opp.usd) s += ` ($${Math.round(+opp.usd).toLocaleString('en-US')}` + (opp.when === 'after' ? ', came in after our flag)' : ')'); out.push(s); }
    else if (tags.has('sharp accts against')) out.push('sharp accounts on the other side');
    if (String(ctx.big_money).toLowerCase() === 'against' || tags.has('big money against')) out.push('big money on the other side');
    if (tags.has('bet back against')) out.push('the line was bet back the other way');
    if (tags.has('sharp move against')) out.push('a sharp line move went the other way');
    if (tags.has('sharp flag against') || copp.some(x => x.startsWith('p:') || x.startsWith('c:'))) out.push('a sharp flag on the other side');
    const words = {big: 'big money on the other side', back: 'the line was bet back the other way', move: 'a sharp line move went the other way'};
    const kinds = [...new Set(copp.filter(x => x.startsWith('w:')).map(x => x.split('|').pop()))].filter(k => k !== 'kmove').sort();
    for (const k of kinds) { const w = words[k] || `${k} signal on the other side`; if (!out.includes(w)) out.push(w); }
    if (Array.isArray(r.caution) && r.caution.includes('big money with')) out.push('caution: big money on our side (has been a losing sign on the tracker)');
    if (isProp(r) && gameKalshiAgainst(r)) out.push(GAME_SOFT);      // kalshi_prop_move.game_kalshi_against: shown, never blocks a prop
    return out;
  }

  const GAME_SOFT = "heads-up: Kalshi moved on the whole game, not on this player's line (does not block a prop)";
  function gameKalshiAgainst(r) {
    const ctx = ctxOf(r), tags = new Set(Array.isArray(r.tags) ? r.tags.map(String) : []), opp = arr(r.corr_opp);
    if (ctx.game_kmove) return true;
    return Object.entries(ctx).some(([k, x]) => k.toLowerCase().includes('kalshi') && ['against', 'opp', 'opposed'].includes(String(x).toLowerCase()))
      || tags.has('Kalshi move against') || !!r.kalshi_warn || opp.some(x => x.startsWith('w:') && x.endsWith('|kmove'));
  }

  function boardStatus(r) {
    const bs = r.board_status;
    if (bs === 'held' && isProp(r) && String(r.board_why || '').trim() === PROP_GAME_HOLD) return 'bet';
    return bs;
  }

  // alert_filter.classify -> [label, reason], label 'BET' | 'WATCHING' | null
  function classify(r, C, now) {
    const st = startMs(r);
    if (st == null) return [null, 'start unreadable'];
    if (st <= now) return [null, 'already started'];
    const cat = String(r.cat || ''), rid = String(r.id || '');
    if (!cat || cat.startsWith('paper') || cat.endsWith('watch') || r.src === 'watch') return [null, `paper/watch row (${cat || 'no cat'})`];
    if (r.alert_off || NO_ALERT_LANES.has(lane(r))) return [null, `lane ${lane(r)}: alerts off (Sean 12/16)`];
    if (String(r.market || '').startsWith('1q')) return [null, '1Q market (paper only)'];
    // 12/25 (review r3): asked BEFORE the board's own call, which reads 'paper' for these rows from Dec 26 (sharp/bet_log.py track_only_status),
    // so the row keeps its label and its filter result instead of falling into the paper list.
    const bs = boardStatus(r), track = watchOnly(r) && !r.holding && (bs === 'bet' || (bs === 'paper' && String(r.board_why || '').startsWith(TRACK_WORDS)));
    if (bs !== 'bet' && !track) return [null, `board says ${bs}` + (r.board_why ? `: ${r.board_why}` : '')];
    if (!(parseFloat(r.size || 0) > 0) && !track) return [null, 'no size on the board'];
    if (!isProp(r) && kalshiAgainst(r.ctx || {})) return [null, 'Kalshi move against'];
    const ha = hardFlags(r);
    if (ha.length) return [null, (ha[0].startsWith('Kalshi') ? 'Kalshi move against: ' : 'against: ') + ha.join('; ')];
    const [ok, why] = laneGate(r, C.lanes);
    if (!ok) return [null, why];
    const ln = lane(r);
    if (BOARD_PAPER_LANES.has(ln)) return [null, `lane ${ln}: the board shows it only as a paper rule`];
    if (rid.startsWith('pr:')) { if (!C.props) return [null, 'props_live unreadable: fail closed']; const p = C.props[rid.slice(3)]; if (!p || p.live !== true) return [null, 'prop not live on the board now (props_live)']; }
    if (rid.startsWith('cv:')) { if (!C.curve) return [null, 'curve_live unreadable: fail closed']; const c = C.curve[rid.slice(3)]; if (!c || !['A', 'B', 'C'].includes(c.tier) || !((c.stake || 0) > 0)) return [null, 'curve row no longer on the board (curve_live)']; }
    if (watchOnly(r)) return ['WATCHING', `${TRACK_WORDS}: NHL assists are shown with every filter and never auto-bet (Sean 12/24)`];
    if (cat === 'tennis' && C.tennis_paused && r.lane_tier !== 'live') return ['WATCHING', 'tennis row not in a live lane and TENNIS_PAUSED (Sean 12/2): not staked'];      // 12/29 (Sean: pings on for the live lanes); same as alert_filter.py
    if (cat === 'tennis') {      // 12/29: Sean's -250 rule, same as tools/betting/heavy_fav.py
      const pr = x => { const v = typeof x === 'boolean' ? NaN : parseFloat(x); return v > 0 && v < 1 ? v : null; }, p = pr(r.price), f = pr(r.limit_fair && typeof r.limit_fair === 'object' ? r.limit_fair.p : r.fair_at_flag);      // sharp/pin_age.py limit_of
      if (p == null || (p > 250 / 350 + 5e-5 && !(f != null && f > p))) return ['WATCHING', p == null ? 'heavy favorite check: no price' : 'heavy favorite: worse than -250 and our fair price does not beat it'];
    }
    const ls = laneSetting(r, C.laneSet), lean = cat.startsWith('lean') && (LEAN_C_BET_LANES.has(ln) || (C.laneSet && isGameLine(r)) || betProp(r, ls));
    if (ls && PAPER_WORDS[ls.mode]) return [null, PAPER_WORDS[ls.mode]];
    if (ls && ls.mode === 'alerts') return ['WATCHING', 'alert only: worth a look, no set bet'];
    if (ls && ls.quiet) return ['WATCHING', 'on the board, not recommended'];
    if (C.laneSet && (STAKE_TIERS.has(cat) || lean) && isGameLine(r) && r.price != null) {      // 12/30: the -250 rule on every side and total, as in the pings
      const pr = x => { const v = typeof x === 'boolean' ? NaN : parseFloat(x); return v > 0 && v < 1 ? v : null; }, p = pr(r.price), f = pr(r.limit_fair && typeof r.limit_fair === 'object' ? r.limit_fair.p : r.fair != null ? r.fair : r.fair_at_flag);
      if (p == null || (p > 250 / 350 + 5e-5 && !(f != null && f > p))) return ['WATCHING', p == null ? 'heavy favorite check: no price' : 'heavy favorite: worse than -250 and our fair price does not beat it'];
    }
    if (STAKE_TIERS.has(cat) || lean) return ['BET', `${cat} ${ln}: bet tier`];
    return ['WATCHING', `${cat} ${ln}: on the board, not a bet tier`];
  }

  function laneStatus(r, lanes) {
    const ln = lane(r);
    if (ln == null) return 'watch';
    if (['paper', 'retired'].includes(r.lane_tier)) return r.lane_tier;
    if (lanes && Array.isArray(lanes.live)) return lanes.live.includes(ln) ? 'live' : 'paper';
    return 'unknown';
  }

  // rec_filter._assess (kalshi=False: the prop player-line read runs in the placer)
  function verdict(r, C, now) {
    try {
      if (!r) return {id: null, verdict: 'BLOCKED', why: 'not on the board (no bet_log row): fail closed', hard: ['not on the board'], soft: [], lane: null, lane_status: 'unknown'};
      let hard = hardFlags(r); const soft = softFlags(r), ln = lane(r), ls = laneStatus(r, C.lanes), st = startMs(r);
      let [label, why] = classify(r, C, now), v;
      if (st != null && st <= now) { v = 'STARTED'; why = 'already started'; }
      else if (r.holding) { const h = typeof r.holding === 'object' ? r.holding : {}; v = 'HELD'; why = `we already hold this (${h.venue} @ ${h.price}, ${h.size}u)`; }
      else if (hard.length) { v = 'BLOCKED'; why = hard.join('; '); }
      else if (label === 'BET' || label === 'WATCHING') v = label;
      else {
        const blocked = /^(board says|Kalshi|not on the board|props_live unreadable|curve_live unreadable|start unreadable)/.test(why) || why.includes('fail closed') || why.includes('no longer on the board') || why.includes('not live on the board');
        v = blocked ? 'BLOCKED' : 'PAPER';
        if (v === 'BLOCKED' && !hard.length) hard = [why];
      }
      return {id: r.id, verdict: v, why, hard, soft, lane: ln, lane_status: ls};
    } catch (e) {
      const why = `row unreadable (${e && e.name}): fail closed`;
      return {id: r && r.id, verdict: 'BLOCKED', why, hard: [why], soft: [], lane: null, lane_status: 'unknown'};
    }
  }

  function context(PL, CV, tennisPaused, laneSet) {
    const ok = PL && PL.lanes && typeof PL.lanes === 'object';
    return {laneSet: laneSet && laneSet.lanes ? laneSet : null, lanes: ok ? PL.lanes : null, props: PL && Array.isArray(PL.rows) ? Object.fromEntries(PL.rows.map(x => [String(x.key), x])) : null,
            curve: CV && Array.isArray(CV.rows) ? Object.fromEntries(CV.rows.map(x => [String(x.key), x])) : null, tennis_paused: tennisPaused !== false,
            errors: ok ? [] : ['props_live.json unreadable or has no lanes (LIVE_LANES unknown): every row fails closed']};
  }

  // ---------------------------------------------------------------- plain words
  const SIDEW = {home: 'home', away: 'away', over: 'Over', under: 'Under'};
  // 12/30: a bet on a part of the game says so in the bet itself, in the words of the pings (bet_pings.py PERIODS). '' = the full game. An unknown part is still said.
  const PER = {'1h': 'FIRST HALF', '2h': 'SECOND HALF', '1q': 'FIRST QUARTER', '2q': 'SECOND QUARTER', '3q': 'THIRD QUARTER', '4q': 'FOURTH QUARTER', '1p': 'FIRST PERIOD', '2p': 'SECOND PERIOD', '3p': 'THIRD PERIOD',
               '1s': 'FIRST SET', set1: 'FIRST SET', '2s': 'SECOND SET', '3s': 'THIRD SET', f5: 'FIRST 5 INNINGS', '1i': 'FIRST INNING', reg: '60 MINUTES'};
  const splitMarket = mk => { mk = String(mk || '').toLowerCase(); const m = mk.startsWith('prop') || mk === 'team_total' ? null : /^(\w+?)_(ml|spread|total|tt_home|tt_away|team_total)$/.exec(mk); return m ? [m[1], m[2]] : ['', mk]; };
  const periodWords = per => !per || per === 'alt' ? '' : `, ${PER[per] || `ONE PART (${per.toUpperCase()})`} only${per === 'reg' ? ' (overtime does not count)' : ''}`;
  function teamOf(r, side) { const g = String(r.game || ''); const [a, h] = g.split(' @ '); return side === 'home' ? (h || 'home') : side === 'away' ? (a || 'away') : side; }
  // 12/29 (Sean): one row that offers a choice (sharp/either_bet.py): the same team's moneyline OR its puck line, never both
  const eitherOf = r => r && !r.bet_on && !r.holding && r.either && typeof r.either === 'object' && r.either.ml ? r.either : null;
  function betWords(r) {
    if (r.bet_on === 'ml') return `${teamOf(r, r.side)} moneyline`;
    if (r.either && r.holding && !r.bet_on) return `${teamOf(r, r.side)} moneyline or ${r.line} (we hold one of the two; record not finished)`;
    if (eitherOf(r)) return `${teamOf(r, r.side)} moneyline or ${teamOf(r, r.side)} ${r.line} (pick one)`;
    const [part, base] = splitMarket(r.market), per = periodWords(part);
    // a part of the game is named from the row's own fields: the log's text calls a first-period side a team total. Tennis has no 'A @ B' game: its text names the player.
    if (r.bet && !(per && String(r.game || '').includes(' @ ') && base !== 'team_total')) { const m = /^Will (.+?) win on [\d-]+\??: (Yes|No)$/.exec(r.bet); return m ? (m[2] === 'Yes' ? `${m[1]} to win` : `${m[1]} not to win (draw or loss)`) : per ? String(r.bet).replace(/ (?:to win )?set \d$/i, ' to win') + per : String(r.bet); }
    const mk = String(r.market || '');
    const ln = r.line == null ? '' : ` ${+r.line > 0 && base === 'spread' ? '+' : ''}${r.line}`;
    if (base === 'total' || /^tt_/.test(base)) return `${base.startsWith('tt_') ? teamOf(r, base.slice(3)) + ' team total ' : ''}${SIDEW[r.side] || r.side}${ln}${per}`;
    if (base === 'spread') return `${teamOf(r, r.side)}${ln}${per}`;
    if (base === 'ml') return `${teamOf(r, r.side)} moneyline${per}`;
    return `${mk} ${r.side || ''}${ln}`;
  }
  const PROP_STAT = {player_threes: '3-pointers', player_rebounds: 'rebounds', player_assists: 'assists', player_total_saves: 'saves', player_shots_on_goal: 'shots on goal',
                     player_points: 'points', player_pass_tds: 'passing TDs', prop_threes: '3-pointers', prop_rebounds: 'rebounds', prop_assists: 'assists', prop_total_saves: 'saves', prop_shots_on_goal: 'shots on goal'};
  const LANE_WORDS = {
    xch_homedog_fade: 'Late exchange price: road side (NHL: mostly road +1.5)',
    nba_threes_under_dog_b2b: 'NBA 3-pointers under: underdog on a back-to-back', nba_threes_under_gap: 'NBA 3-pointers under: price gap (underdogs)',
    nba_reb_under_star_home_or_dog: 'NBA rebounds under: underdog or star at home', nhl_saves_under_gap: 'NHL goalie saves under: price gap',
    nhl_sog_under_gap: 'NHL shots on goal under (paper since Dec 19)', nhl_assists_gap: 'NHL assists: price gap (tracking, not bet)', nfl_pass_td_gap: 'NFL passing TDs: price gap',
    nfl_rain_under: 'NFL rain under: 50%+ rain chance', nfl_rain_under_paper: 'NFL rain under: 50%+ rain chance (paper)',
    tennis_fs_fav: 'Tennis first-set favourite', tennis_hot_fav_slam: 'Tennis hot favourite, Grand Slams', tennis_hot_fav: 'Tennis hot favourite, other events (paper)',
    tennis_serve_fav: 'Tennis serve favourite (paper)', tennis_serve_dog: 'Tennis serve dog (paper)', tennis_hot_dog: 'Tennis hot dog (paper)',
    nfl_cold_home: 'NFL cold: home team vs a visitor not used to it', nfl_cold_home_paper: 'NFL cold: home team vs a visitor not used to it (paper)',
    nba_threes_under_gap_fav_paper: 'NBA 3-pointers under on favourites (paper)'};
  function laneWords(ln, rules) {
    if (!ln) return 'Market watch signals';
    if (LANE_WORDS[ln]) return LANE_WORDS[ln];
    const m = /^sharp ([ABC]) (\w+)$/.exec(ln); if (m) return `Sharp grade ${m[1]} · ${(m[2] || '').toUpperCase()}`;
    const r = rules && rules[ln]; if (r && (r.name || r.desc)) return String(r.name || r.desc);
    return String(ln).replace(/_/g, ' ');
  }
  const amOf = p => { if (p == null || !(p > 0 && p < 1)) return '—'; const a = p >= 0.5 ? -Math.round(100 * p / (1 - p)) : Math.round(100 * (1 - p) / p); return (a > 0 ? '+' : '') + a; };
  const probOfAm = a => { a = +a; return a < 0 ? -a / (-a + 100) : 100 / (a + 100); };
  const propCap = (dec, ln, S) => laneCap({id: 'pr:'}, r4(1 / dec), ln, S);
  const expertCap = posted => Math.round(Math.min(HARD_CEILING, probOfAm(posted) * 1.06) * 1e4) / 1e4;      // his own rule (tail_rule.py): 6% worse than his price, the stake sliding to zero there
  // a limit as American odds, rounded so that the number shown is never past it (53% = -112, not -113)
  const amIn = p => { if (!(p > 0 && p < 1)) return '—'; if (Math.abs(p - HARD_CEILING) < 1e-9) return '-250'; const a = p > 0.5 ? -Math.floor(100 * p / (1 - p) + 1e-6) : Math.ceil(100 * (1 - p) / p - 1e-6); return (a > 0 ? '+' : '') + a; };
  // 12/23 (Sean): the tracker re-checks each open prop row's edge bar on every scan in its final hour (sharp/props_recheck.py). The
  // auto-placer refuses a row whose latest verdict is 'edge gone' or unreadable (tools/betting/autobet_scope.py), so the board does too.
  function edgeOf(pl) {
    if (!pl) return {ok: false, reason: 'not on the live prop board (auto-placer blocks it)', text: ''};   // review r1
    const r = pl.recheck;
    if (!r || typeof r !== 'object' || typeof r.ok !== 'boolean') return {ok: false, reason: 'edge recheck unreadable (auto-placer blocks it)', text: pl.recheck_text || ''};
    return r.ok ? {ok: true, text: pl.recheck_text || ''} : {ok: false, reason: `edge gone (recheck ${r.at || '?'})`, text: (pl.recheck_text || '') || (r.why || '')};
  }
  function family(r) { const s = r.src; if (s === 'sharp') return 'sharp'; if (s === 'props') return 'props'; if (s === 'watch') return 'watch'; return 'systems'; }

  // 12/30 (Sean): a system or lean the board shows (not paper, nothing hard against) with a sharp flag, winning accounts or a Kalshi move on the same side. null = no agreement.
  function agreeOf(r, a, byId) {
    if (family(r) !== 'systems' || !isGameLine(r) || !['BET', 'WATCHING'].includes(a.verdict)) return null;
    const same = arr(r.corr_same), ctx = ctxOf(r), out = [{kind: 'SYSTEM', text: ''}];
    const f = same.filter(x => x.startsWith('p:') || x.startsWith('c:')), n = parseInt(ctx.sharps_with, 10) || 0;
    if (f.length || n) { const s = f.map(x => byId[x]).find(Boolean); out.push({kind: 'SHARP', text: 'Winning accounts are on this side' + (n ? `: ${n} of them` : s && s.rule ? `: ${s.rule}` : '')}); }
    if (String(ctx.kalshi_move).toLowerCase() === 'with' || same.some(x => x.startsWith('w:') && x.endsWith('|kmove'))) out.push({kind: 'KALSHI', text: 'Kalshi\'s price moved toward this side'});
    return out.length > 1 ? out : null;
  }

  // ---------------------------------------------------------------- model
  // inputs: {BL, PL, CV, PC, EX (array of expert picks), now, skipped (Set of ids), tennisPaused, rules}
  // Jan 1: two flags (two systems, or a system and a sharp flag) on the same side of the same market of a game = ONE bet: one row, one stake. The line is not in the key. Same rule as tools/betting/bet_pings.py
  // one_per_bet. Another flag takes the bet off Act now only when it is on the board and blocked now (Kalshi against, a system on the other side) or the bet is placed. Anything else about it (expired, unreadable,
  // conflict) is a note on the row. Props have their own one-per-player rule.
  const NO_BET = new Set(['watch', 'paper P', 'sharp watch', 'sharp C', '', undefined, null]), STOPS = ['Kalshi moved the other way', 'a system or lean is on the other side of this game'];
  function betKeys(r) {
    if (!r || String(r.id || '').startsWith('pr:') || !r.side || r.side === '?' || !(r.event_id || (r.game && r.start))) return [];
    const k = m => [r.sport, r.event_id || r.game + '|' + r.start, String(m || '').toLowerCase().replace(/^(game|fg|full)_/, ''), r.side].join('|').toLowerCase();
    return eitherOf(r) ? [k(r.market), k('ml')] : [k(r.market)];
  }
  // NFL: what a half point is worth, in cents from -110: tools/betting/nfl_keys.py key_cents / move_prob (tests/test_one_bet_0101.py holds the two together)
  const NFLK = {
    cents(m, k, g) { k = Math.abs(k); const d = (o, e) => k in o ? o[k] : e;
      if (m === 'spread') return d({3: 20, 7: 15, 6: 10, 10: 10, 14: 10, 0: 0}, 5);
      if (m === 'total') return d({51: 10, 38: 0}, 5);
      if (m === '1h_spread') return d({0: 15, 3: 10, 7: 10}, 5);
      if (k === 20) return 20; if ([18, 22, 25, 29].includes(k)) return 0;
      if ((k === 17 && g <= 41.5) || ((k === 23 || k === 24) && g >= 43 && g <= 50.5) || (k === 27 && g >= 49)) return 15;
      if (k === 19 && g > 42.5) return 8;
      return d({16: 10, 19: 10, 21: 6, 26: 5, 28: 8, 30: 10}, 5); },
    // the price of a bet at `line`, restated at ref (ref = the lower number): price minus what the move is worth; null = not ours to price
    at(price, m, side, line, ref) {
      if (!['spread', 'total', '1h_spread', '1h_total'].includes(m) || line * 2 % 1 || ref * 2 % 1) return null;
      const g = Math.round(ref / 0.495 * 10) / 10; let c = 0; for (let x = ref; x < line - 1e-9; x += .5) c += this.cents(m, x % 1 ? x + .5 : x, g);
      const pr = a => a > 0 ? 100 / (a + 100) : -a / (100 - a), worth = c ? pr(-110 - c) - pr(-110) : 0;
      return m.endsWith('total') && side === 'over' ? price + worth : price - worth; }};      // the higher number is the better one, for an over the worse one
  const numOf = x => x.r.line == null ? 0 : (x.side === 'over' ? -1 : 1) * +x.r.line, lateOf = x => /^a bet, but not yet/.test(x.how || '') ? 1 : 0;
  function best(L) {      // the one to bet: open now, both prices of a moneyline-or-puck-line row, then the better number, then the better price; NFL numbers up to 3 points apart by NFLK (within .0025 the better number)
    const s = [...L].sort((a, b) => lateOf(a) - lateOf(b) || (b.either ? 1 : 0) - (a.either ? 1 : 0) || numOf(b) - numOf(a) || (a.r.price || 1) - (b.r.price || 1)), a = s[0];
    const T = s.filter(x => lateOf(x) === lateOf(a) && !x.either === !a.either), n = T.map(x => +x.r.line), m = String(a.r.market).toLowerCase(), ref = Math.min(...n);
    if (T.length > 1 && a.r.sport === 'nfl' && !a.either && Math.max(...n) > ref && Math.max(...n) - ref <= 3 && T.every(x => x.price > 0 && x.r.line != null)) {
      const q = T.map(x => NFLK.at(+x.price, m, x.side, +x.r.line, ref)); if (q.every(v => v != null)) { const b = T[q.findIndex(v => v <= Math.min(...q) + .0025)]; return {x: b, keys: b !== a}; } }
    return {x: a, keys: false};
  }
  function oneBet(act, held, rows, now, put, C, rules) {
    const all = [...act.systems, ...act.sharp], at = new Map(), groups = [], who = r => { const s = laneSetting(r, C.laneSet); return (s && s.words) || laneWords(lane(r), rules); };
    for (const x of all) {
      const ks = betKeys(x.r); if (!ks.length) continue;
      let g = null; for (const k of ks) { const h = at.get(k); if (!h || h === g) continue; if (!g) g = h; else { g.items.push(...h.items); for (const q of h.keys) { g.keys.add(q); at.set(q, g); } h.items = []; } }
      if (!g) { g = {items: [], keys: new Set(), notes: [], hold: [], stop: null}; groups.push(g); }
      g.items.push(x); for (const k of ks) { g.keys.add(k); at.set(k, g); }
    }
    const drop = new Set(), ids = new Set(all.map(x => x.id)), groupsOf = r => new Set(betKeys(r).map(k => at.get(k)).filter(Boolean));
    for (const x of held) for (const g of groupsOf(x.r)) g.stop = `this bet is already placed (flagged by ${who(x.r)})`;
    for (const r of rows) {
      if (!r || r.won != null || ids.has(String(r.id)) || NO_BET.has(r.cat) || !['bet', 'held', 'dropped'].includes(r.board_status) || !(startMs(r) > now)) continue;
      const G = groupsOf(r); if (!G.size || held.some(x => x.r === r)) continue;
      let h = [], v = {}, bad = false; try { h = hardFlags(r); v = verdict(r, C, now); } catch (e) { bad = true; }
      const real = h.filter(w => STOPS.includes(w)), also = `Also flagged by ${who(r)}${r.line == null ? '' : ' at ' + (/spread$/.test(r.market) && +r.line > 0 ? '+' : '') + +r.line}; `;
      for (const g of G) {
        if (r.board_status === 'dropped') g.notes.push(also + 'that flag has expired');
        else if (real.length) g.stop = g.stop || `another flag on this same bet is blocked: ${who(r)}: ${real.join('; ')}`;
        else if (h.length) g.notes.push(also + 'there: ' + h.join('; '));
        else if (r.board_status === 'held') g.hold.push(`${who(r)}, on the same bet, is on hold (${r.board_why || 'no reason given'})`);
        else if (bad || v.verdict === 'BLOCKED') g.notes.push(also + 'that flag could not be checked' + (v.why ? ` (${v.why})` : ''));
      }
    }
    for (const g of groups) {
      if (!g.items.length) continue;
      if (g.stop) { for (const x of g.items) { drop.add(x); put(x.fam === 'watch' ? 'systems' : x.fam, (x.a && x.a.lane) || '—', Object.assign(x, {reason: g.stop})); } continue; }
      const {x, keys} = best(g.items), rest = g.items.filter(y => y !== x), auto = [x, ...rest].find(y => y.auto), nums = [...new Set([x, ...rest].map(y => y.bet))];
      x.soft = [...new Set([x, ...rest].flatMap(y => y.soft || []).concat(g.hold))]; if (g.notes.length) x.notes = [...new Set(g.notes)];
      if (!rest.length) continue;
      x.one = {n: rest.length + 1, ids: rest.map(y => y.id), words: [...new Set(rest.map(y => y.words || who(y.r)))], which: nums.length > 1 ? `flagged at ${nums.join(' and at ')}: bet ${x.bet}${keys ? ' (the better deal by the NFL key numbers)' : ''}` : null};
      x.size = Math.max(...[x, ...rest].map(y => +y.size || 0)); if (auto && !x.auto) { x.auto = true; x.how = auto.how; }      // our code bets one of them: nobody places the other by hand
      for (const y of rest) drop.add(y);
    }
    for (const k of ['systems', 'sharp']) act[k] = act[k].filter(x => !drop.has(x));
  }

  function build(I) {
    const now = I.now || Date.now(), C = context(I.PL, I.CV, I.tennisPaused, I.BL && I.BL.lane_settings), skipped = I.skipped || new Set();
    const rows = (I.BL && Array.isArray(I.BL.rows)) ? I.BL.rows : [];
    const placedRows = (I.BL && I.BL.placed && Array.isArray(I.BL.placed.rows)) ? I.BL.placed.rows : [];
    const byId = Object.fromEntries(rows.filter(r => r && typeof r.id === 'string' && /^[pc]:/.test(r.id)).map(r => [r.id, r]));
    // review r1: a placed bet hides only ITS row (bet id); placed rows with no id match on game|market|side|line, all four present
    const placedMatch = new Set(placedRows.map(p => String(p.match || p.pick || '')).filter(Boolean));
    const pkey = x => (x.event_id && x.market && x.side && x.line != null) ? `${x.event_id}|${x.market}|${x.side}|${x.line}` : null;
    const placedPos = new Set(placedRows.filter(p => !(p.match || p.pick) && Date.parse(p.start) > now).map(pkey).filter(Boolean));
    const agree = [];
    const act = {systems: [], sharp: [], props: [], experts: []}, notbet = {systems: {}, sharp: {}, props: {}, experts: {}, watch: {}}, held = [], skippedRows = [];
    // 12/29 (Sean: one selector for the whole board): a paper, tracked or test row shows the reader's best price too; with none it says so.
    // Display only: its reason and its place under Not betting stay as they are (books_off marks only the rows that would be a bet).
    const shown = item => { if (!Array.isArray(I.books) || item.fam === 'experts' || item.books_off || item.no_book || item.flag_venue) return;
      const q = readerQuote(I, item.qr || item.r); if (!q || !(item.price > 0)) return;
      item.flag_price = item.price; item.flag_venue = item.venue;
      if (q.price != null) { item.price = q.price; item.venue = q.venue; } else item.no_book = true; };
    const put = (fam, ln, item) => { shown(item); const g = notbet[fam][ln] || (notbet[fam][ln] = {lane: ln, words: ln === '—' && fam === 'sharp' ? 'Sharp watch signals (below flag level)' : laneWords(ln === '—' ? null : ln, I.rules), rows: [], why: {}}); g.rows.push(item); g.why[item.reason] = (g.why[item.reason] || 0) + 1; };
    const seenProp = new Set();
    for (const r of rows) {
      const st = startMs(r);
      if (r.won != null || (st != null && st <= now)) continue;                // started / settled rows are gone (the Bet tracker keeps them)
      if (st == null) { if ((+r.size || 0) > 0 && r.src !== 'watch') put(family(r), lane(r) || '—', {id: String(r.id), r, fam: family(r), start: r.start, sport: r.sport, game: r.game, ev: r.event_id, side: r.side, bet: betWords(r), size: +r.size || 0, reason: 'start unreadable (blocked, fail closed)'}); continue; }
      const a = verdict(r, C, now), fam = family(r), id = String(r.id);
      if (String(r.id || '').startsWith('pr:')) seenProp.add(String(r.id).slice(3));
      const isPlaced = a.verdict === 'HELD' || placedMatch.has(id) || (id.startsWith('pr:') && placedMatch.has(id.slice(3))) || (pkey(r) && placedPos.has(pkey(r)));
      const item = {id, r, a, fam, start: r.start, sport: r.sport, game: r.game, ev: r.event_id, side: r.side, bet: betWords(r), size: +r.size || 0,
                    price: r.price, venue: r.venue, soft: a.soft, hard: a.hard, either: eitherOf(r)};
      if (isPlaced) { held.push(Object.assign(item, {reason: 'already placed'})); continue; }
      const ls = laneSetting(r, C.laneSet);
      if (fam === 'systems' && ls) { item.words = ls.words; if (ls.u && a.verdict === 'BET') item.size = ls.u; }
      const ag = agreeOf(r, a, byId); if (ag) agree.push({id, r, start: r.start, sport: r.sport, game: r.game, bet: item.bet, price: r.price, venue: r.venue, words: (ls && ls.words) || laneWords(a.lane, I.rules), signals: ag, call: a.verdict === 'BET' ? 'A bet: see Act now' : 'Not a bet: ' + reasonWords(a, r)});
      if (a.verdict === 'BET') {
        const from = ls && ls.bet_from, own = typeof from === 'number' && from !== 125;      // 125 = the first ping of a lane without its own time
        // 12/30 (Sean: "why did we lose the soccer unders from the board?"): a bet that can't be bet yet is still a bet. It stays in Act now and says from when.
        const early = own && st - now > from * 60000 ? `${new Date(st - from * 60000).toLocaleTimeString('en-US', {timeZone: 'America/New_York', hour: 'numeric', minute: '2-digit'})} ET (${from % 60 ? from + ' minutes' : from / 60 + (from === 60 ? ' hour' : ' hours')} before the start)` : null;
        if (skipped.has(id)) { skippedRows.push(Object.assign(item, {reason: 'you skipped it on this device'})); continue; }
        let pl = null; if (fam === 'props') pl = C.props && C.props[id.slice(3)];
        const eg = fam === 'props' ? edgeOf(pl) : null;
        if (eg && !eg.ok) { put(fam, a.lane || '—', Object.assign(item, {reason: eg.reason, edge: eg.text})); continue; }
        if (eg && eg.text) item.edge = eg.text;
        // placer_cap = the limit of the lane: what our code may pay and what the ping calls Max (private copy). cap = the public bet-to: flag + 3 points, never past it.
        item.placer_cap = laneCap(r, r.price, r.rec_lane || lane(r), C.laneSet); item.cap = betTo(r.price, item.placer_cap);
        const hf = fam === 'props' ? (pl && okP(pl.fair) ? pl.fair : fairOf(r)) : fairOf(r);      // the placer is given the live row's fair price
        if (fam === 'props' && heavySkip(r.price, hf)) { put(fam, a.lane || '—', Object.assign(item, {reason: HEAVY})); continue; }
        const q = readerQuote(I, r);
        if (q) {
          if (q.block) { put(fam, a.lane || '—', Object.assign(item, {reason: q.block, books_off: true})); continue; }
          if (item.cap != null && q.price > item.cap + 1e-9 && r.price < HARD_CEILING) { put(fam, a.lane || '—', Object.assign(item, {reason: 'past the bet-to at your books', books_off: true})); continue; }
          item.price = q.price; item.venue = q.venue; item.flag_price = r.price; item.flag_venue = r.venue;
          if (item.cap == null && heavySkip(q.price, hf)) { put(fam, a.lane || '—', Object.assign(item, {reason: HEAVY})); continue; }
        }
        item.how = fam === 'props' ? (pl && pl.not_fillable === true ? `auto-placer could not fill it so far${pl.not_fillable_why ? ' (' + pl.not_fillable_why + ')' : ''}; a later fill still counts` : ls && ls.mode === 'hand' ? 'place it now' : AUTO_HOW) : ourCodeBets(r, ls, C.laneSet) ? AUTO_HOW : 'place it now';
        item.auto = (fam === 'props' && !(ls && ls.mode === 'hand')) || ourCodeBets(r, ls, C.laneSet);
        if (early) item.how = item.auto ? `our code bets this one automatically from ${early}: do not place it now` : `a bet, but not yet: place it from ${early}`;
        act[fam === 'watch' ? 'systems' : fam].push(item); continue;
      }
      if (a.verdict === 'WATCHING' && String(a.why || '').startsWith(TRACK_WORDS)) { const tw = trackWords(C.props && C.props[id.slice(3)]); put(fam, a.lane || '—', Object.assign(item, tw)); continue; }
      put(fam, a.lane || '—', Object.assign(item, {reason: reasonWords(a, r)}));
    }
    oneBet(act, held, rows, now, put, C, I.rules);
    // live prop rows the bet log has not picked up yet (the placer reads props_live directly)
    for (const p of (I.PL && I.PL.rows) || []) {
      const key = String(p.key); if (seenProp.has(key)) continue;
      const st = Date.parse(p.start); if (!(st > now) || p.won != null) continue;
      const id = 'pr:' + key, ln = p.lane || '—';
      const item = {id, r: p, a: null, fam: 'props', start: p.start, sport: p.sport, game: p.game, ev: p.espn || p.odds_id, side: p.side || 'under',
                    bet: `${p.player} ${p.side || 'under'} ${p.line} ${PROP_STAT[p.market] || p.market}`, size: +p.size_u || 0, price: p.price ? 1 / p.price : null, venue: p.book, soft: [], hard: []};
      const bp = p.book_prices && typeof p.book_prices === 'object' ? Object.fromEntries(Object.entries(p.book_prices).filter(([, d]) => +d > 1).map(([b, d]) => [b, Math.round(1e4 / +d) / 1e4])) : null;
      item.qr = Object.assign({venue: p.book, price: item.price}, bp ? {px: {flag: {by: bp, read: ['DK', 'FD', 'Caesars']}}} : {});      // decimal prices -> the selector's costs
      if (placedMatch.has(key) || placedMatch.has(id)) { held.push(Object.assign(item, {reason: 'already placed'})); continue; }
      const laneLive = C.lanes && Array.isArray(C.lanes.live) && C.lanes.live.includes(p.lane);
      const pw = watchOnly({lane: p.lane, market: p.market, sport: p.sport, key});      // 12/25: NHL assists are tracking only
      if (p.live === true && laneLive && p.scratched !== true && !p.paper_only && !p.reference_only && !pw) {
        if (skipped.has(id)) { skippedRows.push(Object.assign(item, {reason: 'you skipped it on this device'})); continue; }
        const eg = edgeOf(p);
        if (!eg.ok) { put('props', ln, Object.assign(item, {reason: eg.reason, edge: eg.text})); continue; }
        if (eg.text) item.edge = eg.text;
        item.placer_cap = propCap(p.price, p.lane, C.laneSet); item.cap = betTo(item.price, item.placer_cap); item.auto = true;
        if (heavySkip(item.price, p.fair)) { put('props', ln, Object.assign(item, {reason: HEAVY})); continue; }
        const q = readerQuote(I, item.qr);
        if (q) {
          if (q.block) { put('props', ln, Object.assign(item, {reason: q.block, books_off: true})); continue; }
          if (item.cap != null && q.price > item.cap + 1e-9) { put('props', ln, Object.assign(item, {reason: 'past the bet-to at your books', books_off: true})); continue; }
          item.flag_price = item.price; item.flag_venue = item.venue; item.price = q.price; item.venue = q.venue;
          if (item.cap == null && heavySkip(q.price, p.fair)) { put('props', ln, Object.assign(item, {reason: HEAVY})); continue; }
        }
        item.how = p.not_fillable === true ? `auto-placer could not fill it so far${p.not_fillable_why ? ' (' + p.not_fillable_why + ')' : ''}; a later fill still counts` : AUTO_HOW;
        act.props.push(item); continue;
      }
      if (pw && p.live === true && laneLive && p.scratched !== true && !p.paper_only) { put('props', ln, Object.assign(item, trackWords(p))); continue; }
      put('props', ln, Object.assign(item, {reason: p.scratched === true ? ('scratched: ' + (p.scratch_why || "Kalshi moved against this player's line")) : p.not_fillable === true ? 'not fillable so far (a later fill still counts)'
        : p.dup_player ? 'one bet per player: another line of this player is the bet' : p.yielded_to_pilot ? 'the back-to-back lane has this player' : !laneLive || p.paper_only ? 'paper lane (logged, never bet)' : 'not live on the board'}));
    }
    // expert tails (private page): picks still pending, before the start
    for (const x of I.EX || []) {
      if (!TAILED.has(x.expert) || x.result !== 'pending' || x.status !== 'published') continue;
      const st = Date.parse(x.starts_at || (x.game || {}).start); if (!(st > now)) continue;
      const id = 'x:' + x.id, age = (now - Date.parse(x.created_at || x.first_seen)) / 60000;    // review r1: when he posted it, not when our log saw it
      const item = {id, r: x, a: null, fam: 'experts', start: new Date(st).toISOString(), sport: x.league_name, game: ((x.game || {}).teams || []).join(' @ '), ev: null, side: null,
                    bet: String(x.play || ''), size: +x.units || 0, posted: x.odds, cap: x.odds != null ? expertCap(x.odds) : null, expert: EXPERT_NAME[x.expert] || x.expert, soft: [], hard: []};
      if (st - now < 10 * 60000) { put('experts', EXPERT_NAME[x.expert] || x.expert, Object.assign(item, {reason: 'starts in under 10 minutes: the expert job skips it'})); continue; }
      if (age > EXPERT_FRESH_MIN) { put('experts', EXPERT_NAME[x.expert] || x.expert, Object.assign(item, {reason: `posted ${Math.round(age / 60) >= 1 ? Math.round(age / 60) + ' h' : Math.round(age) + ' min'} ago: the expert job has tailed it or reported NOT PLACED (Bets chat)`})); continue; }
      if (skipped.has(id)) { skippedRows.push(Object.assign(item, {reason: 'you skipped it on this device'})); continue; }
      item.how = 'expert job tails it within minutes'; item.auto = true; act.experts.push(item);
    }
    agree.sort((x, y) => Date.parse(x.start) - Date.parse(y.start));
    for (const k of Object.keys(act)) act[k].sort((x, y) => Date.parse(x.start) - Date.parse(y.start));
    // coming up: the props job's queue + T-90 pre-checks (information only)
    const coming = [];
    const PCq = (I.PC && Array.isArray(I.PC.queue)) ? I.PC.queue : [], PCc = (I.PC && I.PC.checks) || {};
    for (const g of PCq) {
      const st = Date.parse(g.start), m = (st - now) / 60000; if (!(m > 0)) continue;
      const chk = PCc[g.event_id] || null, b2b = !!g.spot;
      if (!b2b && !chk && m > 105) continue;        // plain games appear when their pre-check is due; back-to-back spots all day
      const nmT = t => String(t || '').toLowerCase().replace(/^los angeles /, 'la ').trim();     // Odds API 'Los Angeles Clippers' = ESPN 'LA Clippers'
      const confirmed = act.props.filter(x => { const [a, h] = String(x.game || '').split(' @ '); return nmT(a) === nmT(g.away) && nmT(h) === nmT(g.home); }).length;
      const state = m <= 60 ? 'CONFIRM' : chk ? 'PRE-CHECKED' : 'QUEUED';
      coming.push({g, chk, state, minutes: Math.round(m), confirmed});
    }
    const nextCheck = nextScheduled(I.PC, now);
    return {agree, act, notbet, held, skipped: skippedRows, coming, nextCheck, errors: C.errors, n: Object.values(act).reduce((s, L) => s + L.length, 0)};
  }

  function reasonWords(a, r) {
    const v = a.verdict, why = String(a.why || '');
    if (v === 'BLOCKED') return (a.hard && a.hard.length ? a.hard : [why]).map(h => h.replace(/^board says (held|dropped|pass|wait|paper)(: )?/, (m0, s) => ({held: 'held by the board', dropped: 'dropped by the board', pass: 'passed by the board', wait: 'waiting (not a bet yet)', paper: 'paper'})[s] + (m0.endsWith(': ') ? ': ' : ''))).join('; ');
    if (v === 'WATCHING' && why.startsWith(TRACK_WORDS)) return TRACK_WORDS + ' (NHL assists)';
    if (v === 'WATCHING' && /^(alert only|on the board, not rec)/.test(why)) return why;
    if (v === 'WATCHING' && why.startsWith('heavy favorite: ')) return HEAVY;
    if (v === 'WATCHING') return 'watching only (live lane, not a bet tier)' + (/TENNIS_PAUSED/.test(why) ? ': tennis paused' : /^heavy favorite/.test(why) ? ': ' + why : '');
    if (v === 'PAPER') {
      if (r.lane_tier === 'tracked') return 'tracked only (counted in the record, never bet)';
      if (/^(paper lane \(tracked|lane is off)/.test(why)) return why;
      if (/1Q market/.test(why)) return '1Q market (paper only)';
      if (/alerts off/.test(why)) return 'lane switched off for bets';
      if (r.src === 'watch') return 'market watch signal (never a bet)';
      return 'paper lane (logged, never bet)';
    }
    return why;
  }

  function nextScheduled(PC, now) {
    const q = (PC && PC.queue) || []; let best = null;
    for (const g of q) for (const k of ['precheck_at', 'confirm_at']) { const t = Date.parse(g[k]); if (t > now && (!best || t < best.t)) best = {t, what: k === 'precheck_at' ? 'pre-check' : 'confirm (flag)', game: g.game}; }
    return best;
  }

  const api = {NFLK, laneSetting, isGameLine, agreeOf, eitherOf, watchOnly, TRACK_WORDS, verdict, hardFlags, softFlags, classify, laneGate, lane, context, build, betWords, laneWords, propCap, laneCap, betTo, past250, heavySkip, expertCap, amOf, amIn, reasonWords};
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.ActNow = api;
})(typeof window !== 'undefined' ? window : this);

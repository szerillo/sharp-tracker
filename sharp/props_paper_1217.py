#!/usr/bin/env python3
"""Nine prop PAPER lanes (Sean, Dec 17; research/process/PROP_EDGE_HUNT_2026-12-17.md P1 and PROP_SEGMENTS_2026-12-17.md proposals 1-9).

PAPER ONLY, logging only, no money. No lane here is in sharp/lane_tiers.LIVE_LANES (asserted at import and in tests), rows carry
tier 'paper', live False, paper_only True, and they never reach data/state/props_live.json (the auto-bettor's board). sharp/bet_log.py
shows them under 'Paper rules' (cat 'paper P'). Log: data/state/props_paper_1217.jsonl; live threes-lane tags: props_threes_tags_1217.jsonl.

Shared rules (the research's): Pinnacle proportional no-vig fair at the same line; 'gap' lanes need the best US price to beat it by 2%+ and
Pinnacle's quote to be at most 10 minutes old; 'main' lanes bet every line that matches the filter at Pinnacle's main line (fair closest to
0.5) with no gap required. Prices: best of DK / FD / Caesars only (Sean: no MGM / BetRivers), except the one reference-only BetRivers lane.
One row per game / player / market / side, the first time it qualifies; 0.25u flat paper stake. Every later look until the start is appended
to the row's 'looks' (minutes before, Pinnacle fair, best price), and the last look is the close (close_fair, clv).
Tags (research definitions): homeaway and rest (team played the day before = b2b) from data/<sport>/schedule.json + ESPN rosters;
favdog and the game total from Pinnacle's own game lines (h2h + totals, one call per sport per pass); total tercile cut points from the
research training seasons; NBA tier from the player's points line (star >= 20.5, starter >= 12.5); NFL tier from the receiving-yards line.
Read at 150 graded rows or Jan 31 (MLB: June 1). Kill: ROI and closing value both < 0 at the read, or ROI <= -15% after 75 rows.
Fill reality (Sean, Dec 17): every row is checked against Novig / Kalshi / Polymarket / ProphetX by a read-only local script
(tools/betting/paper_fill_reality.py in the OpenClaw workspace; ProphetX needs Sean's local key), and a weekly report compares.
Called from sharp/props_live.main() AFTER the live board is written, inside try/except, so a failure here cannot change the board."""
import json, math, os, re, tempfile, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
LOG = os.path.join(ROOT, 'data', 'state', 'props_paper_1217.jsonl')
TAGS = os.path.join(ROOT, 'data', 'state', 'props_threes_tags_1217.jsonl')
LIVE_LOG = os.path.join(ROOT, 'data', 'state', 'props_paper.jsonl')      # the live threes lane's rows (props_live)
BOOKS = {'fanduel': 'FD', 'williamhill_us': 'Caesars', 'draftkings': 'DK'}
REF_BOOKS = {'betrivers': 'BetRivers'}      # reference only: Sean has no BetRivers account
CONS_BOOKS = {'fanduel': 'FD', 'williamhill_us': 'Caesars', 'draftkings': 'DK', 'betmgm': 'MGM', 'betrivers': 'BetRivers'}   # 12/17 nopin lane: consensus only (prices from BOOKS)
STAKE = 0.25
SPORTS = {'nba': ('basketball_nba', 'basketball/nba'), 'nfl': ('americanfootball_nfl', 'football/nfl'), 'mlb': ('baseball_mlb', 'baseball/mlb')}
TOTAL_CUT = {'nba': (222.0, 230.5), 'nfl': (42.0, 46.0), 'mlb': (8.0, 9.0)}       # research training terciles (prop_seg_1217 add_*.json tcut)
PIN_MAX_AGE_MIN = 10
WIN = (9, 60)          # minutes before the start: same window as props_live (0.15 h to 1 h)

LANES = {
    # 1. P1: NBA threes unders, late look (T-30 to T-9), best DK/FD/Caesars, gap 2%+
    'nba_threes_under_late': dict(n=1, sport='nba', market='player_threes', sides=('under',), mode='gap', win=(9, 30)),
    # 3. NBA rebounds unders, gap: star at home, or the underdog
    'nba_reb_under_star_home_or_dog': dict(n=3, sport='nba', market='player_rebounds', sides=('under',), mode='gap', need_team=True,
                                           when=lambda t, ln: (t.get('tier') == 'star' and t.get('homeaway') == 'home') or t.get('favdog') == 'dog'),
    # 4. NBA assists unders on back-to-backs, gap
    'nba_ast_under_b2b': dict(n=4, sport='nba', market='player_assists', sides=('under',), mode='gap', need_team=True,
                              when=lambda t, ln: t.get('rest') == 'b2b'),
    # 5. NBA rebounds unders, line >= 7.5 in a low-total game (< 222), every line
    'nba_reb_under_highline_lowtotal': dict(n=5, sport='nba', market='player_rebounds', sides=('under',), mode='main',
                                            when=lambda t, ln: ln >= 7.5 and t.get('total_tier') == 'low'),
    # 6. MLB pitcher strikeouts, both sides, gap (activates in season: no MLB events before then, so no calls)
    'mlb_k_gap': dict(n=6, sport='mlb', market='pitcher_strikeouts', sides=('over', 'under'), mode='gap'),
    # 7. NBA PRA unders at BetRivers, line >= 27.5, gap: REFERENCE ONLY (no BetRivers account)
    'nba_pra_under_betrivers_ref': dict(n=7, sport='nba', market='player_points_rebounds_assists', sides=('under',), mode='gap', books=REF_BOOKS,
                                        reference_only=True, when=lambda t, ln: ln >= 27.5),
    # 8. NFL receptions unders, top receivers (receiving-yards line >= 60.5), away team, every line
    'nfl_rec_under_top_away': dict(n=8, sport='nfl', market='player_receptions', sides=('under',), mode='main', need_team=True,
                                   when=lambda t, ln: (t.get('rec_yds_line') or 0) >= 60.5 and t.get('homeaway') == 'away'),
    # 9. NBA threes unders, underdog on a back-to-back, every line
    'nba_threes_under_dog_b2b': dict(n=9, sport='nba', market='player_threes', sides=('under',), mode='main', need_team=True,
                                     when=lambda t, ln: t.get('favdog') == 'dog' and t.get('rest') == 'b2b'),
    # 10. 12/17 (Sean): NBA threes unders WITHOUT a Pinnacle line, underdog on a back-to-back (pre-reg research/process/THREES_NONPIN_PREREG_2026-12-17.md).
    # Backtest failed the pilot bar (train -10.5% on 658, holdout +1.1% on 456, this season -8.0% on 131): PAPER only, forward record.
    # Line = US main line (both sides at the most of DK/FD/Caesars/MGM/BetRivers); fair = their average proportional no-vig (2+ books);
    # price = best DK/FD/Caesars under; Pinnacle must have NO two-way threes price for the player.
    'nba_threes_under_dog_b2b_nopin': dict(n=10, sport='nba', market='player_threes', sides=('under',), mode='nopin', need_team=True,
                                           when=lambda t, ln: t.get('favdog') == 'dog' and t.get('rest') == 'b2b'),
    # 12/19 (Sean, split hunt; workspace research/process/SPLIT_HUNT_2026-12-19.md, hunt.py): two PAPER lanes, log only, never bet.
    # Split-hunt pool rules ('bettable'): Pinnacle main line (fair closest to 0.5, quote <= 10 min old), price = best FanDuel / Caesars (no
    # DraftKings), at least 2 of DK / FD / Caesars post the under at that line, price >= 1.20, heavy-favourite rule (cost 1/p + 1.16c above
    # -250 needs the fair to beat it). Every player, no gap required.
    # 13. NBA assists unders in the PLAYOFFS (ESPN season type 3). Logs by itself once playoff games appear (no playoff game before April).
    #     Backtest: train +4.9% on 1,225, holdout +9.9% on 615 (q 0.01).
    'nba_ast_under_playoffs': dict(n=13, sport='nba', market='player_assists', sides=('under',), mode='main', books=dict(fanduel='FD', williamhill_us='Caesars'),
                                   bettable=True, when=lambda t, ln: t.get('postseason') is True),
    # 14. NBA points unders when the player's team played OVERTIME last night (back-to-back, last game 5+ periods in the ESPN line score;
    #     the hunt's 250+ team minutes). Backtest: train +18.5% on 147, holdout +15.0% on 78 (watch tier: too few rows a season).
    'nba_pts_under_ot_last': dict(n=14, sport='nba', market='player_points', sides=('under',), mode='main', books=dict(fanduel='FD', williamhill_us='Caesars'),
                                  bettable=True, need_team=True, when=lambda t, ln: t.get('rest') == 'b2b' and t.get('ot_last') is True),
}
ND_BOOKS = dict(fanduel='FD', williamhill_us='Caesars')
HEAVY_COST, FEE_GAP, BETTABLE_FLOOR, BETTABLE_MIN_POST = 250.0 / 350.0, 0.0116, 1.2, 2


def bettable_why(BB, side, ln, price, fair):
    """12/19: the split hunt's bettable check for one paper row (None = bettable). BB = book -> quotes for this player / market."""
    post = sum(1 for bk in BOOKS if good_price((BB.get(bk) or {}).get((side, ln))))
    if post < BETTABLE_MIN_POST: return f'only {post} of DK / FD / Caesars post it'
    if not price >= BETTABLE_FLOOR: return 'below the -500 floor'
    cost = 1 / price + FEE_GAP
    if cost > HEAVY_COST + 1e-9 and not fair > cost: return 'heavy favourite'
    return None
TAG_LANE = 'nba_threes_tags'      # 2. tags on the live threes lane's rows (no bets; own file)
EXTRA = {'nba': ('player_points',), 'nfl': ('player_reception_yds',), 'mlb': ()}      # fetched for tags only


def _assert_paper():
    """12/17 (Sean): only the PILOT_1217 lanes may be live (0.1u pilots); every other lane here must stay paper."""
    from sharp.lane_tiers import LIVE_LANES, PILOT_1217
    bad = ((set(LANES) | {TAG_LANE}) - set(PILOT_1217)) & set(LIVE_LANES)
    if bad: raise RuntimeError(f'props_paper_1217 lanes must stay paper; in LIVE_LANES: {sorted(bad)}')
    if set(PILOT_1217) - set(LANES): raise RuntimeError(f'unknown pilot lanes: {sorted(set(PILOT_1217) - set(LANES))}')
    if any(LANES[k].get('reference_only') for k in PILOT_1217): raise RuntimeError('a reference-only lane cannot be a pilot')
    from sharp.lane_tiers import THREES_TRIM_PAPER
    if THREES_TRIM_PAPER in LIVE_LANES or THREES_TRIM_PAPER in PILOT_1217: raise RuntimeError('the 3 PT B2B Under Trim lane must stay paper')


_assert_paper()


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def ts(s):
    s = s.replace('Z', '+00:00')
    if re.match(r'^\d{4}-\d\d-\d\dT\d\d:\d\d\+', s): s = s[:16] + ':00' + s[16:]
    return dt.datetime.fromisoformat(s)


def _nm(s):
    from sharp.props_test import nm
    return nm(s)


def team_nm(s, sp='nba'):
    """Odds API or ESPN team name -> ESPN's normalised spelling (sharp/team_names.py; 12/17 'Los Angeles Clippers' -> 'LA Clippers')."""
    from sharp.team_names import espn_name
    return espn_name(sp, s)


def markets_for(sp):
    return sorted({R['market'] for R in LANES.values() if R['sport'] == sp} | set(EXTRA.get(sp, ())) | ({'player_threes'} if sp == 'nba' else set()))


def books_for(sp):
    return sorted(set(BOOKS) | {b for R in LANES.values() if R['sport'] == sp for b in R.get('books', {})}
                  | (set(CONS_BOOKS) if any(R['mode'] == 'nopin' and R['sport'] == sp for R in LANES.values()) else set()))


def us_main(BB):
    """12/17 nopin lane: (line, consensus under fair, n books) from DK/FD/Caesars/MGM/BetRivers two-way quotes, or None.
    Line = quoted both ways at the most books; tie -> consensus over fair closest to 0.5. Needs 2+ books."""
    C = {}
    ok = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and x > 1      # review: a 0 / None / text quote is skipped, never divided
    for bk in CONS_BOOKS:
        B = BB.get(bk) or {}
        for ln in two_way(B):
            o, u = B[('over', ln)], B[('under', ln)]
            if ok(o) and ok(u): C.setdefault(ln, []).append((1 / u) / (1 / o + 1 / u))
    if not C: return None
    top = max(len(v) for v in C.values())
    ln = min((x for x, v in C.items() if len(v) == top), key=lambda x: abs((1 - sum(C[x]) / len(C[x])) - 0.5))
    if len(C[ln]) < 2: return None
    return ln, sum(C[ln]) / len(C[ln]), len(C[ln])


PRICE_MIN, PRICE_MAX = 1.05, 21.0   # r2 (Sean 12/17): decimal for American -2000 .. +2000; outside is a glitch for these props


def readable_price(x):
    """12/17 F12: a real finite decimal number above 1 (None / text / numeric text / bool / NaN / inf / <= 1 are not)."""
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 1


def good_price(x):
    """12/17 F12 r2: a usable prop price: readable_price AND inside the sanity cap (American |odds| <= 2000;
    |odds| < 100 can't exist in a decimal feed; an unsigned American-looking value like 150 is above the cap)."""
    return readable_price(x) and PRICE_MIN <= x <= PRICE_MAX


def quotes(d, warn=False):
    """(market, player) -> book -> {(side, line): price, 'ts': ..} from one Odds API event-odds response.
    12/17 F12: a bad price (missing / text, see good_price) skips only that quote, never coerced; warn=True prints one line per skipped quote."""
    Q = {}
    for b in (d or {}).get('bookmakers') or []:
        for m in b.get('markets') or []:
            for o in m.get('outcomes') or []:
                if o.get('point') is None or o.get('name') not in ('Over', 'Under'): continue
                q = Q.setdefault((m['key'], o.get('description')), {}).setdefault(b['key'], {})
                q['ts'] = m.get('last_update') or b.get('last_update')
                if not good_price(o.get('price')):
                    if warn: print(f"[props_paper_1217] WARNING bad price skipped: {d.get('id')} {b['key']} {m['key']} {o.get('description')} "
                                   f"{o['name'].lower()} {o['point']} price={o.get('price')!r}")
                    q['bad'] = True       # review r1: marks the book; main / nopin lanes skip a player whose Pinnacle had a bad quote
                    continue
                q[(o['name'].lower(), o['point'])] = o['price']
    return Q


def two_way(B):
    return sorted({ln for k in B if isinstance(k, tuple) for ln in [k[1]] if ('over', ln) in B and ('under', ln) in B})


def pin_main(P):
    """Pinnacle's main line: the two-way line whose no-vig over fair is closest to 0.5 -> (line, fair_over) or None"""
    best = None
    for ln in two_way(P):
        fo = (1 / P[('over', ln)]) / (1 / P[('over', ln)] + 1 / P[('under', ln)])
        if best is None or abs(fo - 0.5) < abs(best[1] - 0.5): best = (ln, fo)
    return best


def age_min(t, now):
    try: return round((now - ts(t)).total_seconds() / 60, 1)
    except Exception: return None


def total_tier(sp, total):
    if total is None or sp not in TOTAL_CUT: return None
    a, b = TOTAL_CUT[sp]; return 'low' if total < a else 'mid' if total < b else 'high'


def price_bucket(p): return '<1.67' if p < 1.67 else '1.67-1.99' if p < 2.0 else '2.00-2.49' if p < 2.5 else '>=2.50'


def ref_line(Q, mk, player):
    P = (Q.get((mk, player)) or {}).get('pinnacle') or {}
    m = pin_main(P)
    if m: return m[0]
    ls = sorted({k[1] for bk, B in (Q.get((mk, player)) or {}).items() for k in B if isinstance(k, tuple)})
    return ls[len(ls) // 2] if ls else None


def team_favdog(ctx, player):
    """'fav' / 'dog' for the player's team on Pinnacle's game moneyline (ctx['favorite'] from game_lines, which needs both game prices
    readable and different), else None (unreadable / missing game price, or the player not placed on exactly one team). The one definition
    used by the dog-B2B pilot (player_tags) and, from 12/17 4:30 PM (Sean), the live nba_threes_under_gap lane's underdog-only gate."""
    side = ctx['team_of'](player) if ctx.get('team_of') else None
    if side in ('home', 'away') and ctx.get('favorite') in ('home', 'away'): return 'fav' if ctx['favorite'] == side else 'dog'
    return None


def threes_favdog(get, api, key, e, start, player, state, root=ROOT):
    """12/17 4:30 PM (Sean): (favdog, why) for one nba_threes_under_gap row at flag time, from props_live. state: a dict kept for one pass
    (Pinnacle NBA game lines fetched once per pass, only when a threes row is flagged; ESPN roster cache). Never raises: any failure is
    (None, reason), and None means no underdog, so the row is not a live bet (fail closed)."""
    try:
        if 'lines' not in state: state['lines'] = game_lines(get, api, key, SPORTS['nba'][0])
        if 'cache' not in state:
            try: state['cache'] = json.load(open(_cache_path()))
            except Exception: state['cache'] = {}
        ctx = context(get, 'nba', e, start, state['lines'], state['cache'], root)
        fd = team_favdog(ctx, player)
        if fd: return fd, None
        if ctx.get('favorite') not in ('home', 'away'): return None, 'no readable Pinnacle game moneyline (no underdog: no bet)'
        return None, "player's team unknown (schedule / ESPN roster): no bet"
    except Exception as ex:
        return None, f'underdog check failed: {ex!r}'


def player_tags(sp, Q, player, ctx):
    """Tags for one player in one game. ctx: home/away team names, team_of(player) -> 'home'/'away'/None, b2b {'home','away'},
    favorite ('home'/'away'/None), total."""
    side = ctx['team_of'](player) if ctx.get('team_of') else None
    t = dict(homeaway=side, total=ctx.get('total'), total_tier=total_tier(sp, ctx.get('total')))
    if ctx.get('postseason') is not None: t['postseason'] = ctx['postseason']      # 12/19: ESPN season type 3 (playoffs)
    if side: t['rest'] = 'b2b' if (ctx.get('b2b') or {}).get(side) else 'rested'
    if side and t.get('rest') == 'b2b':      # 12/19 (Sean, split hunt) paper tags: overtime last night; miles travelled since last night
        ot = (ctx.get('ot_last') or {}).get(side)
        if ot is not None: t['ot_last'] = ot
        mi = (ctx.get('miles') or {}).get(side)
        if mi is not None: t['b2b_miles'] = mi; t['travel_1000'] = mi >= TRAVEL_MILES
    fd = team_favdog(ctx, player)
    if fd: t['favdog'] = fd
    if sp == 'nba':
        v = ref_line(Q, 'player_points', player); t['points_line'] = v
        t['tier'] = None if v is None else 'star' if v >= 20.5 else 'starter' if v >= 12.5 else 'bench'
    if sp == 'nfl':
        v = ref_line(Q, 'player_reception_yds', player); t['rec_yds_line'] = v
        t['tier'] = None if v is None else 'top' if v >= 60.5 else 'mid' if v >= 35.5 else 'low'
    if sp == 'mlb':
        v = ref_line(Q, 'pitcher_strikeouts', player); t['k_line'] = v
        t['tier'] = None if v is None else 'K top' if v >= 6.5 else 'K mid' if v >= 4.5 else 'K low'
    return t


# ---- 12/17 ~21:30 ET (Sean, "price-gap paper log YES"; research/process/THREES_SLICES_2026-12-17.md): on every underdog-B2B threes row
# (the 0.5u pilot and the no-Pinnacle paper sub-lane) stamp, on paper only (no money, never read by any bet decision), Pinnacle's no-vig
# fair, the best domestic price and book, the gap between them, the US books' own fair and main line, and how many teammates flagged.
# It builds a clean forward sample for re-testing a price floor / Pinnacle-vs-domestic slices (P-3FLOOR said ~2,000 rows).
PGAP_LANES = ('nba_threes_under_dog_b2b', 'nba_threes_under_dog_b2b_nopin', 'nba_threes_under_dog_b2b_trim')
# 12/18 (Sean): the paper lane of trimmed pilot rows (lane_tiers.THREES_TRIM_PAPER). Not in LANES (flag() never makes rows for it); a pilot row
# moves there in pilot_decide. record() reports it like a lane.
TRIM_LANE = 'nba_threes_under_dog_b2b_trim'
TRIM_LANE_N = 11


def trim_hit(r):
    """12/18 (Sean): (True, pin_minus_dom) when a dog-B2B pilot row meets the trim rule: flagged from THREES_TRIM_FROM and its price-gap stamp
    has pin_minus_dom <= THREES_TRIM_PTS (Pinnacle's no-vig under 2+ pts below the US books' own). No usable pin_minus_dom -> (False, None)."""
    from sharp.lane_tiers import THREES_PILOT_LANE, THREES_TRIM_FROM, THREES_TRIM_PTS
    if r.get('lane') != THREES_PILOT_LANE or not isinstance(r.get('flagged'), str) or r['flagged'] < THREES_TRIM_FROM: return False, None
    g = r.get('pgap')
    v = g.get('pin_minus_dom') if isinstance(g, dict) else None
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v != v: return False, None      # None / NaN / junk: no trim
    return v <= THREES_TRIM_PTS, v


def _dom_view(BB, ln, side='under'):
    """US books (DK / FD / Caesars) at this player: (their own proportional no-vig fair for `side` at line ln averaged over the books quoting
    both ways there, n books, their main line = the two-way line quoted by the most of them, tie -> fair closest to 0.5)."""
    fair, C = [], {}
    for bk in BOOKS:
        B = BB.get(bk) or {}
        for l in two_way(B):
            o, u = B[('over', l)], B[('under', l)]
            if not (good_price(o) and good_price(u)): continue
            fo = (1 / o) / (1 / o + 1 / u); C.setdefault(l, []).append(fo)
            if l == ln: fair.append(fo if side == 'over' else 1 - fo)
    main = None
    if C:
        top = max(len(v) for v in C.values())
        main = min((l for l, v in C.items() if len(v) == top), key=lambda l: abs(sum(C[l]) / len(C[l]) - 0.5))
    return (round(sum(fair) / len(fair), 4) if fair else None), len(fair), main


def pgap_stamp(BB, P, ln, best_book, best_price, fair, books, fair_src='pinnacle', side='under'):
    """Paper-only price-gap record for one row (dict). fair = the row's fair chance of `side` (Pinnacle no-vig, or US consensus for nopin)."""
    dom_fair, dom_n, dom_main = _dom_view(BB, ln, side)
    pin_lines = two_way(P) if P else []
    pm = pin_main(P) if P else None
    pin_fair = round(fair, 4) if fair_src == 'pinnacle' else None
    return dict(v=1, fair_src=fair_src, pin_has_line=bool(pin_lines), pin_line=pm[0] if pm else None, pin_fair=pin_fair,
                pin_fair_price=round(1 / fair, 3) if pin_fair else None, line=ln,
                best_book=books.get(best_book, best_book), best_price=best_price,
                gap_pct=round(100 * (fair * best_price - 1), 2) if fair else None,
                dom_fair=dom_fair, dom_fair_n=dom_n, pin_minus_dom=round(100 * (fair - dom_fair), 2) if (pin_fair and dom_fair) else None,
                dom_main_line=dom_main, lines_differ=(None if dom_main is None or not pm else dom_main != pm[0]),
                dom_prices={books[bk]: B[(side, ln)] for bk, B in BB.items() if bk in books and (side, ln) in B}, teammates=1)


def pgap_teammates(rows):
    """Refresh pgap.teammates = rows of the same lane, game and team side (tags.homeaway) logged so far; teammates_both = across both
    underdog-B2B lanes. Re-run every pass, so the count reaches its final value by the start (mutates rows)."""
    from collections import Counter
    key = lambda r: (r.get('odds_id'), (r.get('tags') or {}).get('homeaway'))
    ln_ = lambda r: r.get('lane_origin') or r['lane']      # 12/18: a trimmed row still counts as a teammate in the lane it was flagged in
    G = [r for r in rows if r.get('lane') in PGAP_LANES and isinstance(r.get('pgap'), dict) and (r.get('tags') or {}).get('homeaway')]
    one = Counter((ln_(r),) + key(r) for r in G); both = Counter(key(r) for r in G)
    for r in G:
        r['pgap']['teammates'] = one[(ln_(r),) + key(r)]; r['pgap']['teammates_both'] = both[key(r)]


def _nopin_row(sp, d, now, seen, ctx, Q, lane, R, books, mk, player, BB, P, mb, out):
    """12/17: one no-Pinnacle paper row (appended to out). Called inside try/except: any failure skips this row only."""
    if two_way(P): return           # Pinnacle prices this player: not this lane
    um = us_main(BB)
    if not um: return
    ln, fu, nb = um; key = f"p17:{lane}:{d.get('id')}|{mk}|{player}|under"
    if key in seen: return
    best = max(((bk, B[('under', ln)]) for bk, B in BB.items() if bk in books and ('under', ln) in B), key=lambda x: x[1], default=None)
    if not best or not best[1] >= 1.2: return
    tags = player_tags(sp, Q, player, ctx)
    if R.get('need_team') and not tags.get('homeaway'): return
    if R.get('when') and not R['when'](tags, ln): return
    out.append(dict(key=key, lane=lane, lane_n=R['n'], tier='paper', live=False, paper_only=True, reference_only=False, no_pinnacle=True,
                    sport=sp, odds_id=d.get('id'), game=f"{d.get('away_team')} @ {d.get('home_team')}", start=d.get('commence_time'),
                    market=mk, player=player, line=ln, side='under', book=books[best[0]], price=best[1], fair=round(fu, 4), fair_src='us_consensus',
                    cons_books=nb, ev=round(100 * (fu * best[1] - 1), 1), pin_over=None, pin_under=None, pin_ts=None, pin_age_min=None,
                    book_ts=BB[best[0]].get('ts'), minutes_before=mb, flagged=iso(now), tags=dict(tags, line=ln, price_bucket=price_bucket(best[1])),
                    book_prices={books[bk]: B[('under', ln)] for bk, B in BB.items() if bk in books and ('under', ln) in B},
                    looks=[dict(t=iso(now), mb=mb, fair=round(fu, 4), price=best[1], book=books[best[0]])]))
    if lane in PGAP_LANES:
        try: out[-1]['pgap'] = pgap_stamp(BB, P, ln, best[0], best[1], fu, books, fair_src='us_consensus')
        except Exception as ex: out[-1]['pgap_err'] = repr(ex)[:200]      # paper log only: never blocks the row
    seen.add(key)


def flag(sp, d, now, seen, ctx):
    """New paper rows for one event's odds response d (pure; ctx carries the game context). seen = keys already logged."""
    out = []
    if not d: return out
    Q = quotes(d, warn=True); st = ts(d['commence_time']); mb = round((st - now).total_seconds() / 60, 1)
    for lane, R in LANES.items():
        if R['sport'] != sp or not (R.get('win', WIN)[0] <= mb <= R.get('win', WIN)[1]): continue
        books = R.get('books', BOOKS)
        for (mk, player), BB in sorted(Q.items(), key=lambda x: (x[0][0], str(x[0][1]))):
            if mk != R['market']: continue
            P = BB.get('pinnacle') or {}
            if P.get('bad') and R['mode'] in ('main', 'nopin'): continue      # review r1: a bad Pinnacle quote can't shift the main line or fake 'no Pinnacle'
            if R['mode'] == 'nopin':          # 12/17: only players Pinnacle does NOT price
                try: _nopin_row(sp, d, now, seen, ctx, Q, lane, R, books, mk, player, BB, P, mb, out)
                except Exception as ex: print(f'[props_paper_1217] nopin row skipped ({player}): {ex!r}')      # paper lane: never stops the pass
                continue
            main = pin_main(P)
            if not main: continue
            lines = two_way(P) if R['mode'] == 'gap' else [main[0]]
            tags = None
            for ln in lines:
                fo = (1 / P[('over', ln)]) / (1 / P[('over', ln)] + 1 / P[('under', ln)])
                for side in R['sides']:
                    key = f"p17:{lane}:{d.get('id')}|{mk}|{player}|{side}"
                    if key in seen: continue
                    f = fo if side == 'over' else 1 - fo
                    best = max(((bk, B[(side, ln)]) for bk, B in BB.items() if bk in books and (side, ln) in B), key=lambda x: x[1], default=None)
                    if not best: continue
                    ev = f * best[1] - 1; pin_age = age_min(P.get('ts'), now)
                    if R['mode'] == 'gap' and (ev < 0.02 or pin_age is None or pin_age > PIN_MAX_AGE_MIN): continue
                    if R.get('bettable') and (pin_age is None or pin_age > PIN_MAX_AGE_MIN or bettable_why(BB, side, ln, best[1], f)): continue   # 12/19 split-hunt pools
                    if tags is None: tags = player_tags(sp, Q, player, ctx)
                    if R.get('need_team') and not tags.get('homeaway'): continue      # team unknown: cannot apply the filter (counted)
                    if R.get('when') and not R['when'](tags, ln): continue
                    tg = dict(tags, line=ln, price_bucket=price_bucket(best[1]))
                    row = dict(key=key, lane=lane, lane_n=R['n'], tier='paper', live=False, paper_only=True, reference_only=bool(R.get('reference_only')),
                               sport=sp, odds_id=d.get('id'), game=f"{d.get('away_team')} @ {d.get('home_team')}", start=d.get('commence_time'),
                               market=mk, player=player, line=ln, side=side, book=books[best[0]], price=best[1], fair=round(f, 4),
                               ev=round(100 * ev, 1), pin_over=P[('over', ln)], pin_under=P[('under', ln)], pin_ts=P.get('ts'), pin_age_min=pin_age,
                               book_ts=BB[best[0]].get('ts'), minutes_before=mb, flagged=iso(now), tags=tg,
                               book_prices={books[bk]: B[(side, ln)] for bk, B in BB.items() if bk in books and (side, ln) in B},
                               looks=[dict(t=iso(now), mb=mb, fair=round(f, 4), price=best[1], book=books[best[0]])])
                    if lane in PGAP_LANES:
                        try: row['pgap'] = pgap_stamp(BB, P, ln, best[0], best[1], f, books, side=side)
                        except Exception as ex: row['pgap_err'] = repr(ex)[:200]      # paper log only: never blocks the row
                    seen.add(key); out.append(row)
    return out


# ---- 12/17 (Sean): 0.1u live pilots (sharp/lane_tiers.PILOT_1217). Decided ONCE per row when it is flagged and stamped on the row
# (pilot_live true/false + pilot_why), so later rebuilds, log rotation elsewhere or new grades never flip an old row's call.
MIN_PRICE = 1.2        # -500 floor, same as tools/betting/props_scan.py


def _held_key(r):
    return (r.get('game'), _nm(r.get('player')), r.get('market'), r.get('side') or 'under')


SAME_GAME_H = 6       # 12/17 r2 review: two rows are the same bet when game / player / stat / side match and starts are within 6 h
                      # (a start listing that moves across an hour still matches; a rematch days later does not)


class Held:
    """Set of held bets keyed by game / player / stat / side, matched with a start-time tolerance (not an exact start hour)."""
    def __init__(self, rows=()):
        self.d = {}
        for r in rows: self.add(r)

    def add(self, r):
        self.d.setdefault(_held_key(r), []).append(str(r.get('start') or ''))

    def __contains__(self, r):
        for s0 in self.d.get(_held_key(r), ()):
            try:
                if abs((ts(s0) - ts(str(r.get('start') or ''))).total_seconds()) <= SAME_GAME_H * 3600: return True
            except Exception:
                return True          # unparseable start: treat as the same bet (fail closed: no second bet)
        return False

    def __len__(self): return sum(len(v) for v in self.d.values())


def units_1u(r):
    """Graded row's result per 1u risked (the 1u-flat record scale), else None."""
    if r.get('won') not in (0, 0.5, 1): return None
    return (r['price'] - 1) if r['won'] == 1 else -1.0 if r['won'] == 0 else 0.0


def pilot_decide(rows, new_rows, held_rows=()):
    """Stamp pilot_live / pilot_why on each new row of a PILOT_1217 lane (mutates new_rows). rows = rows already in the log (earlier
    passes, incl. their stamps and grades); held_rows = live rows of other lanes (props_paper.jsonl) so a pilot never stacks on a held bet.
    Live only when: lane in LIVE_LANES; flagged and starting from PILOT_1217_FROM; not reference-only; Pinnacle quote <= 10 min old;
    price >= 1.2; fewer than PILOT_MAX_ROWS earlier live rows in the lane; the lane's graded live rows above its stop (1u flat; lane_tiers.
    pilot_stop_units: -12.5u for the threes pilot from 12/17 ~21:30 ET, default PILOT_STOP_UNITS);
    no live row (any lane) already on the same game / player / stat / side."""
    from sharp.lane_tiers import LIVE_LANES, PILOT_1217, PILOT_MAX_ROWS, pilot_stop_units, pilot_from
    held = Held(r for r in held_rows if r.get('sport') == 'nba')
    other_live = [r for r in held_rows if r.get('sport') == 'nba']      # 12/18: for the rebounds pilot's also_live log
    prior = [r for r in rows if r.get('pilot_live') is True]
    for x in prior: held.add(x)
    for r in new_rows:
        lane = r.get('lane')
        if lane not in PILOT_1217: continue
        # 12/19 (Sean, split hunt): the rebounds pilot bets only lines all 3 US books posted at flag time; thinner rows -> paper sub-lane.
        nb = reb_books(r)
        if lane == REB_PILOT_LANE and isinstance(r.get('flagged'), str) and r['flagged'] >= _lanes_1219_from() and nb < _reb_min_books():
            from sharp.lane_tiers import REB_THIN_PAPER      # 12/19 (Sean): rebounds bets only lines all 3 US books post; thinner -> paper sub-lane
            r.update(lane=REB_THIN_PAPER, lane_origin=lane, lane_n=REB_THIN_N, tier='paper', live=False, paper_only=True, pilot_live=False,
                     pilot_why=f'paper: only {nb} of DK / FD / Caesars posted this line at flag time (the live lane needs all 3; Sean 12/19)')
            continue
        # 12/18 (Sean): trim. Pinnacle rates the under 2+ pts less likely than the US books -> never a bet; the row moves to the paper lane
        # 3 PT B2B Under Trim at the price it had (key unchanged, so it is never flagged twice). Checked before the live call: no live call is ever made on it.
        hit, pmd = trim_hit(r)
        if hit:
            from sharp.lane_tiers import THREES_TRIM_PTS
            r.update(lane=TRIM_LANE, lane_origin=lane, lane_n=TRIM_LANE_N, tier='paper', live=False, paper_only=True, pilot_live=False,
                     pilot_why=f'trim (paper): Pinnacle under {pmd:+.2f} pts vs the US books (skip at {THREES_TRIM_PTS:+g} or lower)',
                     trim=dict(pin_minus_dom=pmd, at=THREES_TRIM_PTS))
            continue
        L = [x for x in prior if x.get('lane') == lane]
        u = round(sum(units_1u(x) or 0 for x in L), 3)
        why = None
        if lane not in LIVE_LANES: why = 'lane not in LIVE_LANES'
        elif r.get('reference_only'): why = 'reference-only lane'
        elif (r.get('flagged') or '') < pilot_from(lane) or (r.get('start') or '') < pilot_from(lane): why = 'before the pilot start'
        elif r.get('pin_age_min') is None or r['pin_age_min'] > PIN_MAX_AGE_MIN: why = f"Pinnacle quote age {r.get('pin_age_min')} min (needs <= {PIN_MAX_AGE_MIN})"
        elif not good_price(r.get('price')) or not r['price'] >= MIN_PRICE: why = f"price {r.get('price')} below the -500 floor"   # 'not >=': NaN fails too
        elif len(L) >= PILOT_MAX_ROWS: why = f'pilot stopped: {len(L)} live rows (re-review at {PILOT_MAX_ROWS})'
        elif u <= pilot_stop_units(lane): why = f'pilot stopped: live rows {u:+.2f}u at 1u flat (stop at {pilot_stop_units(lane):+g}u)'
        elif r in held: why = 'already a live bet on this player / stat / side in this game'
        r['pilot_live'] = why is None
        r['pilot_why'] = why or f'live pilot row {len(L) + 1} of {PILOT_MAX_ROWS} (lane {u:+.2f}u at 1u flat so far)'
        if r['pilot_live']:
            r['tier'] = 'live'; r['paper_only'] = False
            prior.append(r); held.add(r)
    stack_stamp(prior, new_rows)
    also_live_stamp(prior + other_live, new_rows)
    return new_rows


def _team_key(r):
    return (r.get('game'), (r.get('tags') or {}).get('homeaway'))


def _same_start(a, b):
    try: return abs((ts(str(a.get('start') or '')) - ts(str(b.get('start') or ''))).total_seconds()) <= SAME_GAME_H * 3600
    except Exception: return True          # unparseable start: count it as the same game (fail small: more teammates = 0.25u)


def stack_stamp(prior, new_rows):
    """12/18 (Sean, [b2b stack size]): real-money size of each NEW live dog-B2B threes pilot row, stamped once (size_u + stack).
    Teammates = live rows of the pilot (trimmed rows are paper, so they never count) on the same team (tags.homeaway) in the same game,
    this row included; rows of this pass and earlier passes count alike. 2+ -> THREES_STACK_SIZE (0.25u), 1 -> the lane size (0.5u).
    A row with no team side counts as stacked (fail small). Earlier rows are never re-sized. Other pilot lanes get their lane size."""
    from sharp.lane_tiers import PILOT_LANE_SIZE, PILOT_SIZE, THREES_PILOT_LANE, THREES_STACK_FROM, THREES_STACK_SIZE
    for r in new_rows:
        if r.get('pilot_live') is not True: continue
        lane = r.get('lane'); base = PILOT_LANE_SIZE.get(lane, PILOT_SIZE)
        if lane != THREES_PILOT_LANE or (r.get('flagged') or '') < THREES_STACK_FROM:
            r['size_u'] = base; continue
        side = (r.get('tags') or {}).get('homeaway')
        mates = [x for x in prior if x.get('lane') == THREES_PILOT_LANE and x.get('pilot_live') is True and _team_key(x) == _team_key(r) and _same_start(x, r)]
        n = max(1, len(mates))      # r itself is in prior (appended when stamped live)
        stacked = n >= 2 or not side
        r['size_u'] = THREES_STACK_SIZE if stacked else base
        r['stack'] = dict(teammates_live=n, size_u=r['size_u'],
                          why=('team side unknown: stacked size (fail small)' if not side else
                               f'{n} live rows on this team in this game: {THREES_STACK_SIZE:g}u each from this row on (earlier rows keep their size)' if stacked else
                               f'only live row on this team in this game so far: {base:g}u'))


def also_live_stamp(live_rows, new_rows):
    """12/18 (Sean): a live rebounds pilot row on a player who also has a live row in another stat in the same game is allowed (different
    stat); log which (also_live = [lane/market, ...]). Paper only, no effect on the call."""
    for r in new_rows:
        if r.get('pilot_live') is not True or r.get('lane') != 'nba_reb_under_star_home_or_dog': continue
        o = sorted({f"{x.get('lane') or 'live props lane'}/{x.get('market')}" for x in live_rows
                    if x is not r and x.get('game') == r.get('game') and _nm(x.get('player')) == _nm(r.get('player')) and x.get('market') != r.get('market')
                    and x.get('pilot_live') is not False and _same_start(x, r)})
        if o: r['also_live'] = o


def rule_now(r):
    """12/19 (Sean, [assists record]): (ok, why) = would this row pass its pilot lane's CURRENT per-row entry checks, on the values stamped
    at flag time and ignoring when it was flagged (pilot start dates and the 100-row / stop-loss limits are status, not entry rules)?
    Checks: not reference-only; Pinnacle quote <= PIN_MAX_AGE_MIN old; price >= MIN_PRICE (-500 floor); not the 3 PT B2B Under Trim
    (dog-B2B lane: pin_minus_dom <= THREES_TRIM_PTS; no pin_minus_dom stamp = no trim, as live); not stamped as stacking on a held bet.
    Rows of non-pilot lanes return (True, None). Missing quote age fails closed."""
    from sharp.lane_tiers import PILOT_1217, THREES_PILOT_LANE, THREES_TRIM_PTS
    if r.get('lane') not in PILOT_1217: return True, None
    if r.get('reference_only'): return False, 'reference-only row'
    a = r.get('pin_age_min')
    if isinstance(a, bool) or not isinstance(a, (int, float)) or not a <= PIN_MAX_AGE_MIN: return False, f'Pinnacle quote age {a} min (needs <= {PIN_MAX_AGE_MIN})'
    if not good_price(r.get('price')) or not r['price'] >= MIN_PRICE: return False, f"price {r.get('price')} below the -500 floor"
    if r.get('lane') == THREES_PILOT_LANE:
        g = r.get('pgap'); v = g.get('pin_minus_dom') if isinstance(g, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v <= THREES_TRIM_PTS: return False, f'3 PT B2B Under Trim (Pinnacle under {v:+.2f} pts vs the US books)'
    if str(r.get('pilot_why') or '').startswith('already a live bet'): return False, 'stacked on a live bet on the same player / stat / side'
    if r.get('lane') == REB_PILOT_LANE and reb_books(r) < _reb_min_books():
        return False, f'only {reb_books(r)} of DK / FD / Caesars posted the line at flag time (needs all 3; Sean 12/19)'
    return True, None


REB_PILOT_LANE = 'nba_reb_under_star_home_or_dog'
REB_THIN_N = 12


def _lanes_1219_from():
    from sharp.lane_tiers import LANES_1219_FROM
    return LANES_1219_FROM


def _reb_min_books():
    from sharp.lane_tiers import REB_MIN_BOOKS
    return REB_MIN_BOOKS


def reb_books(r):
    """12/19: how many of DK / FD / Caesars posted the row's side at its line at flag time (book_prices, stamped at flag time)."""
    bp = r.get('book_prices')
    if not isinstance(bp, dict): return 0
    return sum(1 for k in ('DK', 'FD', 'Caesars') if good_price(bp.get(k)))


def is_live(r):
    """A row of this log is a real-money bet: stamped pilot_live at flag time and its lane is still live for that game."""
    from sharp.lane_tiers import PILOT_1217, live_at
    return r.get('pilot_live') is True and r.get('lane') in PILOT_1217 and live_at(r.get('lane'), r.get('start'))


def pilot_held_keys(path=LOG):
    """12/17 r2 (Sean): (start hour, game, player, market, side) of every row stamped pilot_live (any grade). A row of the 0.5u threes lane on
    one of these keys yields: it is not live (props_live board, bet_log), so the two lanes never both bet one player / stat / side.
    Raises on an unreadable log; callers fail CLOSED (treat every threes-lane row as blocked) rather than open."""
    # 12/17 r2 review: every row ever stamped pilot_live keeps its player / stat / side, even if its lane is later taken off the pilot list
    # 12/18 review (Sean: no stacking bets on one game): a trimmed pilot row (TRIM_LANE) also holds its key, so the 0.5u threes lane never bets
    # a player / stat / side the pilot just skipped for the Pinnacle-vs-US gap. Backtest: 0 of 271 trimmed rows also met that lane's bar.
    return Held(r for r in load(path) if r.get('pilot_live') is True or r.get('lane') == TRIM_LANE)


def threes_blocked(r, keys):
    """True when a threes-lane row (props_paper.jsonl) shares a key with a live pilot row."""
    return dict(r, side=r.get('side') or 'under') in keys


def row_size_u(r, lane_size):
    """12/18: the row's stamped real-money size (stack_stamp) when it is a sane number no bigger than the lane size, else the lane size."""
    from sharp.lane_tiers import THREES_STACK_SIZE
    def ok(v): return isinstance(v, (int, float)) and not isinstance(v, bool) and 0 < v <= lane_size
    su = r.get('size_u')
    if ok(su): return su
    st = (r.get('stack') or {}).get('size_u') if isinstance(r.get('stack'), dict) else None
    if ok(st): return st  # review 12/18: junk size_u falls back to the stack record, not the lane's 0.5u
    if r.get('lane') == 'nba_threes_under_dog_b2b' and isinstance(r.get('stack'), dict): return min(THREES_STACK_SIZE, lane_size)
    return lane_size


def board_rows(now, path=LOG):
    """Open live pilot rows for data/state/props_live.json (the auto-bettor's board), each with live true and size_u from the lane."""
    from sharp.lane_tiers import prop_size_u
    out = []
    for r in load(path):
        try: open_ = r.get('won') is None and ts(r['start']) > now - dt.timedelta(hours=4)
        except Exception: open_ = False
        if open_ and is_live(r): out.append(dict(r, tier='live', live=True, size_u=row_size_u(r, prop_size_u(r['lane']))))
    return out


def look(rows, d, now):
    """Append this pass's Pinnacle fair + best price to open rows of this game; the latest look is the close (mutates rows)."""
    if not d: return
    Q = quotes(d); mb = round((ts(d['commence_time']) - now).total_seconds() / 60, 1)
    for r in rows:
        if r.get('odds_id') != d.get('id') or mb <= 0: continue
        if r['looks'] and r['looks'][-1]['t'] == iso(now): continue
        BB = Q.get((r['market'], r['player'])) or {}; P = BB.get('pinnacle') or {}
        lk = dict(t=iso(now), mb=mb)
        if ('over', r['line']) in P and ('under', r['line']) in P:
            fo = (1 / P[('over', r['line'])]) / (1 / P[('over', r['line'])] + 1 / P[('under', r['line'])])
            lk['fair'] = round(fo if r['side'] == 'over' else 1 - fo, 4)
        books = LANES.get(r['lane'], {}).get('books', BOOKS)
        best = max(((bk, B[(r['side'], r['line'])]) for bk, B in BB.items() if bk in books and (r['side'], r['line']) in B), key=lambda x: x[1], default=None)
        if best: lk.update(price=best[1], book=books[best[0]])
        r['looks'].append(lk)
        if lk.get('fair') is not None:
            r['close_fair'] = lk['fair']; r['close_mb'] = mb
            r['clv'] = round(100 * (lk['fair'] - 1 / r['price']), 2); r['beat_fair'] = round(100 * (lk['fair'] - r['fair']), 2)


def grade(r, box_player, stat):
    if box_player is None: r['won'] = 'void'; r['units'] = 0.0; return
    v = stat(r['sport'], r['market'], box_player)
    if v is None: return
    won = 0.5 if v == r['line'] else 1 if (v < r['line']) == (r['side'] == 'under') else 0
    r.pop('grade_note', None); r['won'] = won; r['actual'] = v; r['units'] = round(STAKE * ((r['price'] - 1) if won == 1 else -1 if won == 0 else 0), 3)


def record(rows):
    """Per-lane paper record and closing value (what a read uses). ROI on stakes; clv in points of probability."""
    out = {}
    from sharp.lane_tiers import REB_THIN_PAPER
    for lane in list(LANES) + [TRIM_LANE, REB_THIN_PAPER]:
        R = LANES.get(lane) or dict(n=TRIM_LANE_N if lane == TRIM_LANE else REB_THIN_N)
        L = [r for r in rows if r.get('lane') == lane]; g = [r for r in L if r.get('won') in (0, 0.5, 1)]
        c = [r['clv'] for r in L if r.get('clv') is not None]; u = round(sum(r['units'] for r in g), 3)
        out[lane] = dict(n=R['n'], rows=len(L), graded=len(g), won=sum(r['won'] == 1 for r in g), lost=sum(r['won'] == 0 for r in g),
                         units=u, roi=round(100 * u / (STAKE * len(g)), 1) if g else None, clv_n=len(c), clv_avg=round(sum(c) / len(c), 2) if c else None,
                         reference_only=bool(R.get('reference_only')), last_flag=max((r['flagged'] for r in L), default=None))
        if lane == TRIM_LANE and g:      # 12/18: the trim lane's 1u-flat record (same scale as the pilot's)
            out[lane]['units_1u'] = round(sum(units_1u(r) for r in g), 2)
        lv = [r for r in L if r.get('pilot_live') is True]
        if lv:      # 12/17 pilot: live rows only, 1u-flat units
            lg = [units_1u(r) for r in lv if units_1u(r) is not None]
            out[lane]['pilot'] = dict(live_rows=len(lv), graded=len(lg), units_1u=round(sum(lg), 2),
                                      stopped=any(str(r.get('pilot_why') or '').startswith('pilot stopped') for r in L))
        if lane == 'nba_threes_under_dog_b2b':      # 12/19 paper tag: travelled 1,000+ miles since last night (track, don't cut)
            for v in (True, False):
                T = [r for r in L if (r.get('tags') or {}).get('travel_1000') is v]; tg = [units_1u(r) for r in T if units_1u(r) is not None]
                out[lane][f'tag_travel_1000_{str(v).lower()}'] = dict(rows=len(T), graded=len(tg), units_1u=round(sum(tg), 2))
    return out


# ---- game context (schedule, rosters, Pinnacle game lines) ----
def _sched(sp, root=ROOT):
    try: return json.load(open(os.path.join(root, 'data', sp, 'schedule.json')))
    except Exception: return {}


def sched_game(S, home, away, start, sp='nba'):
    """The schedule entry for this game (team names match, start within 90 minutes) or None"""
    best = None
    for k, e in S.items():
        try: dd = abs((ts(e['start']) - start).total_seconds())
        except Exception: continue
        if dd > 5400: continue
        ht, at = (e.get('home_team') or {}), (e.get('away_team') or {})
        if team_nm(ht.get('displayName'), sp) == team_nm(home, sp) and team_nm(at.get('displayName'), sp) == team_nm(away, sp) and (best is None or dd < best[0]): best = (dd, e)
    return best[1] if best else None


def played_day_before(S, team_id, start):
    """True when the team has a game whose local day (start minus 10 h) is the day before this game's local day."""
    day = (start - dt.timedelta(hours=10)).date() - dt.timedelta(days=1)
    for e in S.values():
        ids = {str((e.get('home_team') or {}).get('id')), str((e.get('away_team') or {}).get('id'))}
        if str(team_id) not in ids: continue
        try:
            if (ts(e['start']) - dt.timedelta(hours=10)).date() == day: return True
        except Exception: continue
    return False


def _cache_path(): return os.path.join(tempfile.gettempdir(), f'props_paper_1217_rosters_{dt.date.today().isoformat()}.json')


def roster(get, sp, team_id, cache):
    k = f'{sp}:{team_id}'
    if k not in cache:
        d = get(f"https://site.api.espn.com/apis/site/v2/sports/{SPORTS[sp][1]}/teams/{team_id}/roster") or {}
        A = d.get('athletes') or []
        if A and isinstance(A[0], dict) and 'items' in A[0]: A = [x for g in A for x in g.get('items') or []]
        cache[k] = sorted({_nm(a.get('displayName') or a.get('fullName')) for a in A if isinstance(a, dict)} - {''})
        try: json.dump(cache, open(_cache_path(), 'w'))
        except Exception: pass
    return set(cache[k])


def game_lines(get, api, key, sk):
    """Pinnacle h2h + totals for every event of a sport (one call): odds_id -> {'favorite': 'home'|'away'|None, 'total': x}"""
    out = {}
    for e in get(f"{api}/sports/{sk}/odds?apiKey={key}&bookmakers=pinnacle&markets=h2h,totals&oddsFormat=decimal") or []:
        g = {}
        for b in e.get('bookmakers') or []:
            for m in b.get('markets') or []:
                if m['key'] == 'h2h':
                    p = {o['name']: o['price'] for o in m.get('outcomes') or []}
                    h, a = p.get(e.get('home_team')), p.get(e.get('away_team'))
                    if readable_price(h) and readable_price(a) and h != a: g['favorite'] = 'home' if h < a else 'away'   # r2: unreadable game price -> no favorite, so no fav/dog tag (pilot can't fire)
                if m['key'] == 'totals':
                    pts = [o.get('point') for o in m.get('outcomes') or [] if o.get('point') is not None]
                    if pts: g['total'] = pts[0]
        out[e.get('id')] = g
    return out


# ---- 12/19 (Sean, split hunt) game context for the new paper lanes / tags. Arena coordinates = the hunt's table (ESPN abbreviations).
TRAVEL_MILES = 1000
ARENA = {'ATL': (33.757, -84.396), 'BKN': (40.683, -73.975), 'BOS': (42.366, -71.062), 'CHA': (35.225, -80.839), 'CHI': (41.881, -87.674),
         'CLE': (41.497, -81.688), 'DAL': (32.790, -96.810), 'DEN': (39.749, -105.008), 'DET': (42.341, -83.055), 'GS': (37.768, -122.388),
         'HOU': (29.751, -95.362), 'IND': (39.764, -86.156), 'LAC': (33.945, -118.343), 'LAL': (34.043, -118.267), 'MEM': (35.138, -90.051),
         'MIA': (25.781, -80.188), 'MIL': (43.045, -87.917), 'MIN': (44.979, -93.276), 'NO': (29.949, -90.082), 'NY': (40.751, -73.993),
         'OKC': (35.463, -97.515), 'ORL': (28.539, -81.384), 'PHI': (39.901, -75.172), 'PHX': (33.446, -112.071), 'POR': (45.532, -122.667),
         'SA': (29.427, -98.438), 'SAC': (38.580, -121.500), 'TOR': (43.643, -79.379), 'UTAH': (40.768, -111.901), 'WSH': (38.898, -77.021)}


def miles_between(a, b):
    """Great-circle miles between two NBA arenas (ESPN abbreviations), or None."""
    if a not in ARENA or b not in ARENA: return None
    (la1, lo1), (la2, lo2) = ARENA[a], ARENA[b]
    p1, p2 = math.radians(la1), math.radians(la2); dl = math.radians(lo2 - lo1); dp = p2 - p1
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(3958.8 * 2 * math.asin(math.sqrt(h)))


def prev_day_game(S, team_id, start):
    """The team's game on the day before (same day rule as played_day_before), or None."""
    day = (start - dt.timedelta(hours=10)).date() - dt.timedelta(days=1)
    for e in S.values():
        if str(team_id) not in {str((e.get('home_team') or {}).get('id')), str((e.get('away_team') or {}).get('id'))}: continue
        try:
            if (ts(e['start']) - dt.timedelta(hours=10)).date() == day: return e
        except Exception: continue
    return None


def went_ot(e):
    """True when an NBA game had 5+ periods in ESPN's line score, False for exactly 4, None when unreadable."""
    ls = (e or {}).get('linescores') or {}
    n = [len(v) for v in (ls.get('home'), ls.get('away')) if isinstance(v, list)]
    if not n or max(n) < 4: return None
    return max(n) > 4


def season_type(get, sp, g, cache):
    """ESPN season type of a scheduled game (2 regular, 3 postseason, 5 play-in, ...) from the ESPN scoreboard, only from April to July
    (no call the rest of the season: returns 2). None when unreadable."""
    try: st = ts(g['start'])
    except Exception: return None
    if (st - dt.timedelta(hours=5)).month not in (4, 5, 6, 7): return 2
    k = f"stype:{sp}:{g.get('event_id')}"
    if k in cache: return cache[k]
    for day in sorted({(st - dt.timedelta(hours=h)).strftime('%Y%m%d') for h in (5, 10)}):
        for e in (get(f"https://site.api.espn.com/apis/site/v2/sports/{SPORTS[sp][1]}/scoreboard?dates={day}") or {}).get('events') or []:
            if str(e.get('id')) == str(g.get('event_id')):
                v = (e.get('season') or {}).get('type')
                if isinstance(v, int): cache[k] = v; return v
    return None


def context(get, sp, e, start, lines_, cache, root=ROOT):
    S = _sched(sp, root); g = sched_game(S, e['home_team'], e['away_team'], start, sp); ctx = dict(lines_.get(e['id']) or {})
    if g:
        hid, aid = (g.get('home_team') or {}).get('id'), (g.get('away_team') or {}).get('id')
        ctx['b2b'] = dict(home=played_day_before(S, hid, start), away=played_day_before(S, aid, start))
        ctx['abbr'] = dict(home=g.get('home'), away=g.get('away'))
        if sp == 'nba':      # 12/19 (Sean, split hunt): overtime last night, miles since last night, playoffs
            try:
                OT, MI = {}, {}
                for s_, tid in (('home', hid), ('away', aid)):
                    pg = prev_day_game(S, tid, start) if tid else None
                    if pg: OT[s_] = went_ot(pg); MI[s_] = miles_between(pg.get('home'), g.get('home'))
                ctx['ot_last'] = OT; ctx['miles'] = MI
            except Exception as ex: print(f'[props_paper_1217] OT / travel context skipped: {ex!r}')
            try:
                sty = season_type(get, sp, g, cache)
                ctx['postseason'] = None if sty is None else sty == 3
            except Exception as ex: print(f'[props_paper_1217] season type skipped: {ex!r}')
        R = {}
        def team_of(player):
            if not R:
                R['home'] = roster(get, sp, hid, cache) if hid else set(); R['away'] = roster(get, sp, aid, cache) if aid else set()
            n = _nm(player); inh, ina = n in R['home'], n in R['away']
            return 'home' if inh and not ina else 'away' if ina and not inh else None
        ctx['team_of'] = team_of
    return ctx


# 12/19 (Sean, split hunt D4 on the threes gap lane): 'opponent allows a lot' = the opponent's games this season (before today, 5+ of them)
# averaged 13.5+ threes made by THEIR opponents; 13.5 = the top-tercile cut on the hunt's training rows (156 rows: cuts 12.79 / 13.5).
# Source: data/boxscores/nba.jsonl.gz (ESPN boxes, updated daily by props_archive.yml), the hunt's own box data. Paper tag only.
OPP_ALLOWS_LOT = 13.5
BOX_NBA = os.path.join(ROOT, 'data', 'boxscores', 'nba.jsonl.gz')
_BOX = {}


def _season(day): return day.year if day.month >= 7 else day.year - 1


def _box_games(path=BOX_NBA):
    """[(ET day, home, away, {team: threes made})] from the box file, this process's copy (loaded once)."""
    if path in _BOX: return _BOX[path]
    import gzip
    G = []
    with gzip.open(path, 'rt') as f:
        for l in f:
            try: b = json.loads(l)
            except Exception: continue
            if b.get('home') not in ARENA or b.get('away') not in ARENA: continue
            T = {b['home']: 0, b['away']: 0}
            for v in (b.get('players') or {}).values():
                if v.get('team') in T:
                    try: T[v['team']] += int(str(v.get('threePointFieldGoalsMade-threePointFieldGoalsAttempted') or '0-0').split('-')[0])
                    except Exception: pass
            try: day = (ts(b['start']) - dt.timedelta(hours=5)).date()
            except Exception: continue
            G.append((day, b['home'], b['away'], T))
    _BOX[path] = G
    return G


def opp_threes_allowed(opp, start, path=BOX_NBA):
    """Average threes made AGAINST team `opp` in its games this season before the game day (ET), or None with fewer than 5 games."""
    if not opp: return None
    day = (ts(start) - dt.timedelta(hours=5)).date(); se = _season(day)
    v = [T[a if h == opp else h] for d_, h, a, T in _box_games(path) if opp in (h, a) and d_ < day and _season(d_) == se]
    return sum(v) / len(v) if len(v) >= 5 else None


def tag_live_threes(live_rows, tagged, d, now, ctx):
    """2. Tags for the live threes lane's rows of this game (no bets). Returns new tag entries."""
    out = []
    if not d: return out
    Q = quotes(d)
    for r in live_rows:
        if r.get('odds_id') != d.get('id') or r.get('market') != 'player_threes' or r['key'] in tagged: continue
        t = player_tags('nba', Q, r['player'], ctx)
        try:      # 12/19 (Sean, split hunt) paper tag: the opponent allows a lot of threes (13.5+ a game this season, 5+ games)
            side = t.get('homeaway'); opp = {'home': 'away', 'away': 'home'}.get(side)
            oa = opp_threes_allowed(((ctx.get('abbr') or {}).get(opp)), r.get('start')) if opp else None
            if oa is not None: t['opp_threes_allowed'] = round(oa, 2); t['opp_allows_lot'] = oa >= OPP_ALLOWS_LOT
        except Exception as ex: print(f'[props_paper_1217] opp-allows tag skipped: {ex!r}')
        out.append(dict(key=r['key'], lane=TAG_LANE, live_lane='nba_threes_under_gap', t=iso(now), player=r['player'], start=r.get('start'),
                        tags=dict(t, line=r.get('line'), price_bucket=price_bucket(r['price']) if r.get('price') else None)))
        tagged.add(r['key'])
    return out


def espn_lookup(get, sp, home, away, start):
    """ESPN event id from the ESPN scoreboard (teams match, start within 90 minutes): the fallback when data/<sport>/schedule.json has no
    entry (MLB has no schedule file yet)."""
    best = None
    for day in sorted({(start + dt.timedelta(hours=h)).strftime('%Y%m%d') for h in (-10, 0)}):
        for e in (get(f"https://site.api.espn.com/apis/site/v2/sports/{SPORTS[sp][1]}/scoreboard?dates={day}") or {}).get('events') or []:
            try: dd = abs((ts(e['date']) - start).total_seconds())
            except Exception: continue
            c = {x.get('homeAway'): team_nm((x.get('team') or {}).get('displayName'), sp) for x in ((e.get('competitions') or [{}])[0].get('competitors') or [])}
            if dd <= 5400 and c.get('home') == team_nm(home, sp) and c.get('away') == team_nm(away, sp) and (best is None or dd < best[0]): best = (dd, e['id'])
    return best[1] if best else None


def load(path):
    rows = []
    if os.path.exists(path):
        for l in open(path):
            try: rows.append(json.loads(l))
            except Exception: pass
    return rows


def run(key, get, api, now, espn_event, path=LOG, tags_path=TAGS, live_path=LIVE_LOG, root=ROOT):
    """One pass from props_live.main() after the board is written: flag, look, tag, grade, write. Returns (new, record)."""
    from sharp.props_test import stat, nm, summary_same_game
    rows = load(path); seen = {r['key'] for r in rows}; new = 0
    tag_rows = load(tags_path); tagged = {t['key'] for t in tag_rows}; new_tags = []
    try: cache = json.load(open(_cache_path()))
    except Exception: cache = {}
    if key:
        all_live = load(live_path)
        live_rows = [r for r in all_live if r.get('won') is None]
        for sp, (sk, _) in SPORTS.items():
            evs = [e for e in (get(f"{api}/sports/{sk}/events?apiKey={key}") or []) if 0.15 < (ts(e['commence_time']) - now).total_seconds() / 3600 <= 1.0]
            if not evs: continue
            lines_ = game_lines(get, api, key, sk)
            for e in evs:
                st = ts(e['commence_time'])
                d = get(f"{api}/sports/{sk}/events/{e['id']}/odds?apiKey={key}&markets={','.join(markets_for(sp))}"
                        f"&bookmakers=pinnacle,{','.join(books_for(sp))}&oddsFormat=decimal")
                if not d: continue
                look([r for r in rows if r.get('won') is None], d, now)
                # 12/23 (Sean): edge recheck of this game's open pilot-lane rows (placed or not) on this pass's odds (sharp/props_recheck.py)
                try:
                    from sharp import props_recheck as _RC
                    _RC.recheck_1217(rows, d, now)
                except Exception as ex: print(f'[props_paper_1217] edge recheck failed (last verdicts kept): {ex!r}')
                ctx = context(get, sp, e, st, lines_, cache, root)
                nr = flag(sp, d, now, seen, ctx)
                pilot_decide(rows, nr, all_live)      # 12/17: stamp the 0.1u pilots' live / paper call once
                try:
                    from sharp import props_recheck as _RC
                    for r in nr: _RC.stamp_flag(r, now)      # 12/23: the flag is the row's first edge verdict
                except Exception as ex: print(f'[props_paper_1217] flag verdict stamp failed (rows not placeable): {ex!r}')
                eid = None
                if nr:
                    g_ = sched_game(_sched(sp, root), e['home_team'], e['away_team'], st, sp)
                    eid = (g_ or {}).get('event_id')
                    if not eid:
                        try: eid = espn_event(sp, e['home_team'], e['away_team'], st)
                        except Exception: eid = None
                    if not eid: eid = espn_lookup(get, sp, e['home_team'], e['away_team'], st)
                for r in nr: r['espn'] = eid
                rows += nr; new += len(nr)
                try: pgap_teammates(rows)          # 12/17 price-gap paper log (no money)
                except Exception as ex: print(f'[props_paper_1217] pgap teammates skipped: {ex!r}')
                if sp == 'nba': new_tags += tag_live_threes(live_rows, tagged, d, now, ctx)
    import sharp.player_match as PM      # 12/24: player by athlete id, team and game; no clear player = ungraded
    box = {}; fix_ = PM.fixes()
    for r in rows:
        if not PM.needs_grade(r, now, fix_) or not r.get('espn') or ts(r['start']) > now - dt.timedelta(hours=3.5): continue
        k = (r['sport'], r['espn'])
        if k not in box:
            d = get(f"https://site.api.espn.com/apis/site/v2/sports/{SPORTS[r['sport']][1]}/summary?event={r['espn']}")
            done_ = ((((d or {}).get('header') or {}).get('competitions') or [{}])[0].get('status') or {}).get('type', {}).get('completed')
            if not done_: box[k] = None; continue
            if not summary_same_game(d, r['start']): box[k] = 'WRONG'
            else: box[k] = PM.GameBox(d, r['sport'], get, now, fix_)
        if box[k] == 'WRONG': r['grade_note'] = 'ESPN event date missing or not this game (left ungraded)'; continue
        if box[k] is None: continue
        st_, p = box[k].look(r)
        if st_ not in ('hold', 'wait'): grade(r, p, stat)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        for r in rows: f.write(json.dumps(r) + '\n')
    if new_tags:
        with open(tags_path, 'a') as f:
            for t in new_tags: f.write(json.dumps(t) + '\n')
    rec = record(rows)
    print(f'[props_paper_1217] {new} new paper rows, {len(new_tags)} threes tags; ' +
          '; '.join(f"{k} {v['rows']} rows {v['won']}-{v['lost']} {v['units']:+}u" for k, v in rec.items() if v['rows']))
    return new, rec

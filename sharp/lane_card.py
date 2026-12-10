#!/usr/bin/env python3
"""Lane record cards (12/9, Sean's Dec 8 X-feed takeaways #5 and #7 via Kirk; "implement the takeaways" Dec 9). Reader-facing only:
nothing here changes a tier, a cap, a size or what gets bet.

For every live lane (sharp/lane_tiers.py LIVE_LANES) this writes data/state/lane_cards.json with:
  1. Record card: every graded fire of the lane, flat 1 unit at the price we logged (favorites to win 1u, even or plus money risking 1u,
     the bet tracker's 11/14 grading rule): record, units, ROI, win %, max drawdown and the running-units line. The span from the lane's
     promotion date (PROMO_FROM below; the last 8 weeks when a lane has none on file) is marked out of sample.
  2. Calibration: implied probability at the price we got vs the actual hit rate, by 5-point bucket, n per bucket. Buckets under n 30 are
     greyed and not called.
  3. Frozen-tag split (all live lanes together): results split ONLY by tags fixed before the start: tier (the row's call, set by start-time
     policy), number of sources agreeing (the lane plus other fires on the same side flagged before the start plus sharp accounts on the
     same side before the start) and share of pre-start sharp money on our side. Each row: record, units, ROI at our price, CLV beside it,
     and when the tag locked. A per-day pick file with its sha256 (data/state/picks/) lets anyone check nothing was re-tagged later.
  4. Source vs market: Polymarket sharp-account flags (the outside source we tail) by how far the sharp's price sat from the fair price
     at the flag (under 5, 5-10, 10-15, 15+ points).
  5. z beside ROI: z = (units won - expected units at our prices) / sd of units at those prices, where "expected" assumes each bet wins at
     exactly the implied probability of the price we got (so expected units are 0); pushes carry no variance and are left out.
  6. Simple baseline (out-of-sample span only): every comparable bet in the same sport, market and side, with no lane filter, priced at one
     common source (best FanDuel / DraftKings / Caesars price at the last Odds API snapshot before the start, the book's own line), graded
     on ESPN finals. The lane's own out-of-sample bets are re-priced at that same source, so the two rows compare like with like. A lane
     whose bets do not beat the baseline ROI at the common source is flagged "no edge over baseline" (display only).
Usage: python3 sharp/lane_card.py [ROOT] [NOW_ISO]"""
import os, sys, json, gzip, glob, math, hashlib, re, collections, datetime as dt, zoneinfo
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT_DEFAULT = os.path.abspath(os.path.join(HERE, '..'))
sys.path.insert(0, ROOT_DEFAULT)
from sharp import lane_tiers as LT
from sharp import bet_log as BLM

ET = zoneinfo.ZoneInfo('America/New_York')
OOS_FALLBACK_DAYS = 56          # "the last 8 weeks if none"
MIN_CALL = 30                   # buckets / splits under this n are greyed, not called
BUCKET = 5                      # calibration bucket width in implied-probability points
# Promotion date per lane = the start of its out-of-sample span: the latest date the lane became real money, from the constants that made it
# so. A lane with no promotion date on file uses the last 8 weeks.
PROMO_FROM = {lane: (LT.LANE_RESET_FROM, 'promoted 12/9 (lane reset), live for games from 12/10') for lane in LT.PROMOTED}
PROMO_FROM.update({lane: (BLM.TIER_1125_FROM, 'real money again from the 11/25 re-score (TIER_1125)') for lane in BLM.TIER_1125_RULES})
PROMO_FROM.update({lane: (BLM.PROMOTED_FROM[lane], 'promoted paper to tier C 11/14') for lane in ('xch_homedog_fade',)})
PROMO_FROM.update({'sharp A soccer': (BLM.SOCCER_SHARP_LIVE_FROM, 'soccer sharp flags live from 11/21'),
                   'sharp B soccer': (BLM.SOCCER_SHARP_LIVE_FROM, 'soccer sharp flags live from 11/21'),
                   'sharp B nba': (BLM.NBA_SHARP_B_LIVE_FROM, 'NBA grade B sharp flags live from 11/24')})
US_BOOKS = ('fanduel', 'draftkings', 'williamhill_us')
BASE_SPORTS = ('nhl', 'nba', 'nfl', 'cfb', 'cbb')
BASE_MARKETS = ('ml', 'spread', 'total')
PICK_FIELDS = ('id', 'lane', 'cat', 'rule', 'sport', 'event_id', 'game', 'start', 'market', 'side', 'line', 'flagged', 'venue', 'price',
               'tag_tier', 'tag_sources', 'tag_share')


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
def iso(d): return d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def et_day(s): return ts(s).astimezone(ET).strftime('%Y-%m-%d')
def nst(s): return iso(ts(s)) if s else ''          # bet_log mixes '...T16:00Z' and '...T16:00:00Z'; compare on one form
def r2(x, d=2): return None if x is None else round(x, d)


def side_of(b):
    if b.get('side'): return b['side']
    pos = b.get('position') or ''
    return pos.split('|')[2] if pos.count('|') == 2 else None


def lane(b): return b.get('lane') or LT.lane_of(b)


def flat(p, won):
    """Flat 1 unit at implied probability p (the price we got): favorite to win 1u, even or plus money risking 1u.
    -> (units, risked, variance of units if the bet wins at exactly p)."""
    if p > 0.5:
        risk = p / (1 - p); var = p / (1 - p)
        u = 1.0 if won == 1 else -risk if won == 0 else 0.0
    else:
        risk = 1.0; var = (1 - p) / p
        u = (1 - p) / p if won == 1 else -1.0 if won == 0 else 0.0
    return u, risk, (var if won in (0, 1) else 0.0)


def graded(b):
    p = b.get('price')
    return b.get('won') in (0, 1, 0.5) and b.get('counted') is not False and not b.get('excluded') and isinstance(p, (int, float)) and 0 < p < 1


def order_key(b): return (nst(b['start']), nst(b.get('flagged')), b['id'])


def summ(L):
    """Record, units, ROI, win %, z, CLV for a list of graded rows (flat 1u at our price)."""
    w = sum(1 for b in L if b['won'] == 1); l = sum(1 for b in L if b['won'] == 0); p = sum(1 for b in L if b['won'] == 0.5)
    U = R = V = 0.0
    for b in L:
        u, r, v = flat(b['price'], b['won']); U += u; R += r; V += v
    cl = [b['clv_nv'] for b in L if isinstance(b.get('clv_nv'), (int, float))]
    return dict(n=len(L), w=w, l=l, p=p, units=r2(U, 4), risked=r2(R, 4), roi=r2(100 * U / R, 2) if R else None,
                win_pct=r2(100 * w / (w + l), 2) if w + l else None, z=r2(U / math.sqrt(V), 3) if V > 0 else None,
                clv=r2(sum(cl) / len(cl), 3) if cl else None, clv_n=len(cl))


def running(L):
    """Running units (in start order) and the max drawdown from the running peak (the peak starts at 0)."""
    cum = peak = 0.0; dd = 0.0; pts = []
    for b in sorted(L, key=order_key):
        cum += flat(b['price'], b['won'])[0]; peak = max(peak, cum); dd = max(dd, peak - cum)
        pts.append([b['start'][:16], r2(cum, 4)])
    return pts, r2(dd, 4)


ROLL = 50                       # rolling ROI window, bets
DECILES = 10
FACTOR_MIN = 100                # edge-decile check only for lanes with at least this many graded bets carrying an edge
BOOT = 2000; BOOT_SEED = 1210


def drawdown(L):
    """Underwater series (units below the running peak, peak starts at 0), max and open drawdown, bets since the last peak."""
    cum = peak = 0.0; dd = []; since = 0
    for b in sorted(L, key=order_key):
        cum += flat(b['price'], b['won'])[0]
        if cum >= peak: peak = cum; since = 0
        else: since += 1
        dd.append(r2(peak - cum, 4))
    return dict(series=dd, max=r2(max(dd), 4) if dd else 0.0, open=dd[-1] if dd else 0.0, bets_since_peak=since)


def rolling_roi(L, w=ROLL):
    """ROI over the last w bets, one point per bet from bet w on (start order)."""
    G = [flat(b['price'], b['won'])[:2] for b in sorted(L, key=order_key)]; out = []
    for i in range(w - 1, len(G)):
        u = sum(x[0] for x in G[i - w + 1:i + 1]); r = sum(x[1] for x in G[i - w + 1:i + 1])
        out.append(r2(100 * u / r, 2))
    return out


def monthly(L):
    by = collections.defaultdict(list)
    for b in L: by[ts(b['start']).astimezone(ET).strftime('%Y-%m')].append(b)
    out = []
    for m in sorted(by):
        s = summ(by[m]); out.append(dict(month=m, n=s['n'], w=s['w'], l=s['l'], p=s['p'], units=s['units'], roi=s['roi']))
    return out


def edge_of(b):
    """Edge at the flag in probability points: fair at the flag minus the implied probability of the price we got."""
    f = b.get('fair_at_flag')
    return 100 * (f - b['price']) if isinstance(f, (int, float)) and 0 < f < 1 else None


def spearman(x, y):
    def rk(v):
        o = sorted(range(len(v)), key=lambda i: v[i]); r = [0.0] * len(v); i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]: j += 1
            for k in range(i, j + 1): r[o[k]] = (i + j) / 2 + 1
            i = j + 1
        return r
    a, b = rk(x), rk(y); n = len(a); ma, mb = sum(a) / n, sum(b) / n
    sa = math.sqrt(sum((v - ma) ** 2 for v in a)); sb = math.sqrt(sum((v - mb) ** 2 for v in b))
    return sum((p - ma) * (q - mb) for p, q in zip(a, b)) / (sa * sb) if sa and sb else None


def decile_table(E):
    """E: list of (edge, units, risked) sorted by edge -> 10 near-equal groups by rank (ties broken by order)."""
    n = len(E); out = []
    for d in range(DECILES):
        G = E[d * n // DECILES:(d + 1) * n // DECILES]
        U = sum(x[1] for x in G); R = sum(x[2] for x in G)
        out.append(dict(decile=d + 1, n=len(G), edge_lo=r2(G[0][0], 2), edge_hi=r2(G[-1][0], 2), edge_mean=r2(sum(x[0] for x in G) / len(G), 2),
                        units=r2(U, 4), roi=r2(100 * U / R, 2) if R else None))
    return out


def factor_check(L):
    """Alphalens-style: does the edge at the flag predict the result? Bets in edge deciles; Spearman of decile rank vs decile ROI,
    95% CI from a bootstrap that resamples games (event_id) 2000 times, seed 1210, re-cutting the deciles each time."""
    rows = [(edge_of(b), b) for b in L]; rows = [(e, b) for e, b in rows if e is not None]
    if len(rows) < FACTOR_MIN: return dict(computed=False, n=len(rows), why=f'under {FACTOR_MIN} graded bets with an edge')
    def table(rs):
        E = sorted(((e,) + flat(b['price'], b['won'])[:2] for e, b in rs), key=lambda x: x[0]); return decile_table(E)
    T = table(rows); rho = spearman([d['decile'] for d in T], [d['roi'] for d in T])
    games = collections.defaultdict(list)
    for e, b in rows: games[str(b.get('event_id') or b['game'])].append((e, b))
    keys = sorted(games); rng = __import__('random').Random(BOOT_SEED); boots = []
    for _ in range(BOOT):
        rs = [x for k in (keys[rng.randrange(len(keys))] for _ in keys) for x in games[k]]
        t = table(rs); r = spearman([d['decile'] for d in t], [d['roi'] for d in t])
        if r is not None: boots.append(r)
    boots.sort(); lo, hi = boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]
    up = all(T[i + 1]['roi'] >= T[i]['roi'] for i in range(DECILES - 1))
    return dict(computed=True, n=len(rows), deciles=T, spearman=r2(rho, 3), ci=[r2(lo, 3), r2(hi, 3)], monotone=up,
                top_minus_bottom=r2(T[-1]['roi'] - T[0]['roi'], 2), games=len(keys))


def calibration(L):
    by = collections.defaultdict(list)
    for b in L:
        if b['won'] in (0, 1): by[min(int(b['price'] * 100 // BUCKET) * BUCKET, 100 - BUCKET)].append(b)
    out = []
    for k in sorted(by):
        G = by[k]; w = sum(b['won'] for b in G)
        out.append(dict(lo=k, hi=k + BUCKET, n=len(G), implied=r2(100 * sum(b['price'] for b in G) / len(G), 2),
                        hit=r2(100 * w / len(G), 2), called=len(G) >= MIN_CALL))
    return out


# ---------- frozen tags (fixed before the start) ----------
def frozen_tags(b):
    """-> dict of the three pre-start tags and the latest time each could still change (all must be before the start)."""
    st = nst(b['start']); out = {}
    out['tier'] = b.get('cat'); out['tier_locked'] = b.get('flagged')
    joiners = [nst(a['flagged']) for a in (b.get('also') or []) if a.get('flagged') and nst(a['flagged']) < st]
    srcs = 1 + len(joiners)
    w = b.get('with') or {}
    if w.get('first') and nst(w['first']) < st: srcs += 1
    out['sources'] = '1 (the lane alone)' if srcs == 1 else '2' if srcs == 2 else '3 or more'
    out['sources_locked'] = st          # a fire or a sharp account can still join until the start; nothing after the start counts
    o = b.get('opp') or {}
    uw = (w.get('usd') or 0) if w.get('first') and nst(w['first']) < st else 0
    uo = (o.get('usd') or 0) if o.get('first') and nst(o['first']) < st else 0
    if b.get('src') == 'sharp': out['share'] = 'sharp flag (the source is sharp money)'
    elif uw + uo <= 0: out['share'] = 'no sharp money either side'
    else:
        s = uw / (uw + uo)
        out['share'] = 'all with us' if s >= 1 else 'mostly with us (over half)' if s > 0.5 else 'all against us' if s <= 0 else 'mostly against us (half or more)'
    # Polymarket fills count only before the start (sharp/bet_log.py sharp_opposition), so the share is fixed at the start
    out['share_locked'] = b.get('flagged') if b.get('src') == 'sharp' else st
    return out


SPLIT_ORDER = {'tier': None, 'sources': ['1 (the lane alone)', '2', '3 or more'],
               'share': ['all with us', 'mostly with us (over half)', 'no sharp money either side', 'mostly against us (half or more)', 'all against us',
                         'sharp flag (the source is sharp money)']}


def frozen_split(L):
    tables = {}; viol = []
    for key in ('tier', 'sources', 'share'):
        by = collections.defaultdict(list); lock_min = collections.defaultdict(list)
        for b in L:
            t = frozen_tags(b); by[t[key]].append(b)
            lk = t[key + '_locked']
            # a violation = a tier read off a flag stamped at or after the start (sources and share only read timestamps before the start)
            if key == 'tier' and (not lk or nst(lk) >= nst(b['start'])): viol.append(b['id'])
            lock_min[t[key]].append((ts(b['start']) - ts(lk)).total_seconds() / 60)
        keys = SPLIT_ORDER[key] or sorted(by)
        rows = []
        for k in keys:
            if k not in by: continue
            s = summ(by[k]); m = sorted(lock_min[k])
            s.update(tag=k, called=s['n'] >= MIN_CALL, lock_min_before_start=dict(closest=r2(m[0], 0) if m else None, median=r2(m[len(m) // 2], 0) if m else None))
            rows.append(s)
        tables[key] = rows
    return tables, viol


def source_vs_market(R):
    """Polymarket sharp-account flags (every grade, live and paper fires) by the gap between the sharp's price and the fair at the flag."""
    by = collections.defaultdict(list)
    for b in R:
        if b.get('src') != 'sharp' or not graded(b) or not isinstance(b.get('fair_at_flag'), (int, float)): continue
        g = abs(b['fair_at_flag'] - b['price']) * 100
        by['under 5 pts' if g < 5 else '5 to 10 pts' if g < 10 else '10 to 15 pts' if g < 15 else '15 pts or more'].append(b)
    out = []
    for k in ('under 5 pts', '5 to 10 pts', '10 to 15 pts', '15 pts or more'):
        if k in by:
            s = summ(by[k]); s.update(bucket=k, called=s['n'] >= MIN_CALL); out.append(s)
    return out


# ---------- simple baseline at one common price source ----------
def _tok(s): return re.sub(r'[^a-z0-9 ]', '', (s or '').lower().replace('&', ' and ')).split()


def same_team(a, b):
    ta, tb = _tok(a), _tok(b)
    if not ta or not tb: return False
    if ta == tb: return True
    if ta[-1] != tb[-1]: return False
    return ta[0] == tb[0] or ta[0] in tb or tb[0] in ta or {'la', 'los'} & {ta[0], tb[0]} == {'la', 'los'}


def load_odds(root, sport):
    """Odds API live snapshots -> {event key: dict(home, away, start, snaps=[(t, {book: quotes})])}."""
    E = {}
    for f in sorted(glob.glob(os.path.join(root, 'data', 'oddsapi', sport, '*.json.gz'))):
        try: d = json.load(gzip.open(f, 'rt'))
        except Exception: continue
        t = d.get('timestamp')
        for e in d.get('data') or []:
            q = {}
            for bk in e.get('bookmakers') or []:
                if bk.get('key') not in US_BOOKS: continue
                m = {}
                for mk in bk.get('markets') or []:
                    oc = mk.get('outcomes') or []
                    if mk['key'] == 'h2h':
                        for o in oc:
                            if o['name'] == e['home_team']: m['ml_home'] = (None, o['price'])
                            elif o['name'] == e['away_team']: m['ml_away'] = (None, o['price'])
                    elif mk['key'] == 'spreads':
                        for o in oc:
                            if o['name'] == e['home_team']: m['spread_home'] = (o.get('point'), o['price'])
                            elif o['name'] == e['away_team']: m['spread_away'] = (o.get('point'), o['price'])
                    elif mk['key'] == 'totals':
                        for o in oc:
                            if o['name'] in ('Over', 'Under'): m['total_' + o['name'].lower()] = (o.get('point'), o['price'])
                q[bk['key']] = m
            x = E.setdefault(e['id'], dict(home=e['home_team'], away=e['away_team'], start=e['commence_time'], snaps=[]))
            x['start'] = e['commence_time']
            if q and t: x['snaps'].append((t, q))
    return E


def source_price(ev, market, side):
    """Best US-book price for the side at the last snapshot before the start, at the modal line among the books. -> (line, decimal, snap t)."""
    snaps = sorted(s for s in ev['snaps'] if s[0] < ev['start'])
    for t, q in reversed(snaps):
        quotes = [m[f'{market}_{side}'] for m in q.values() if f'{market}_{side}' in m and m[f'{market}_{side}'][1] and m[f'{market}_{side}'][1] > 1]
        if not quotes: continue
        lines = collections.Counter(x[0] for x in quotes); top = max(lines.values())
        ln = sorted(k for k, v in lines.items() if v == top)[0] if market != 'ml' else None
        dec = max(x[1] for x in quotes if x[0] == ln)
        return ln, dec, t
    return None


def result(market, side, line, hs, as_):
    if market == 'ml':
        if hs == as_: return 0.5
        return 1 if (hs > as_) == (side == 'home') else 0
    if market == 'spread':
        m = (hs - as_ if side == 'home' else as_ - hs) + line
    else:
        m = (hs + as_ - line) * (1 if side == 'over' else -1)
    return 1 if m > 0 else 0 if m < 0 else 0.5


def load_games(root, sport, odds):
    """ESPN finals matched to their Odds API event. -> {espn event_id: dict(start, hs, as_, ev)}."""
    try: S = json.load(open(os.path.join(root, 'data', sport, 'schedule.json')))
    except Exception: return {}, 0
    byday = collections.defaultdict(list)
    for k, e in odds.items(): byday[e['start'][:10]].append(e)
    G = {}; miss = 0
    for eid, e in S.items():
        if not e.get('completed'): continue
        try: hs, as_ = float(e['home_team']['score']), float(e['away_team']['score'])
        except Exception: continue
        st = ts(e['start'] if len(e['start']) > 17 else e['start'].replace('Z', ':00Z'))
        H, A = e['home_team'].get('displayName'), e['away_team'].get('displayName')
        cand = [o for d in (st - dt.timedelta(days=1), st, st + dt.timedelta(days=1)) for o in byday.get(d.strftime('%Y-%m-%d'), [])
                if abs((ts(o['start']) - st).total_seconds()) <= 6 * 3600 and same_team(o['home'], H) and same_team(o['away'], A)]
        if not cand: miss += 1; continue
        G[str(eid)] = dict(start=iso(st), hs=hs, as_=as_, ev=cand[0], home=H, away=A)
    return G, miss


def bet_entry(market, side, ln, dec, won, gid, extra=None):
    p = 1 / dec; u, r, v = flat(p, won)
    x = dict(game=gid, market=market, side=side, line=ln, dec=dec, won=won, units=r2(u, 4)); x.update(extra or {})
    return x, u, r, v


def tot(entries):
    w = sum(1 for e in entries if e['won'] == 1); l = sum(1 for e in entries if e['won'] == 0); p = sum(1 for e in entries if e['won'] == 0.5)
    U = R = V = 0.0
    for e in entries:
        u, r, v = flat(1 / e['dec'], e['won']); U += u; R += r; V += v
    return dict(n=len(entries), w=w, l=l, p=p, units=r2(U, 4), risked=r2(R, 4), roi=r2(100 * U / R, 2) if R else None, z=r2(U / math.sqrt(V), 3) if V > 0 else None)


def baselines(root, lanes_oos, now):
    """lanes_oos: {lane: (oos_from, [graded OOS rows])} -> ({lane: baseline block}, {lane: bet lists for the reconcile file})."""
    out = {}; lists = {}; cache = {}
    def games(sp):
        if sp not in cache:
            o = load_odds(root, sp); g, miss = load_games(root, sp, o); cache[sp] = (g, miss)
        return cache[sp]
    for ln, (oos_from, rows) in lanes_oos.items():
        cells = collections.Counter(); uncovered = 0
        for b in rows:
            mk, sd = b.get('bet_type') or b.get('market'), side_of(b)
            if b['sport'] in BASE_SPORTS and mk in BASE_MARKETS and sd: cells[(b['sport'], mk, sd)] += 1
            else: uncovered += 1
        if not cells:
            out[ln] = dict(available=False, why='no market-wide price source on file for this lane\'s markets' if rows else 'no out-of-sample bets yet',
                           uncovered=uncovered); continue
        lane_e = []; base_e = []; unpriced = 0
        for b in rows:
            mk, sd = b.get('bet_type') or b.get('market'), side_of(b)
            if (b['sport'], mk, sd) not in cells: continue
            g = games(b['sport'])[0].get(str(b.get('event_id')))
            sp = source_price(g['ev'], mk, sd) if g else None
            if not sp: unpriced += 1; continue
            won = result(mk, sd, sp[0], g['hs'], g['as_'])
            lane_e.append(bet_entry(mk, sd, sp[0], sp[1], won, str(b['event_id']), dict(sport=b['sport'], id=b['id'], snap=sp[2]))[0])
        for (sport, mk, sd) in sorted(cells):
            for eid, g in sorted(games(sport)[0].items()):
                if not (oos_from <= g['start'] < now): continue
                sp = source_price(g['ev'], mk, sd)
                if not sp: continue
                base_e.append(bet_entry(mk, sd, sp[0], sp[1], result(mk, sd, sp[0], g['hs'], g['as_']), eid, dict(sport=sport, snap=sp[2]))[0])
        L, B = tot(lane_e), tot(base_e)
        flag = None
        if L['n'] and B['n'] and L['roi'] is not None and B['roi'] is not None: flag = L['roi'] <= B['roi']
        out[ln] = dict(available=True, cells=[dict(sport=s, market=m, side=d, lane_bets=c) for (s, m, d), c in sorted(cells.items())],
                       lane_at_source=L, baseline=B, no_edge_over_baseline=flag, lane_unpriced=unpriced, uncovered=uncovered,
                       espn_unmatched={s: games(s)[1] for s in sorted({c[0] for c in cells})})
        lists[ln] = dict(lane_at_source=lane_e, baseline=base_e)
    return out, lists


# ---------- per-day pick files ----------
def pick_row(b):
    t = frozen_tags(b)
    x = {k: b.get(k) for k in PICK_FIELDS if not k.startswith('tag_')}
    x['lane'] = lane(b); x['side'] = side_of(b); x.update(tag_tier=t['tier'], tag_sources=t['sources'], tag_share=t['share'])
    return x


def pick_bytes(rows):
    return json.dumps(sorted((pick_row(b) for b in rows), key=lambda x: (x['start'], x['id'])), sort_keys=True, separators=(',', ':')).encode()


def write_pick_files(root, R, now):
    """One file per ET day once every fire of that day has started: data/state/picks/YYYY-MM-DD.json (frozen fields only, sorted, compact)
    and a line in data/state/picks/hashes.jsonl with its sha256. A day already written is never rewritten. -> list of days written."""
    d = os.path.join(root, 'data', 'state', 'picks'); os.makedirs(d, exist_ok=True)
    hp = os.path.join(d, 'hashes.jsonl'); done = set()
    if os.path.exists(hp):
        for l in open(hp):
            try: done.add(json.loads(l)['day'])
            except Exception: pass
    byday = collections.defaultdict(list)
    for b in R:
        if b.get('src') == 'watch' or b.get('cat') == 'watch' or lane(b) is None: continue
        byday[et_day(b['start'])].append(b)
    new = []
    for day in sorted(byday):
        if day in done or any(nst(b['start']) >= iso(now) for b in byday[day]): continue
        f = os.path.join(d, f'{day}.json')
        if os.path.exists(f): continue          # never overwrite a published file
        data = pick_bytes(byday[day]); open(f, 'wb').write(data)
        with open(hp, 'a') as h: h.write(json.dumps(dict(day=day, file=f'data/state/picks/{day}.json', sha256=hashlib.sha256(data).hexdigest(), n=len(byday[day]), written=iso(now))) + '\n')
        new.append(day)
    return new


def build(root, now, write_picks=True):
    BL = json.load(open(os.path.join(root, 'data', 'state', 'bet_log.json')))
    R = BL['rows']
    by = collections.defaultdict(list)
    for b in R:
        if lane(b) in LT.LIVE_LANES and graded(b): by[lane(b)].append(b)
    cards = []; lanes_oos = {}
    for ln in sorted(LT.LIVE_LANES):
        L = sorted(by.get(ln, []), key=order_key)
        if ln in PROMO_FROM: oos_from, why = PROMO_FROM[ln]
        else: oos_from, why = iso(now - dt.timedelta(days=OOS_FALLBACK_DAYS)), 'no promotion date on file: last 8 weeks'
        ins = [b for b in L if nst(b['start']) < oos_from]; oos = [b for b in L if nst(b['start']) >= oos_from]
        pts, dd = running(L)
        lanes_oos[ln] = (oos_from, oos)
        cards.append(dict(lane=ln, sport=sorted({b['sport'] for b in L}), oos_from=oos_from, oos_why=why, all=summ(L), in_sample=summ(ins), oos=summ(oos),
                          max_dd=dd, running=pts, held=sum(1 for b in L if b.get('held')), paper=sum(1 for b in L if (b.get('cat') or '').startswith('paper')),
                          calibration=calibration(L), ids=[b['id'] for b in L],
                          tear=dict(drawdown=drawdown(L), rolling=rolling_roi(L), roll_window=ROLL, monthly=monthly(L), factor=factor_check(L))))
    base, lists = baselines(root, lanes_oos, iso(now))
    for c in cards: c['baseline'] = base[c['lane']]
    allL = [b for ln in LT.LIVE_LANES for b in by.get(ln, [])]
    ft, viol = frozen_split(allL)
    picks_new = write_pick_files(root, R, now) if write_picks else []
    out = dict(built=iso(now), bet_log_built=BL.get('built'), grading='flat 1 unit at the price we logged: favorites to win 1u, even or plus money risking 1u',
               rows_rule='every graded fire of the lane (live and paper, held included), counted rows only, excluded rows out',
               min_call=MIN_CALL, bucket=BUCKET, z_rule='z = (units won - expected units at our prices) / sd of units at those prices; expected = 0 when each bet wins at its implied probability; pushes left out',
               baseline_rule='same sport, market and side, every game in the lane\'s out-of-sample span, best FanDuel / DraftKings / Caesars price at the last Odds API snapshot before the start (that book line), ESPN finals; lane bets re-priced at the same source. Flag = lane ROI at the source not above the baseline ROI. Display only.',
               lanes=cards, frozen=dict(tables=ft, flag_after_listed_start=viol, n=len(allL)), source_vs_market=source_vs_market(R), picks_written=picks_new)
    return out, lists


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else ROOT_DEFAULT
    now = ts(sys.argv[2]) if len(sys.argv) > 2 else dt.datetime.now(dt.timezone.utc)
    out, lists = build(root, now, write_picks=os.environ.get('LANE_CARD_PICKS', '1') == '1')
    json.dump(out, open(os.path.join(root, 'data', 'state', 'lane_cards.json'), 'w'), separators=(',', ':'))
    json.dump(dict(built=out['built'], lanes=lists), open(os.path.join(root, 'data', 'state', 'lane_baseline_bets.json'), 'w'), separators=(',', ':'))
    print(f"[lane_card] {len(out['lanes'])} lanes, frozen-tag rows {out['frozen']['n']}, flags after the listed start {len(out['frozen']['flag_after_listed_start'])}, pick days written {len(out['picks_written'])}")


if __name__ == '__main__':
    main()

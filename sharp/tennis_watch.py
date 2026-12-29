#!/usr/bin/env python3
"""Live watch list for the pre-registered tennis first-set rule tennis_fs_fav (docs/tennis_firstset_2026-11-01.md), and its paper log.

For every upcoming tennis match in the latest tick snapshots (data/tennis/ticks + ticks5):
  match favourite = Pinnacle's no-vig match price (falls back to the Kalshi / Novig match mid when Pinnacle has no line)
  fair set-1 price for the favourite = independent-sets model + 3.3 points (the Novig + ESPN gap), never above the match price
  best bettable set-1 price = the lowest cost of the favourite's set 1 at Kalshi (ask + taker fee) or Novig (ask); Pinnacle's set-1
  no-vig price is shown as the sharp reference, not as a place to bet
A match is flagged when the favourite is 55%+ on the match and fair minus cost is 1 point or more. The first time a match is
flagged it is written to data/tennis/fs_paper.jsonl (price, venue, Pinnacle set-1 reference, Kalshi set-1 ticker) and graded once the
match starts: from the ESPN set score, or from Kalshi's settlement for Challenger / ITF matches ESPN does not carry. CLV = Pinnacle's
last pregame no-vig set-1 price minus the price taken.
Writes data/state/tennis_watch.json. Usage: python3 sharp/tennis_watch.py"""
import os, sys, json, gzip, glob, math, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT)
from sharp import tennis_timing as timing
from sharp import constants as C
from sharp import lane_tiers as LT
TD = os.path.join(ROOT, 'data', 'tennis'); OUT = os.path.join(ROOT, 'data', 'state', 'tennis_watch.json'); PAPER = os.path.join(TD, 'fs_paper.jsonl')
NOW = dt.datetime.fromisoformat(os.environ['TENNIS_NOW'].replace('Z', '+00:00')) if os.environ.get('TENNIS_NOW') else dt.datetime.now(dt.timezone.utc);   # TENNIS_NOW replays a past run (backfill)
GAP = 0.033; MIN_FAV = 0.55; MIN_EDGE = 0.01; KFEE = 0.07; STALE_MIN = 45
HOT = dict(lo=0.60, hi=0.85, gap=0.30, min_n=8); HOT_PAPER = os.path.join(TD, 'hot_paper.jsonl'); SERVE_PAPER = os.path.join(TD, 'serve_paper.jsonl'); HOTDOG_PAPER = os.path.join(TD, 'hotdog_paper.jsonl')   # 11/4 (docs/tennis_ta section 9): hot favourite, paper only


def s_from_match(p):
    lo, hi = 0.0, 1.0
    for _ in range(50):
        m = (lo + hi) / 2
        if m * m * (3 - 2 * m) < p: lo = m
        else: hi = m
    return (lo + hi) / 2


# ---- Tennis Abstract set-1 model (11/4, sharp/tennis_ta.py --map): fair set-1 = the observed set-1 rate of favourites at this calibrated
# match probability, by tour and level (ATP / WTA x tour / Challenger / ITF, best-of-5 for men's slams), from 621k matches 2015-2026,
# plus a serve-profile adjustment (both players' trailing hold rates): a dog who holds 3%+ more than the favourite takes set 1 about
# 4 points more often than the curve says; a favourite who holds more, 1.3 points less often than... (see docs/tennis_ta_2026-11-04.md).
MAP = json.load(open(os.path.join(ROOT, 'data', 'research', 'tennis_set1_map.json'))) if os.path.exists(os.path.join(ROOT, 'data', 'research', 'tennis_set1_map.json')) else None
PROF = json.load(open(os.path.join(ROOT, 'data', 'state', 'tennis_profiles.json'))) if os.path.exists(os.path.join(ROOT, 'data', 'state', 'tennis_profiles.json')) else {}
SLAMS = ('australian open', 'roland garros', 'french open', 'wimbledon', 'us open')
SERVE_ADJ = {'dog': -0.041, 'fav': 0.013, 'similar': -0.013}


def ta_group(e):
    t = (e.get('tour') or '').lower(); tn = (e.get('tournament') or '').lower()
    tour = 'wta' if t.startswith('wta') or 'wta' in tn or 'women' in tn or 'ladies' in tn else 'atp'
    lvl = 'chall' if 'challenger' in tn or 'challenger' in t else 'itf' if t.startswith('itf') or 'itf' in tn or 'futures' in tn else 'tour'
    if lvl == 'itf' and tour == 'atp': lvl = 'itf'
    bo5 = tour == 'atp' and lvl == 'tour' and any(s in tn for s in SLAMS)
    g = f"{tour}_{lvl}" + ('_bo5' if bo5 else '')
    return g if MAP and g in MAP['groups'] else (f"{tour}_tour" if MAP and f"{tour}_tour" in MAP['groups'] else None)


def ta_interp(cv, x):
    if x <= cv[0][0]: return cv[0][1] + (x - cv[0][0]) * (cv[0][1] - 0.5) / max(1e-6, cv[0][0] - 0.5)
    for (x0, y0, _), (x1, y1, _) in zip(cv, cv[1:]):
        if x0 <= x <= x1: return y0 + (y1 - y0) * (x - x0) / max(1e-9, x1 - x0)
    return cv[-1][1]                     # past the last well-populated bin: flat (the top bins are thin)


def _norm(s):
    import unicodedata, re
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return [t for t in re.sub(r'[^a-z\s-]', ' ', s).replace('-', ' ').split() if t]


_PIDX = None
def profile(name):
    """Tennis Abstract profile by name: same surname and first initial (or a unique surname)."""
    global _PIDX
    if _PIDX is None:
        _PIDX = {}
        for n, p in PROF.items():
            t = _norm(n)
            if t: _PIDX.setdefault(t[-1], []).append((t[0][0] if t else '', n, p))
    t = _norm(name)
    if not t: return None
    c = _PIDX.get(t[-1]) or []
    hit = [x for x in c if x[0] == t[0][0]] or (c if len(c) == 1 else [])
    return hit[0][2] if len(hit) == 1 else None


def serve_note(pf_, po_):
    """-> (adjustment, text) from the two players' trailing hold rates, None when either is unknown."""
    if not pf_ or not po_ or pf_.get('hold') is None or po_.get('hold') is None: return None
    hf, ho = pf_['hold'], po_['hold']
    k = 'dog' if ho > hf + 0.03 else 'fav' if hf > ho + 0.03 else 'similar'
    return SERVE_ADJ[k], f"holds: favourite {100 * hf:.0f}%, opponent {100 * ho:.0f}% ({'dog is the bigger server' if k == 'dog' else 'favourite is the bigger server' if k == 'fav' else 'similar'})"


_FORM = None; _EVSTART = {}; _TID = {}
def _load_form():
    """Per player, chronological (start, won, surface, tournament_id) from our ESPN results log (completed singles, main draw and
    qualifying, since March); event start dates per tournament id; tournament name -> id."""
    global _FORM
    if _FORM is not None: return
    import sharp.tennis_surface as TS
    _FORM = {}
    rp = os.path.join(TD, 'results.jsonl')
    if os.path.exists(rp):
        for l in open(rp):
            r = json.loads(l)
            if r.get('status') != 'STATUS_FINAL' or r.get('walkover') or not r.get('winner') or r.get('n_sets', 0) < 1: continue
            tid = r.get('tournament_id'); surf = TS.surface(r.get('tournament'), r.get('venue'), r['start'])
            if tid:
                if tid not in _EVSTART or r['start'] < _EVSTART[tid]: _EVSTART[tid] = r['start']
                _TID[(r.get('tournament'), r['start'][:4])] = (tid, r.get('venue'))
            for who in ('p1', 'p2'): _FORM.setdefault(r.get(who), []).append((r['start'], r['winner'] == who, surf, tid))
    for v in _FORM.values(): v.sort()


def form(name, before):
    """Last-10 record: (win rate, n) or None."""
    _load_form()
    L = [w for t, w, *_ in _FORM.get(name, []) if t < before][-10:]
    return (sum(L) / len(L), len(L)) if len(L) >= HOT['min_n'] else None


SETTLED = dict(same_share=0.4, rest=(8, 27))   # 11/5 (tennis_form.py on 6,782 tour matches 2022-26): the hot favourite only pays when settled
def settled(name, e):
    """11/5 refinement (data/research/tennis_form.json): the hot favourite's edge (+8.7% vs the Pinnacle close, +8.8% ROI, positive every year
    2022-26) is confined to favourites whose previous event was on this surface, with 4+ of the last 10 on this surface, 8-27 days since that
    event started and not yet played in this event. A surface switch is -10%, a 28+ day layoff -23%. Returns a dict (flag + the parts)."""
    import sharp.tennis_surface as TS
    _load_form()
    tid, venue = _TID.get((e.get('tournament'), e['start'][:4]), (None, None))
    surf = TS.surface(e.get('tournament'), venue, e['start'])
    H = [h for h in _FORM.get(name, []) if h[0] < e['start']]
    last10 = H[-10:]
    in_event = bool(tid and H and H[-1][3] == tid)
    prev = next((h for h in reversed(H) if h[3] != tid), None)
    ev_start = _EVSTART.get(tid) or e['start']
    rest = (ts(ev_start) - ts(_EVSTART.get(prev[3]) or prev[0])).days if prev else None
    share = sum(1 for h in last10 if h[2] == surf) / len(last10) if last10 else None
    ok = bool(len(last10) >= HOT['min_n'] and prev and prev[2] == surf and share >= SETTLED['same_share'] and rest is not None and SETTLED['rest'][0] <= rest <= SETTLED['rest'][1] and not in_event)
    return dict(ok=ok, surface=surf, prev_surface=prev[2] if prev else None, same_share=round(share, 2) if share is not None else None, rest=rest, in_event=in_event)


def implied(a): return 100 / (a + 100) if a > 0 else -a / (-a + 100)


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def latest():
    """(event, market, venue, side) -> latest tick within STALE_MIN."""
    L = {}
    for d in ('ticks', 'ticks5'):
        for f in sorted(glob.glob(os.path.join(TD, d, '*.jsonl.gz')))[-2:]:
            try:
                for l in gzip.open(f, 'rt'):
                    r = json.loads(l)
                    if r['market'] not in ('ml', '1s_ml') or ts(r['ts']) > NOW: continue
                    k = (r['event_id'], r['market'], r['venue'], r['side'])
                    if k not in L or r['ts'] > L[k]['ts']: L[k] = r
            except (EOFError, OSError): pass
    return {k: v for k, v in L.items() if (NOW - ts(v['ts'])).total_seconds() <= STALE_MIN * 60}


# 11/20 (Sekulic, 11/20): an empty exchange book shows 0.002 / 0.998, and the logger took the 0.998 "ask" as the price (-49900), so a 0.25u
# to-win loss graded as -124.75u. A quote is only takeable when it looks like a real market: ask above 0.05 and below 0.95, and a bid-ask
# spread under 30 cents when a bid is shown. A pick is never logged above 0.95, or above 0.90 for an underdog rule.
def sane_quote(r):
    a, b = r.get('ask'), r.get('bid')
    return a is not None and 0.05 < a < 0.95 and (b is None or a - b < 0.30)


def price_ok(rule, price):
    return price is not None and price <= 0.95 and not ('dog' in (rule or '') and price > 0.90)


def novig_pin_p(L, ev, mk, side):
    h, a = L.get((ev, mk, 'Pinnacle', 'home')), L.get((ev, mk, 'Pinnacle', 'away'))
    if h and a and h.get('american') and a.get('american'):
        ph, pa = implied(h['american']), implied(a['american']); p = ph / (ph + pa)
        return p if side == 'home' else 1 - p
    return None


def mid(L, ev, mk, venue, side):
    r = L.get((ev, mk, venue, side))
    if r and r.get('bid') and r.get('ask') and r['ask'] - r['bid'] <= 0.06: return (r['bid'] + r['ask']) / 2
    return None


def kalshi_result(ticker):
    """True / False once Kalshi has settled the set-1 market, else None."""
    import urllib.request
    try:
        m = json.load(urllib.request.urlopen(urllib.request.Request(f"https://api.elections.kalshi.com/trade-api/v2/markets/{ticker}", headers={'User-Agent': 'sharp-tracker'}), timeout=20)).get('market') or {}
    except Exception: return None
    return {'yes': True, 'no': False}.get(m.get('result')) if m.get('status') in ('settled', 'finalized', 'determined') or m.get('result') in ('yes', 'no') else None


def pin_closes(evs):
    """(event, side) -> Pinnacle's last pregame no-vig set-1 probability (the close, for CLV)."""
    E = json.load(open(os.path.join(TD, 'events.json'))) if os.path.exists(os.path.join(TD, 'events.json')) else {}
    last = {}
    for d in ('ticks', 'ticks5'):
        for f in sorted(glob.glob(os.path.join(TD, d, '*.jsonl.gz')))[-4:]:
            try:
                for l in gzip.open(f, 'rt'):
                    if '"1s_ml"' not in l or '"Pinnacle"' not in l: continue
                    r = json.loads(l)
                    if r['event_id'] not in evs: continue
                    k = (r['event_id'], r['side'])
                    if k not in last or r['ts'] > last[k]['ts']: last[k] = r
            except (EOFError, OSError): pass
    out = {}
    for ev in evs:
        h, a = last.get((ev, 'home')), last.get((ev, 'away'))
        if h and a and h['ts'][:16] == a['ts'][:16]:
            ph, pa = implied(h['american']), implied(a['american']); out[(ev, 'home')] = ph / (ph + pa); out[(ev, 'away')] = pa / (ph + pa)
    return out


def main():
    E = json.load(open(os.path.join(TD, 'events.json'))) if os.path.exists(os.path.join(TD, 'events.json')) else {}
    L = latest(); evs = {k[0] for k in L}
    paper = {}
    if os.path.exists(PAPER):
        for l in open(PAPER): r = json.loads(l); paper[r['event_id']] = r
    hot_paper = {}
    if os.path.exists(HOT_PAPER):
        for l in open(HOT_PAPER): r = json.loads(l); hot_paper[r['event_id']] = r
        # 11/5 backfill: the settled flag on picks logged before the refinement (events.json still has the event; else unsettled)
        for r in hot_paper.values():
            if 'settled' not in r:
                ee = E.get(r['event_id']); r['settled'] = settled(r['fav_name'], ee) if ee else dict(ok=False, note='event no longer listed')
        with open(HOT_PAPER, 'w') as f:
            for r in hot_paper.values(): f.write(json.dumps(r) + '\n')
    hotdog_paper = {}
    if os.path.exists(HOTDOG_PAPER):
        for l in open(HOTDOG_PAPER): r = json.loads(l); hotdog_paper[r['event_id']] = r
    serve_paper = {}
    if os.path.exists(SERVE_PAPER):
        for l in open(SERVE_PAPER): r = json.loads(l); serve_paper[r['event_id']] = r
    rows = []; new = []; new_hot = []; new_serve = []; new_hotdog = []
    late = lambda e: {'start_unconfirmed': round((NOW - timing.timestamp(e['start'])).total_seconds() / 60)} if timing.timestamp(e['start']) <= NOW else {}      # 12/24: minutes past the listed start when it flagged, start not confirmed
    LEVELS = LT.load_tennis_levels(ROOT)   # 12/10: verified tour level per row (fail closed)
    for ev in evs:
        e = E.get(ev)
        if not e or not timing.retain(e, NOW) or e.get('match_status') in timing.STOP: continue
        pm = novig_pin_p(L, ev, 'ml', 'home'); src = 'Pinnacle'
        if pm is None:
            pm = mid(L, ev, 'ml', 'Kalshi', 'home') or mid(L, ev, 'ml', 'Novig', 'home'); src = 'exchange mid'
        if pm is None: continue
        fav = 'home' if pm >= 0.5 else 'away'; pf = pm if fav == 'home' else 1 - pm
        name = (e.get('home_team') if fav == 'home' else e.get('away_team') or {}).get('displayName') if e else None
        opp = (e.get('away_team') if fav == 'home' else e.get('home_team') or {}).get('displayName') if e else None
        model = s_from_match(pf); fair_old = min(model + GAP, pf)
        g = ta_group(e); pf_prof = profile(name); po_prof = profile(opp); sv = serve_note(pf_prof, po_prof)
        if g:
            base = ta_interp(MAP['groups'][g], pf) if g.endswith('bo5') else ta_interp(MAP['pooled'], pf) + MAP['offsets'].get(g, 0.0)
            fair = min(base + (sv[0] if sv else 0.0), pf - 0.01); fair_src = f"Tennis Abstract {g}" + (' + serve profile' if sv else '')
        else:
            fair = fair_old; fair_src = 'independent sets + 3.3'
        cands = []
        for v in ('Kalshi', 'Novig'):
            r = L.get((ev, '1s_ml', v, fav))
            if not r or not r.get('ask') or 'oneside' in (r.get('flags') or []) or not sane_quote(r): continue
            cost = r['ask'] + C.exch_fee(v, r['ask'], r.get('ts'))   # 12/8: one fee function (constants.exch_fee)
            cands.append(dict(venue=v, ask=r['ask'], cost=round(cost, 4), ticker=(r.get('extra') or {}).get('ticker')))
        for v in ('DK', 'FD', 'Caesars'):                # US books via Action Network (11/2): American odds, cost = implied probability
            r = L.get((ev, '1s_ml', v, fav))
            if r and r.get('american') is not None: cands.append(dict(venue=v, american=r['american'], cost=round(implied(r['american']), 4)))
        prices = {c['venue']: c['cost'] for c in cands}
        best = min(cands, key=lambda c: c['cost']) if cands else None
        pin1 = novig_pin_p(L, ev, '1s_ml', fav)
        row = dict(event_id=ev, sport='tennis', league=(e.get('tour') or '').lower() or None, start=e['start'], tour=e.get('tour'), tournament=e.get('tournament'), fav=fav, fav_name=name, opp_name=opp,
                   match_p=round(pf, 4), match_src=src, model=round(model, 4), fair=round(fair, 4), fair_old=round(fair_old, 4), fair_src=fair_src, serve=sv[1] if sv else None,
                   profiles=dict(fav=pf_prof and dict(elo=pf_prof['elo'], hold=pf_prof['hold'], last=pf_prof['last']), opp=po_prof and dict(elo=po_prof['elo'], hold=po_prof['hold'], last=po_prof['last'])), pin_set1=round(pin1, 4) if pin1 else None,
                   best=best, prices=prices, edge=round(fair - best['cost'], 4) if best else None)
        row.update(timing.metadata(e, NOW))
        row['flag'] = bool(timing.flaggable(e, NOW) and best and pf >= MIN_FAV and row['edge'] >= MIN_EDGE)
        if ev in paper:                           # already paper-logged: stays on the page even if the price has since gone (11/2)
            row['logged'] = dict(ts=paper[ev]['ts'], venue=paper[ev]['venue'], price=paper[ev]['price'], edge=round(paper[ev]['fair'] - paper[ev]['price'], 4))
        # hot favourite (paper, no units): Pinnacle favourite 60-85% whose last-10 win rate is 30%+ above the opponent's; bet the match
        ff, fo = form(name, e['start']), form(opp, e['start'])
        row['form'] = dict(fav=ff and dict(rate=round(ff[0], 2), n=ff[1]), opp=fo and dict(rate=round(fo[0], 2), n=fo[1]))
        def match_best(side):
            mc = []
            for v in ('Kalshi', 'Novig'):
                r = L.get((ev, 'ml', v, side))
                if r and r.get('ask') and 'oneside' not in (r.get('flags') or []) and sane_quote(r): mc.append(dict(venue=v, cost=round(r['ask'] + C.exch_fee(v, r['ask'], r.get('ts')), 4)))
            for v in ('DK', 'FD', 'Caesars'):
                r = L.get((ev, 'ml', v, side))
                if r and r.get('american') is not None: mc.append(dict(venue=v, american=r['american'], cost=round(implied(r['american']), 4)))
            return min(mc, key=lambda c: c['cost']) if mc else None
        mbest = match_best(fav)
        # serve-profile angles (paper, no units; docs/tennis_ta section 9b): the dog is the bigger server (3%+ hold) and the favourite is
        # 50-60% -> bet the dog; 70-80% -> bet the favourite. Hold rates from the Tennis Abstract profiles (tour-level players).
        hf, ho = (pf_prof or {}).get('hold'), (po_prof or {}).get('hold')
        row['serve_rule'] = None
        if src == 'Pinnacle' and hf is not None and ho is not None and ho - hf >= 0.03 and g in ('atp_tour', 'atp_chall', 'wta_tour', 'atp_tour_bo5', 'wta_tour_bo5'):   # tour + Challenger only: ITF players have no serve stats, a hold rate there is a name mismatch
            if 0.50 <= pf < 0.60: row['serve_rule'] = dict(rule='tennis_serve_dog', side='away' if fav == 'home' else 'home', name=opp, best=match_best('away' if fav == 'home' else 'home'))
            elif 0.70 <= pf < 0.80: row['serve_rule'] = dict(rule='tennis_serve_fav', side=fav, name=name, best=mbest)
            if row['serve_rule'] and not row['serve_rule']['best']: row['serve_rule'] = None
        if ev in serve_paper: row['serve_logged'] = dict(ts=serve_paper[ev]['ts'], venue=serve_paper[ev]['venue'], price=serve_paper[ev]['price'], rule=serve_paper[ev]['rule'], name=serve_paper[ev]['pick_name'])
        if row['serve_rule'] and timing.flaggable(e, NOW) and ev not in serve_paper and not any(p.get('fav_name') == name and p.get('opp_name') == opp and abs((ts(p['start']) - ts(e['start'])).total_seconds()) <= 6 * 3600 for p in serve_paper.values()):
            sr = row['serve_rule']
            rec = dict(event_id=ev, ts=NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), start=e['start'], fav=fav, fav_name=name, opp_name=opp, match_p=round(pf, 4), side=sr['side'], pick_name=sr['name'],
                       hold_fav=round(hf, 3), hold_opp=round(ho, 3), venue=sr['best']['venue'], price=sr['best']['cost'], rule=sr['rule'], level=g, slam=bool(g and g.endswith('bo5') or any(x in (e.get('tournament') or '').lower() for x in SLAMS)))
            if price_ok(rec.get('rule'), rec.get('price')): rec.update(late(e)); new_serve.append(rec); serve_paper[ev] = rec
            else: print(f"[tennis] not logged, price out of range: {rec.get('rule')} {ev} {rec.get('price')}")
        row['hot'] = bool(src == 'Pinnacle' and ff and fo and HOT['lo'] <= pf <= HOT['hi'] and ff[0] - fo[0] >= HOT['gap'] and mbest and g in ('atp_tour', 'atp_chall', 'wta_tour', 'atp_tour_bo5', 'wta_tour_bo5'))   # tour + Challenger (11/4): the slam test is the only priced evidence; ITF form from ESPN is incomplete
        row['hot_best'] = mbest
        # 11/4 (Odds API, tour-level 2026 + slams 2015-23): the hot favourite is a tier C lean at TOUR level (board, 0.25u); Challenger
        # picks stay paper. New paper line: the hot dog (dog's last-10 is 10-30% better than the favourite's), bet the dog.
        # 12/10 (Sean): Pinnacle rows with no tournament name defaulted to atp_tour, so Challenger matches (Roca-Batalla) showed as ATP on
        # the board. tour_level now means VERIFIED ATP/WTA main draw (sharp/lane_tiers.row_level: Kalshi series, research rows, event
        # record; a lower level named anywhere wins). Unknown = not main = paper (fail closed). g still picks the set-1 model group.
        lv_name, lv_src = LT.row_level(dict(event_id=ev, tournament=e.get('tournament'), start=e.get('start')), E, LEVELS)
        row['level_name'] = lv_name; row['level_src'] = lv_src; row['main_draw'] = LT.is_main_draw(lv_name)
        row['tour_level'] = row['main_draw']
        row['settled'] = settled(name, e) if row['hot'] else None
        row['hot_live'] = bool(timing.flaggable(e, NOW) and row['hot'] and row['tour_level'] and row['settled'] and row['settled']['ok'])   # 11/5: tier C only when settled; the rest is paper
        dbest = match_best('away' if fav == 'home' else 'home')
        row['hot_dog'] = bool(src == 'Pinnacle' and ff and fo and 0.5 <= pf <= 0.85 and 0.10 <= fo[0] - ff[0] < 0.30 and dbest and g in ('atp_tour', 'atp_chall', 'wta_tour', 'atp_tour_bo5', 'wta_tour_bo5'))
        row['hot_dog_best'] = dbest
        row['slam'] = bool(g and g.endswith('bo5') or any(x in (e.get('tournament') or '').lower() for x in SLAMS))   # the only priced evidence for the paper angles is slams: the board shows them there, the paper log keeps everything (11/4)
        if ev in hot_paper: row['hot_logged'] = dict(ts=hot_paper[ev]['ts'], venue=hot_paper[ev]['venue'], price=hot_paper[ev]['price'])
        if row['hot'] and timing.flaggable(e, NOW) and ev not in hot_paper and not any(p.get('fav_name') == name and p.get('opp_name') == opp and abs((ts(p['start']) - ts(e['start'])).total_seconds()) <= 6 * 3600 for p in hot_paper.values()):
            rec = dict(event_id=ev, ts=NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), start=e['start'], fav=fav, fav_name=name, opp_name=opp, match_p=round(pf, 4), form_fav=round(ff[0], 2), form_opp=round(fo[0], 2),
                       venue=mbest['venue'], price=mbest['cost'], rule='tennis_hot_fav', level=g, settled=row['settled'], slam=bool(g and g.endswith('bo5') or any(x in (e.get('tournament') or '').lower() for x in SLAMS)))
            if price_ok(rec.get('rule'), rec.get('price')): rec.update(late(e)); new_hot.append(rec); hot_paper[ev] = rec
            else: print(f"[tennis] not logged, price out of range: {rec.get('rule')} {ev} {rec.get('price')}")
        if ev in hotdog_paper: row['hot_dog_logged'] = dict(ts=hotdog_paper[ev]['ts'], venue=hotdog_paper[ev]['venue'], price=hotdog_paper[ev]['price'])
        if row['hot_dog'] and timing.flaggable(e, NOW) and ev not in hotdog_paper and not any(p.get('fav_name') == name and p.get('opp_name') == opp and abs((ts(p['start']) - ts(e['start'])).total_seconds()) <= 6 * 3600 for p in hotdog_paper.values()):
            rec = dict(event_id=ev, ts=NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), start=e['start'], fav=fav, side='away' if fav == 'home' else 'home', fav_name=name, opp_name=opp, pick_name=opp, match_p=round(pf, 4), form_fav=round(ff[0], 2), form_opp=round(fo[0], 2),
                       venue=dbest['venue'], price=dbest['cost'], rule='tennis_hot_dog', level=g, slam=row['slam'])
            if price_ok(rec.get('rule'), rec.get('price')): rec.update(late(e)); new_hotdog.append(rec); hotdog_paper[ev] = rec
            else: print(f"[tennis] not logged, price out of range: {rec.get('rule')} {ev} {rec.get('price')}")
        if not timing.pregame(e, NOW):
            row['hot_live'] = False
            row['timing_hold'] = True
        rows.append(row)
        # the same match can carry two ids (a Pinnacle-made id before ESPN lists it, then ESPN's): one pick per match (11/4, Tiafoe set 1)
        same = next((k for k, p in paper.items() if k != ev and {p.get('fav_name'), p.get('opp_name')} == {name, opp} and abs((ts(p['start']) - ts(e['start'])).total_seconds()) <= 6 * 3600), None)
        if same and 'logged' not in row:
            row['logged'] = dict(ts=paper[same]['ts'], venue=paper[same]['venue'], price=paper[same]['price'], edge=round(paper[same]['fair'] - paper[same]['price'], 4))
        if row['flag'] and ev not in paper and not same:
            kt = (L.get((ev, '1s_ml', 'Kalshi', fav)) or {}).get('extra') or {}
            rec = dict(**({'backfill': 1} if os.environ.get('TENNIS_NOW') else {}), event_id=ev, ts=NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), start=e['start'], fav=fav, fav_name=name, opp_name=opp, match_p=row['match_p'],
                       fair=row['fair'], venue=best['venue'], price=best['cost'], pin_set1=row['pin_set1'], rule='tennis_fs_fav',
                       kalshi_set1=kt.get('ticker'))            # settles Challenger / ITF matches ESPN does not carry
            if price_ok(rec.get('rule'), rec.get('price')): rec.update(late(e)); new.append(rec); paper[ev] = rec
            else: print(f"[tennis] not logged, price out of range: {rec.get('rule')} {ev} {rec.get('price')}")
    if new:
        with open(PAPER, 'a') as f:
            for r in new: f.write(json.dumps(r) + '\n')
    if new_hot:
        with open(HOT_PAPER, 'a') as f:
            for r in new_hot: f.write(json.dumps(r) + '\n')
    if new_hotdog:
        with open(HOTDOG_PAPER, 'a') as f:
            for r in new_hotdog: f.write(json.dumps(r) + '\n')
    if new_serve:
        with open(SERVE_PAPER, 'a') as f:
            for r in new_serve: f.write(json.dumps(r) + '\n')
    # grade paper entries from ESPN (ESPN ids); x: matches in the match-winner logs are graded from Kalshi settlements (grade_match below)
    res = {}
    rp = os.path.join(TD, 'results.jsonl')
    if os.path.exists(rp):
        for l in open(rp): r = json.loads(l); res[r['match_id']] = r
    sys.path.insert(0, os.path.join(ROOT, 'loggers'))
    import flashscore_tennis as FSR                                         # 12/10: third results source (loggers/flashscore_tennis.py)
    FSRES = FSR.load_results(os.path.join(TD, 'flashscore_results.jsonl'))
    # 11/19: x: matches (Challenger / ITF, not on ESPN) are graded from Kalshi match-winner settlements (sharp/tennis_kalshi_results.py);
    # 12/19: built before the first-set grading too, which now also reads Kalshi's set-1 settlements at every level (Challenger / ITF)
    import sharp.tennis_kalshi_results as KR
    try: KR.build()
    except Exception as e_: print(f'[tennis] Kalshi results not refreshed: {e_}')
    KRES = KR.load(); KSET1 = KR.load_set1()
    graded = []; closes = pin_closes({ev for ev in paper})
    for ev, p in paper.items():
        if ts(p['start']) > NOW: continue
        r = res.get(ev); won = None; src = None
        hn, an = (p.get('fav_name'), p.get('opp_name')) if p.get('fav') == 'home' else (p.get('opp_name'), p.get('fav_name'))
        if r and r.get('first_set_complete') and r.get('first_set_winner'):
            won = (r['first_set_winner'] == 'p1') == (p['fav'] == 'home'); src = 'ESPN'
        if won is None:                                                     # 12/19: Kalshi set-1 settlements by player names, every level (no network call)
            k1 = KR.set1_side(hn, an, p['start'], KSET1)
            if k1: won = (k1 == 'p1') == (p['fav'] == 'home'); src = 'Kalshi'
        if won is None and p.get('kalshi_set1'):                            # the row's own ticker: one API call, only while still ungraded
            won = kalshi_result(p['kalshi_set1']); src = 'Kalshi' if won is not None else None
        if won is None:                                                     # 12/10 (Sean): Flashscore covers Challenger / ITF too
            fs_ = FSR.first_set_side(hn, an, p['start'], FSRES)
            if fs_: won = fs_ == p['fav']; src = 'Flashscore'
        if won is None: continue
        c = closes.get((ev, p['fav']))
        graded.append(dict(p, won=won, graded_by=src, pnl=round((1 - p['price']) / p['price'] if won else -1.0, 3),
                           pin_close=round(c, 4) if c else None, clv=round(100 * (c - p['price']), 2) if c else None))
    json.dump(graded, open(os.path.join(TD, 'fs_graded.json'), 'w'), separators=(',', ':'))     # every graded paper pick (sharp/bet_log.py reads it)
    # grade the hot-favourite paper picks on the match result; CLV against Pinnacle's last pregame no-vig match price
    mclose = {}
    for d in ('ticks', 'ticks5'):
        for f in sorted(glob.glob(os.path.join(TD, d, '*.jsonl.gz')))[-4:]:
            try:
                for l in gzip.open(f, 'rt'):
                    if '"ml"' not in l or '"Pinnacle"' not in l: continue
                    r = json.loads(l)
                    if (r['event_id'] not in hot_paper and r['event_id'] not in serve_paper and r['event_id'] not in hotdog_paper) or r['market'] != 'ml' or ts(r['ts']) > NOW: continue
                    k = (r['event_id'], r['side'])
                    if k not in mclose or r['ts'] > mclose[k]['ts']: mclose[k] = r
            except (EOFError, OSError): pass
    # Kalshi match-winner settlements (KRES) were built above, before the first-set grading
    def grade_match(paper_):
        out = []
        for ev, p in paper_.items():
            if ts(p['start']) > NOW: continue
            r = res.get(ev)
            if not r and str(ev).startswith('x:'):
                hn, an = (p.get('fav_name'), p.get('opp_name')) if p.get('fav') == 'home' else (p.get('opp_name'), p.get('fav_name'))
                w = KR.winner_side(hn, an, p['start'], KRES)
                if w: r = dict(winner=w, src='Kalshi')
                else:                                                        # 12/10 (Sean): Flashscore, every level incl. Challenger / ITF
                    w = FSR.winner_side(hn, an, p['start'], FSRES)
                    if w: r = dict(winner='void' if w == 'void' else ('p1' if w == 'home' else 'p2'), src='Flashscore')
            if r and r.get('winner') == 'void' or r and r.get('walkover'):     # 11/24: not played (Kalshi scalar settlement / ESPN walkover): no action
                out.append(dict(p, won=None, void=True, pnl=0.0)); continue
            if not r or not r.get('winner'): continue
            side = p.get('side') or p['fav']
            won = (r['winner'] == 'p1') == (side == 'home')
            h, a_ = mclose.get((ev, 'home')), mclose.get((ev, 'away')); c = None
            if h and a_ and h.get('american') and a_.get('american'):
                ph, pa = implied(h['american']), implied(a_['american']); c = (ph if side == 'home' else pa) / (ph + pa)
            out.append(dict(p, won=won, pnl=round((1 - p['price']) / p['price'] if won else -1.0, 3), pin_close=round(c, 4) if c else None, clv=round(100 * (c - p['price']), 2) if c else None))
        return out
    def record_of(g_):
        g_ = [g for g in g_ if not g.get('void')]
        cl_ = [g['clv'] for g in g_ if g.get('clv') is not None]
        return dict(n=len(g_), won=sum(g['won'] for g in g_), units=round(sum(g['pnl'] for g in g_), 2), clv=round(sum(cl_) / len(cl_), 2) if cl_ else None, clv_n=len(cl_)) if g_ else dict(n=0)
    hot_graded = grade_match(hot_paper)
    serve_graded = grade_match(serve_paper)
    hotdog_graded = grade_match(hotdog_paper)
    # 12/20 (Sean, [records tennis nhl]: "No Challenger matches in record"): every tennis record on the board counts ATP / WTA tour-level
    # matches only (the same verified level as bet_log / lane_tiers.row_level, whole history, Unknown = out). The all-level numbers stay
    # in *_all for research.
    def tour_only(g_, pre):
        out_ = []
        for g in g_:
            rid = pre(g)
            lv_, _ = LT.row_level(dict(id=rid, event_id=g.get('event_id'), tournament=g.get('tournament'), start=g.get('start')), E, LEVELS)
            if LT.is_main_draw(lv_): out_.append(g)
        return out_
    json.dump(hotdog_graded, open(os.path.join(TD, 'hotdog_graded.json'), 'w'), separators=(',', ':'))
    hotdog_rec = record_of(tour_only(hotdog_graded, lambda g: f"td:{g['event_id']}")); hotdog_rec_all = record_of(hotdog_graded)
    json.dump(serve_graded, open(os.path.join(TD, 'serve_graded.json'), 'w'), separators=(',', ':'))
    serve_rec = {rule: record_of(tour_only([g for g in serve_graded if g['rule'] == rule], lambda g, r_=rule: f"tv:{g['event_id']}:{r_}")) for rule in ('tennis_serve_dog', 'tennis_serve_fav')}
    serve_rec_all = {rule: record_of([g for g in serve_graded if g['rule'] == rule]) for rule in ('tennis_serve_dog', 'tennis_serve_fav')}
    json.dump(hot_graded, open(os.path.join(TD, 'hot_graded.json'), 'w'), separators=(',', ':'))
    hcl = [g['clv'] for g in hot_graded if g.get('clv') is not None]
    # 11/26: record_of skips void rows (won=None, added 11/24 for Kalshi scalar settlements). The old inline sum crashed on them from 11/24 10:16Z,
    # so tennis_watch.json was never rewritten for 42 hours while the paper logs (written above) kept updating.
    hot_rec = record_of(tour_only(hot_graded, lambda g: f"th:{g['event_id']}")); hot_rec_all = record_of(hot_graded)
    # Retain previously flagged unstarted rows through a missing/stale quote snapshot.
    # Stale prices are display-only and never authorize an automatic wager.
    previous = json.load(open(OUT)).get('rows', []) if os.path.exists(OUT) else []
    present = {r['event_id'] for r in rows}
    completed = {r['event_id'] for r in graded + hot_graded + hotdog_graded + serve_graded}
    for old in previous:
        ev = old['event_id']; e = E.get(ev)
        if ev in present or ev in completed or not e or not timing.retain(e, NOW) or e.get('match_status') in timing.STOP: continue
        if not any(old.get(k) for k in ('logged', 'hot_logged', 'hot_dog_logged', 'serve_logged')): continue
        old.update(start=e['start'], **timing.metadata(e, NOW), timing_hold=True, flag=False, hot_live=False)
        old['best'] = None; old['hot_best'] = None; old['hot_dog_best'] = None
        rows.append(old)
    rows.sort(key=lambda r: (not r['flag'], r['start']))
    cl = [g['clv'] for g in graded if g.get('clv') is not None]
    rec = record_of(tour_only(graded, lambda g: f"t:{g['event_id']}")); rec_all = record_of(graded)
    json.dump(dict(built=NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), gap=GAP, min_fav=MIN_FAV, min_edge=MIN_EDGE, record=rec, record_all_levels=rec_all, hot_record_all_levels=hot_rec_all, hotdog_record_all_levels=hotdog_rec_all, serve_record_all_levels=serve_rec_all, record_note='ATP/WTA tour-level matches only (Sean 12/20); *_all_levels incl. Challenger/ITF/unknown', recent=sorted(graded, key=lambda g: g['start'])[-25:], hot=HOT, hot_record=hot_rec, hot_tour_record=record_of([g for g in hot_graded if g.get('level') in ('atp_tour', 'wta_tour', 'atp_tour_bo5', 'wta_tour_bo5')]), hot_settled_record=record_of([g for g in hot_graded if g.get('level') in ('atp_tour', 'wta_tour', 'atp_tour_bo5', 'wta_tour_bo5') and (g.get('settled') or {}).get('ok')]), settled=SETTLED, hotdog_record=hotdog_rec, serve_record=serve_rec,
                   rows=rows), open(OUT, 'w'), separators=(',', ':'))
    print(f"[tennis watch] {len(rows)} upcoming matches priced, {sum(r['flag'] for r in rows)} flagged, {len(new)} new paper entries; record {rec}; hot favourites {sum(r.get('hot', False) for r in rows)} flagged, {len(new_hot)} new, record {hot_rec}; serve angles {sum(bool(r.get('serve_rule')) for r in rows)} flagged, {len(new_serve)} new")


if __name__ == '__main__':
    main()

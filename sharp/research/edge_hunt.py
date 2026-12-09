#!/usr/bin/env python3
"""Edge hunt across derivative and prop markets (Sean via Kirk, 12/9). Research only: nothing here touches the board.

The logic of the props lane, applied everywhere the odds history has both a Pinnacle price and another venue's price on the same market,
line and side: bet when a venue's all-in price is G or more points better than Pinnacle's no-vig fair, and grade it on the result.

Inputs (pin to one commit so the output reproduces byte for byte)
  CLOSES     data/state/closes.jsonl.gz   the odds history: every venue's last price before the start ('close_implied' = the cost of
                                          taking that side), Pinnacle's no-vig fair ('p_close'), and the graded outcome
  BET_LOG    data/state/bet_log.json      used only to map games to sports
  SCHED_DIR  a folder of data/<sport>/schedule.json files named <sport>.json (also for the sport of each game)
Usage: python3 sharp/research/edge_hunt.py CLOSES BET_LOG SCHED_DIR OUT.json OUT.md

A bet = one (game, market, player, line, side) at one venue group, taken at that group's best price, fees in
  (Kalshi 0.07 x p(1-p), Novig 0.03 x p(1-p), Polymarket per sharp/constants.py; books none). Both prices must be at most 20 minutes old
  at the start, at most 15 minutes apart, and not flagged wide. Prices outside 0.05-0.95 are left out. BetMGM is never bettable and is out.
  A venue's 3-way market (home / draw / away) is never compared with Pinnacle's 2-way price on the same game (a tie loses in one and pushes
  in the other): the first run showed a false +22% on Kalshi 1st-quarter moneylines from exactly that. Pushes count as bets with a 0 return.
Venue groups: 'FD / DK / Caesars' (Sean's books), 'other US books' (Fanatics, BetRivers, theScore), 'Novig', 'Kalshi', 'Polymarket'.
A slice = market family x sport x venue group x side (over / under / all) at one gap threshold G in {1, 2, 3, 4, 6} points.
ROI = mean(won / cost - 1). t is clustered by game.

Three hunts, one bar, one test count
  H1 gap at the close   the venue's last price vs Pinnacle's fair at the same time (above).
  H2 gap an hour out    the same comparison one hour before the start. The file keeps each venue's no-vig probability at T-1h ('p_1h') but
                        not its take price then, so the cost is ESTIMATED as p_1h plus the venue's own margin at the close
                        (close_implied - p_close) plus fees. This is the window the props lane works in; treat H2 as an estimate.
  H3 standing lean      no gap filter: every market x sport x side (over / under / home / away / favourite / underdog), taken at the best
                        all-in price across every bettable venue at the close. This is the "system" question: does the market, Pinnacle
                        included, lean the wrong way on a derivative (for example college 1st-half unders)?

PASS BAR (written before any result was read)
  Time split: TRAIN = games before 2026-11-20, TEST = games from 2026-11-20 on.
  Every slice x threshold with 30+ train bets is one test; all of them are counted and Benjamini-Hochberg runs across them (one-sided p
  from the train t).
  SURVIVOR  train n >= 100 and BH q <= 0.10; TEST n >= 50, ROI > 0 and one-sided p <= 0.10; plateau: train ROI > 0 at the neighbouring
            thresholds too (those with 30+ bets).
  NEAR MISS train t >= 2 with n >= 60, and TEST ROI > 0 on n >= 30, but not a survivor. Worth paper-tracking only.
  Everything else is not reported (the count is)."""
import collections, glob, gzip, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp import constants as C

SPLIT = '2026-11-20'
THR = [1, 2, 3, 4, 6]
GROUPS = {'FD': 'FD / DK / Caesars', 'DK': 'FD / DK / Caesars', 'Caesars': 'FD / DK / Caesars', 'Fanatics': 'other US books', 'BetRivers': 'other US books', 'theScore': 'other US books',
          'Novig': 'Novig', 'Kalshi': 'Kalshi', 'Polymarket': 'Polymarket'}


def family(mk):
    if mk.startswith('prop_'): return 'prop: ' + mk[5:]
    if mk in ('ml', 'spread', 'total'): return 'full game: ' + mk
    for p, name in (('1h_tt', '1st half team total'), ('1q_tt', '1st quarter team total'), ('1p_tt', '1st period team total'), ('tt_', 'team total'),
                    ('1h_', '1st half '), ('1q_', '1st quarter '), ('1p_', '1st period '), ('f5_', 'first 5 innings ')):
        if mk.startswith(p): return name if name.endswith('total') and 'team' in name else (name + mk[len(p):] if not name.endswith('total') else name)
    return mk


def ts(s):
    import datetime as dt
    return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp() if s else None


def sport_map(bet_log, sched_dir):
    S = {}
    for f in sorted(glob.glob(os.path.join(sched_dir, '*.json'))):
        sp = os.path.basename(f)[:-5]
        for k in json.load(open(f)): S[str(k)] = sp
    for r in json.load(open(bet_log))['rows']:
        if r.get('event_id') and r.get('sport'): S.setdefault(str(r['event_id']), r['sport'])
    return S


def load(closes, S):
    pin = {}; pin1 = {}; other = collections.defaultdict(list); three_way = collections.defaultdict(set)
    for l in gzip.open(closes, 'rt'):
        r = json.loads(l)
        if r['side'] == 'draw': three_way[r['venue']].add((str(r['event_id']), r['market']))
        if r.get('void') or (r.get('outcome') is None and not r.get('push')) or r.get('close_flags') or (r.get('close_age_min') is None or r['close_age_min'] > 20): continue
        if r.get('push'): r['outcome'] = None                       # a push returns the stake: kept as a bet with a 0 return
        k = (str(r['event_id']), r['market'], (r.get('participant') or '').lower(), r.get('line'), r['side'])
        if r['venue'] == 'Pinnacle':
            if r.get('p_close') is not None and 0.05 < r['p_close'] < 0.95: pin[k] = (r['p_close'], ts(r['close_ts']))
        elif r['venue'] in GROUPS and r.get('close_implied') and 0.05 < r['close_implied'] < 0.95:
            other[k].append((r['venue'], r['close_implied'], ts(r['close_ts']), r['outcome'], r['et_date'], r.get('p_1h'), r.get('p_close')))
        if r['venue'] == 'Pinnacle' and r.get('p_1h') is not None and 0.05 < r['p_1h'] < 0.95: pin1[k] = r['p_1h']
    bets = []
    for k, L in other.items():
        p = pin.get(k)
        if not p: continue
        best = {}; best1 = {}
        for v, q, t, y, d, q1, pc in L:
            if p[1] is None or t is None or abs(t - p[1]) > 900: continue
            # a 3-way market (home / draw / away, a tie loses) is not the same bet as Pinnacle's 2-way (a tie pushes): never compared
            if ((k[0], k[1]) in three_way[v]) != ((k[0], k[1]) in three_way['Pinnacle']): continue
            c = q + C.exch_fee(v, q, None, routing=False, board=False); g = GROUPS[v]
            if 0.05 < c < 0.95 and (g not in best or c < best[g][0]): best[g] = (c, v, y, d)
            if q1 is not None and pc is not None and k in pin1:
                e = q1 + max(0.0, q - pc); c1 = e + C.exch_fee(v, e, None, routing=False, board=False)
                if 0.05 < c1 < 0.95 and (g not in best1 or c1 < best1[g][0]): best1[g] = (c1, v, y, d)
        for g, (c, v, y, d) in best.items():
            side = k[4] if k[4] in ('over', 'under') else 'all'
            bets.append(dict(hunt='H1 close', event=k[0], sport=S.get(k[0], '?'), fam=family(k[1]), group=g, venue=v, side=side, cost=c, fair=p[0], gap=100 * (p[0] - c), won=int(y or 0), push=y is None, date=d, ret=0.0 if y is None else y / c - 1))
        for g, (c, v, y, d) in best1.items():
            side = k[4] if k[4] in ('over', 'under') else 'all'
            bets.append(dict(hunt='H2 T-1h est.', event=k[0], sport=S.get(k[0], '?'), fam=family(k[1]), group=g, venue=v, side=side, cost=c, fair=pin1[k], gap=100 * (pin1[k] - c), won=int(y or 0), push=y is None, date=d, ret=0.0 if y is None else y / c - 1))
        if best and not k[1].startswith('prop_'):   # H3: game markets only (no player props), best price across every venue
            c, v, y, d = min(best.values(), key=lambda x: x[0])
            sd = k[4] if k[4] in ('over', 'under') else None
            for lab in ([sd] if sd else [k[4], 'favourite' if p[0] > 0.5 else 'underdog']):
                if lab in ('over', 'under', 'home', 'away', 'favourite', 'underdog'):
                    bets.append(dict(hunt='H3 lean', event=k[0], sport=S.get(k[0], '?'), fam=family(k[1]), group='best of all venues', venue=v, side=lab, cost=c, fair=p[0], gap=99.0, won=int(y or 0), push=y is None, date=d, ret=0.0 if y is None else y / c - 1))
    return bets


def stat(L):
    n = len(L)
    if not n: return dict(n=0)
    m = sum(b['ret'] for b in L) / n; G = collections.defaultdict(float)
    for b in L: G[b['event']] += b['ret'] - m
    k = len(G); se = math.sqrt(sum(x * x for x in G.values()) * k / (k - 1)) / n if k > 1 else 0
    t = m / se if se > 0 else None
    return dict(n=n, games=k, record=f"{sum(b['won'] for b in L)}-{n - sum(b['won'] for b in L) - sum(1 for b in L if b.get('push'))}" + (f"-{sum(1 for b in L if b.get('push'))}" if any(b.get('push') for b in L) else ''), roi=round(100 * m, 1), t=round(t, 2) if t is not None else None,
                cost=round(sum(b['cost'] for b in L) / n, 3), gap=round(sum(b['gap'] for b in L) / n, 2))


def p1(t): return 0.5 * math.erfc(t / math.sqrt(2)) if t is not None else 1.0


def main():
    closes, bet_log, sched, outj, outm = sys.argv[1:6]
    S = sport_map(bet_log, sched); bets = load(closes, S)
    slices = collections.defaultdict(list)
    for b in bets:
        if b['gap'] < THR[0]: continue
        for side in ({b['side'], 'all'} if b['hunt'] != 'H3 lean' else {b['side']}):
            for sp in (b['sport'], 'all sports'):
                slices[(b['hunt'], b['fam'], sp, b['group'], side)].append(b)
    tests = []; res = {}
    for key, L in slices.items():
        row = {}
        for g in (THR if key[0] != 'H3 lean' else [0]):
            X = [b for b in L if b['gap'] >= g]; tr = [b for b in X if b['date'] < SPLIT]; te = [b for b in X if b['date'] >= SPLIT]
            if len(tr) < 30: continue
            row[g] = dict(train=stat(tr), test=stat(te), full=stat(X)); tests.append((key, g, p1(row[g]['train']['t'])))
        if row: res[key] = row
    # Benjamini-Hochberg over every slice x threshold with 30+ train bets
    m = len(tests); order = sorted(range(m), key=lambda i: tests[i][2]); q = [1.0] * m; run = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]; run = min(run, tests[i][2] * m / rank); q[i] = run
    for (key, g, p), qq in zip(tests, q): res[key][g]['train']['p'] = float(f'{p:.2e}'); res[key][g]['train']['bh_q'] = round(qq, 4)
    surv, near = [], []
    for key, row in res.items():
        for g, d in row.items():
            tr, te = d['train'], d['test']
            if key[0] == 'H3 lean':                # no threshold to vary: the plateau is the same lean holding in 2+ single sports or at 2+ venues' prices
                nb = [res[k2][0]['train']['roi'] for k2 in res if k2[0] == key[0] and k2[1] == key[1] and k2[4] == key[4] and k2 != key and 0 in res[k2]]
                plateau = sum(1 for r in nb if r > 0) >= 1
            else:
                nb = [row[x]['train']['roi'] for x in THR if x != g and abs(THR.index(x) - THR.index(g)) == 1 and x in row]
                plateau = all(r > 0 for r in nb) and bool(nb)
            test_ok = te.get('n', 0) >= 50 and te['roi'] > 0 and p1(te.get('t')) <= 0.10
            rec = dict(hunt=key[0], family=key[1], sport=key[2], venue_group=key[3], side=key[4], gap=g, train=tr, test=te, full=d['full'], plateau=plateau, neighbours_train_roi=nb,
                       per_week_full=round(d['full']['n'] / 9.0, 1))
            if tr['n'] >= 100 and tr['bh_q'] <= 0.10 and test_ok and plateau: surv.append(rec)
            elif tr['n'] >= 60 and (tr['t'] or 0) >= 2 and te.get('n', 0) >= 30 and te['roi'] > 0: near.append(rec)
    def dedupe(R):
        """Keep one threshold per slice (the best test t), and drop an 'all' row when a specific side or sport of it is already kept."""
        best = {}
        for r in sorted(R, key=lambda r: -(r['test'].get('t') or 0)): best.setdefault((r['hunt'], r['family'], r['sport'], r['venue_group'], r['side']), r)
        return sorted(best.values(), key=lambda r: -(r['test'].get('t') or 0))
    by_fam = collections.Counter(b['fam'] for b in bets if b['hunt'] == 'H1 close'); H1 = [b for b in bets if b['hunt'] == 'H1 close']
    by_hunt = {h: dict(slices=sum(1 for k in res if k[0] == h), tests=sum(1 for t in tests if t[0][0] == h), bh_pass=sum(1 for t, x in zip(tests, q) if t[0][0] == h and x <= 0.10)) for h in ('H1 close', 'H2 T-1h est.', 'H3 lean')}
    out = dict(split=SPLIT, matched_prices=len(H1), games=len({b['event'] for b in H1}), first=min(b['date'] for b in H1), last=max(b['date'] for b in H1), families=len(by_fam), slices=len(res), tests=m, by_hunt=by_hunt,
               h2_matched=sum(1 for b in bets if b['hunt'].startswith('H2')), h2_share_gap_2plus={g: round(sum(1 for b in bets if b['hunt'].startswith('H2') and b['group'] == g and b['gap'] >= 2) / max(1, sum(1 for b in bets if b['hunt'].startswith('H2') and b['group'] == g)), 3) for g in sorted(set(GROUPS.values()))},
               tests_passing_bh=sum(1 for x in q if x <= 0.10), survivors=dedupe(surv), survivors_all_thresholds=len(surv), near_misses=dedupe(near)[:25], near_miss_count=len(dedupe(near)),
               baseline={g: dict(stat([b for b in H1 if b['group'] == g]), share_gap_2plus=round(sum(1 for b in H1 if b['group'] == g and b['gap'] >= 2) / max(1, sum(1 for b in H1 if b['group'] == g)), 3)) for g in sorted(set(GROUPS.values()))},
               coverage={f: n for f, n in by_fam.most_common()}, sports=dict(collections.Counter(b['sport'] for b in H1)))
    json.dump(out, open(outj, 'w'), indent=1, sort_keys=True)
    def line(r):
        tr, te, fu = r['train'], r['test'], r['full']
        return (f"| {r['hunt']} | {r['family']} | {r['sport']} | {r['venue_group']} | {r['side']} | {str(r['gap']) + '+' if r['hunt'] != 'H3 lean' else 'none'} | {tr['n']}: {tr['roi']:+.1f}% (t {tr['t']}, q {tr['bh_q']}) | {te['n']}: {te['roi']:+.1f}% (t {te.get('t')}) | "
                f"{fu['n']}: {fu['record']}, {fu['roi']:+.1f}% | {' / '.join(f'{x:+.0f}%' for x in r['neighbours_train_roi'])} | {fu['cost']} | {r['per_week_full']} |")
    hdr = ['| Hunt | Market | Sport | Venue | Side | Gap, pts | TRAIN n: ROI (t, BH q) | TEST n: ROI (t) | All: n, W-L, ROI | Train ROI at the neighbouring gaps | Mean cost | Bets per week |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    L = [f"{len(H1):,} matched prices on {out['games']:,} games, {out['first']} to {out['last']}; {out['families']} market families. Split at {SPLIT}. "
         f"Slices with 30+ train bets: {len(res):,}; tests counted (slice x gap): {m:,}; passing BH at 10% on TRAIN: {out['tests_passing_bh']}.", '',
         '| Hunt | Slices | Tests | Pass BH on TRAIN |', '|---|---|---|---|'] + [f"| {h} | {v['slices']} | {v['tests']} | {v['bh_pass']} |" for h, v in by_hunt.items()] + ['',
         f"### Survivors ({len(out['survivors'])})", ''] + (hdr + [line(r) for r in out['survivors']] if out['survivors'] else ['None.'])
    L += ['', f"### Near misses worth paper-tracking (top {len(out['near_misses'])} of {out['near_miss_count']} by TEST t)", ''] + (hdr + [line(r) for r in out['near_misses']] if out['near_misses'] else ['None.'])
    L += ['', '### Baseline: every matched price at the close, no gap filter', '', '| Venue group | n | ROI | Share with a 2+ pt gap at the close | Share with a 2+ pt gap an hour out (estimated) |', '|---|---|---|---|---|']
    for g, s in out['baseline'].items():
        if s.get('n'): L.append(f"| {g} | {s['n']:,} | {s['roi']:+.1f}% | {s['share_gap_2plus']:.1%} | {out['h2_share_gap_2plus'].get(g, 0):.1%} |")
    open(outm, 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""DG1 (X For You digest 12-09 #1, Kirk bet-sprint): tennis retirement risk. PAPER / RESEARCH ONLY.

Kalshi settles a match for the opponent when a player retires after the first ball ("wins ... after a ball has been played"), so a
retirement is a full loss on a Kalshi / Novig favourite. The digest's pattern: heavy unexplained money against a big favourite at a
low-tier event, then a medical timeout or retirement.

Pre-registered (12/9 22:5x ET, before any result was read):
  flag   = low tier (Challenger / ITF / qualifying), favourite (higher price at the first pre-start trade) opens at 0.65+, and its price falls
           DRIFT_MIN (0.08) or more from the first trade to the last trade before the scheduled start.
  bar    = flagged matches end in a favourite retirement at 2x+ the rate of unflagged low-tier favourites at 0.65+, with at least 5 flagged
           retirements; below that the flag is noise and stays a display label at most. A flag never changes a stake (paper only).
  second = favourite win rate vs the price at the last pre-start trade, flagged vs unflagged (is the late price already right?).
Inputs: data/tennis/kalshi_hist (markets + trades, parts-aware), data/tennis/results.jsonl (retired flag; who retired = the loser).
Also: how much of the tennis lanes' Challenger losses (bet_log.json, src tennis) came from retirements.
Usage: python3 sharp/research/tennis_retire_risk.py [kalshi_hist_dir] [results.jsonl] [bet_log.json] > out.txt"""
import collections, datetime as dt, gzip, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
FAV_MIN, DRIFT_MIN, CUT_MIN = 0.65, 0.08, 30


def norm(s): return re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()).strip()
def last(s): p = norm(s).split(); return p[-1] if p else ''
def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')[:25] if '.' not in s else s.replace('Z', '+00:00'))


def level_of(series, tournament='', rnd=''):
    tn = (tournament or '').lower(); rd = (rnd or '').lower()
    if 'qualif' in rd or 'qualification' in tn: return 'Qualifying'
    if 'CHALLENGER' in series or 'challenger' in tn: return 'Challenger'
    if 'itf' in tn: return 'ITF'
    return 'Main'


def gz_lines(path):
    from sharp.gzlines import lines
    yield from lines(path)


def load_results(path):
    R = collections.defaultdict(list)
    for l in open(path):
        try: r = json.loads(l)
        except Exception: continue
        if not r.get('start') or not r.get('p1') or not r.get('p2'): continue
        R[frozenset((last(r['p1']), last(r['p2'])))].append(r)
    return R


def find_result(R, a, b, when):
    best = None
    for r in R.get(frozenset((last(a), last(b))), []):
        try: dh = abs((ts(r['start'].replace('Z', ':00Z') if len(r['start']) == 17 else r['start']) - when).total_seconds()) / 3600
        except Exception: continue
        if dh <= 36 and (best is None or dh < best[0]): best = (dh, r)
    return best[1] if best else None


def matches(kdir):
    """event_ticker -> {start, series, rules, players: {ticker: name}, result: {ticker: yes/no}}"""
    E = {}
    for l in gz_lines(os.path.join(kdir, 'markets.jsonl.gz')):
        try: m = json.loads(l)
        except Exception: continue
        ev = m.get('event_ticker') or ''
        if not ev.split('-')[0].endswith('MATCH') or 'EXACT' in ev: continue
        e = E.setdefault(ev, dict(series=ev.split('-')[0], start=m.get('occurrence_datetime') or m.get('expected_expiration_time'), players={}, result={}, rules=m.get('rules_primary') or ''))
        e['players'][m['ticker']] = m.get('yes_sub_title'); e['result'][m['ticker']] = m.get('result')
    return {k: v for k, v in E.items() if len(v['players']) == 2 and v['start']}


def paths(kdir, E):
    """ticker -> sorted [(ts, yes price, contracts)] for trades before the Kalshi scheduled time (the cut is tightened per match later)"""
    start = {t: ts(e['start']) for e in E.values() for t in e['players']}
    P = collections.defaultdict(list)
    for l in gz_lines(os.path.join(kdir, 'trades.jsonl.gz')):      # parts-aware (trades_parts/ then the live file)
        try: t = json.loads(l)
        except Exception: continue
        k = t.get('ticker'); st = start.get(k)
        if st is None or not t.get('ts') or t.get('yes') is None: continue
        w = ts(t['ts'])
        if w < st: P[k].append((w, t['yes'], t.get('n') or 0))
    for k in P: P[k].sort()
    return P


def window(L, cut):
    """first / last price and volume of trades before cut"""
    L = [x for x in L if x[0] < cut]
    if not L: return None
    return dict(first=L[0][1], last=L[-1][1], vol=sum(x[2] for x in L), late=sum(x[2] for x in L if (cut - x[0]).total_seconds() <= 3 * 3600))


def analyse(kdir, results_path):
    E = matches(kdir); P = paths(kdir, E); R = load_results(results_path)
    rows = []
    for ev, e in E.items():
        tk = list(e['players'])
        if not all(P.get(t) for t in tk): continue
        k0 = ts(e['start'])
        res = find_result(R, e['players'][tk[0]], e['players'][tk[1]], k0)
        if res is None or res.get('walkover'): continue
        # leakage guard: Kalshi's scheduled time is often after the real start, so cut at the earlier of it and the results feed's
        # start, minus CUT_MIN; a match with no trade before the cut is dropped
        try: rs = ts(res['start'].replace('Z', ':00Z') if len(res['start']) == 17 else res['start'])
        except Exception: continue
        cut = min(k0, rs) - dt.timedelta(minutes=CUT_MIN)
        W = {t: window(P[t], cut) for t in tk}
        if not all(W.values()): continue
        fav = max(tk, key=lambda t: W[t]['first']); dog = [t for t in tk if t != fav][0]
        o, c = W[fav]['first'], W[fav]['last']
        fav_won = e['result'][fav] == 'yes' if e['result'][fav] in ('yes', 'no') else None
        if fav_won is None: continue
        retired = bool(res.get('retired'))
        lvl = level_of(e['series'], res.get('tournament'), res.get('round'))
        rows.append(dict(ev=ev, level=lvl, fav=e['players'][fav], open=o, last=c, drift=round(o - c, 3), vol=W[fav]['vol'] + W[dog]['vol'],
                         late=W[fav]['late'] + W[dog]['late'], fav_won=fav_won, retired=retired, fav_retired=retired and not fav_won,
                         dog_retired=retired and fav_won, flag=lvl != 'Main' and o >= FAV_MIN and o - c >= DRIFT_MIN))
    return rows


def table(rows, title):
    out = [f'### {title}', '', '| Group | n | fav retired | rate | dog retired | fav win % | avg last price | ROI backing fav at last price |', '|---|---|---|---|---|---|---|---|']
    def line(name, L):
        if not L: return f'| {name} | 0 | | | | | | |'
        n = len(L); fr = sum(r['fav_retired'] for r in L); dr = sum(r['dog_retired'] for r in L); w = sum(r['fav_won'] for r in L)
        pl = sum((1 - r['last']) / r['last'] if r['fav_won'] else -1 for r in L)
        return f"| {name} | {n} | {fr} | {100 * fr / n:.1f}% | {dr} | {100 * w / n:.1f}% | {sum(r['last'] for r in L) / n:.3f} | {100 * pl / n:+.1f}% |"
    low = [r for r in rows if r['level'] != 'Main' and r['open'] >= FAV_MIN]
    out.append(line('FLAGGED (low tier, fav 0.65+, fell 8c+)', [r for r in low if r['flag']]))
    out.append(line('low tier fav 0.65+, not flagged', [r for r in low if not r['flag']]))
    for a, b in ((-1, 0.0), (0.0, 0.04), (0.04, 0.08), (0.08, 0.15), (0.15, 1)):
        out.append(line(f'  low tier, drift {a:+.2f} to {b:+.2f}', [r for r in low if a <= r['drift'] < b]))
    out.append(line('Main draw fav 0.65+ (all drifts)', [r for r in rows if r['level'] == 'Main' and r['open'] >= FAV_MIN]))
    out.append(line('Main draw fav 0.65+, fell 8c+', [r for r in rows if r['level'] == 'Main' and r['open'] >= FAV_MIN and r['drift'] >= DRIFT_MIN]))
    return out


def lane_retirements(bet_log, results_path):
    """Tennis lanes' graded rows: how many and how many units came from matches that ended in a retirement, by level."""
    R = load_results(results_path); rows = json.load(open(bet_log))['rows']
    S = collections.defaultdict(lambda: collections.Counter())
    for b in rows:
        if b.get('src') != 'tennis' or b.get('won') not in (0, 1, 0.5) or b.get('units') is None: continue
        g = b.get('game') or ''
        if ' vs ' not in g: continue
        a, c = g.split(' vs ', 1)
        try: when = ts(b['start'].replace('Z', ':00Z') if len(b['start']) == 17 else b['start'])
        except Exception: continue
        res = find_result(R, a, c, when)
        lvl = level_of('', (res or {}).get('tournament'), (res or {}).get('round')) if res else 'unmatched'
        k = (b.get('rule'), lvl); s = S[k]
        s['n'] += 1; s['units'] += b['units']
        if res and res.get('retired'):
            s['ret_n'] += 1; s['ret_units'] += b['units']; s['ret_lost'] += b['won'] == 0
    out = ['### Tennis lanes: graded rows in matches that ended in a retirement', '', '| Lane | Level | n | units | in retirements | units there | lost there | units without retirements |', '|---|---|---|---|---|---|---|---|']
    for (rule, lvl), s in sorted(S.items(), key=lambda x: (str(x[0][0]), x[0][1])):
        out.append(f"| {rule} | {lvl} | {s['n']} | {s['units']:+.2f} | {s['ret_n']} | {s['ret_units']:+.2f} | {s['ret_lost']} | {s['units'] - s['ret_units']:+.2f} |")
    tot = collections.Counter()
    for (rule, lvl), s in S.items():
        if lvl == 'Challenger':
            for k in ('n', 'units', 'ret_n', 'ret_units'): tot[k] += s[k]
    out.append(''); out.append(f"Challenger, all tennis lanes: n {tot['n']}, {tot['units']:+.2f}u; {tot['ret_n']} rows in retirements, {tot['ret_units']:+.2f}u of it.")
    return out


def main(argv):
    kdir = argv[1] if len(argv) > 1 else os.path.join(ROOT, 'data', 'tennis', 'kalshi_hist')
    rp = argv[2] if len(argv) > 2 else os.path.join(ROOT, 'data', 'tennis', 'results.jsonl')
    bl = argv[3] if len(argv) > 3 else os.path.join(ROOT, 'data', 'state', 'bet_log.json')
    rows = analyse(kdir, rp)
    low = [r for r in rows if r['level'] != 'Main' and r['open'] >= FAV_MIN]
    fl = [r for r in low if r['flag']]; nf = [r for r in low if not r['flag']]
    rf = sum(r['fav_retired'] for r in fl) / max(1, len(fl)); rn = sum(r['fav_retired'] for r in nf) / max(1, len(nf))
    verdict = 'PASS' if (sum(r['fav_retired'] for r in fl) >= 5 and rf >= 2 * rn) else 'FAIL'
    print(f'# Tennis retirement risk (DG1), Kalshi match markets joined to results: {len(rows)} matches, {len(low)} low-tier favourites at 0.65+\n')
    print(f'Pre-registered bar: flagged favourite-retirement rate {100 * rf:.1f}% vs unflagged {100 * rn:.1f}% '
          f"(ratio {rf / rn if rn else float('inf'):.2f}x), flagged retirements {sum(r['fav_retired'] for r in fl)} -> {verdict}\n")
    print('\n'.join(table(rows, 'Favourite outcomes by pre-start drift')))
    print()
    print('\n'.join(lane_retirements(bl, rp)))
    json.dump(rows, open(os.environ.get('RETIRE_ROWS', '/dev/null'), 'w'))
    return verdict


if __name__ == '__main__':
    main(sys.argv)

#!/usr/bin/env python3
"""Review of the prop news log (sharp/prop_news_log.py). READ-ONLY: prints splits, changes nothing.
Pre-set bars (workspace research/process/INJURY_NEWS_PROPS_2026-12-19.md section 3, set before any forward data):
  NBA: review when the live prop lanes have 60 graded bets on players listed QUESTIONABLE at the flag, or at the All-Star break
       (ALLSTAR_BREAK). A gate is only PROPOSED (to Sean) if Questionable rows are worse than -10% ROI AND at least 10 points below the
       rest of the same lanes. Minutes-restriction tags (ESPN notes) use the same bar.
  NHL: review at 100 graded flagged rows; splits by the goalie status at the flag (Confirmed vs anything else) and by whether the
       projected goalie actually started.
ROI is 1u flat at the flagged price (the lane logs' own grades: won 1 / 0 / 0.5; voids left out).
Usage: python3 sharp/prop_news_review.py [--all-lanes]"""
import datetime as dt, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT)
from sharp.prop_news_log import LANE_FILES, load, nm, lane_of

ALLSTAR_BREAK = '2027-02-12'     # NBA 2026-27 All-Star break starts (approx; review on or after this date regardless of count)
Q_BAR_N, NHL_BAR_N = 60, 100
GATE_ROI, GATE_GAP = -10.0, 10.0


def grades(root=ROOT):
    g = {}
    for fn in LANE_FILES:
        for r in load(os.path.join(root, 'data', 'state', fn)):
            if r.get('key') and r.get('won') in (0, 0.5, 1) and r.get('price'): g[r['key']] = r
    return g


def profit(r): return (r['price'] - 1) if r['won'] == 1 else -1.0 if r['won'] == 0 else 0.0


def roi(rows):
    return (len(rows), round(100 * sum(profit(r) for r in rows) / len(rows), 1) if rows else None)


def live_lanes():
    try:
        from sharp.lane_tiers import LIVE_LANES
        return set(LIVE_LANES)
    except Exception: return set()


def fmt(lbl, nr): return f'{lbl}: {nr[0]} bets, ROI ' + (f'{nr[1]:+.1f}%' if nr[1] is not None else 'n/a')


def gate_verdict(q, rest):
    """(proposed?, words). Proposed only when Q ROI < -10% and Q ROI <= rest - 10 points."""
    if q[1] is None or rest[1] is None: return False, 'not enough rows'
    ok = q[1] < GATE_ROI and q[1] <= rest[1] - GATE_GAP
    return ok, ('PROPOSE a gate to Sean (both bars met)' if ok else 'no gate (bar not met)')


def nba_section(recs, G, live, today, all_lanes=False):
    out = []
    F = [(x, G[x['key']]) for x in recs if x.get('kind') == 'nba_flag' and x.get('key') in G]
    lanes = sorted({x['lane'] for x, _ in F if all_lanes or x['lane'] in live})
    out.append(f'NBA flags logged {sum(1 for x in recs if x.get("kind") == "nba_flag")}, graded {len(F)}')
    # pooled live lanes: one bet per game / player / market (a bet in two lanes counted once)
    seen, pool = set(), []
    for x, g in F:
        if x['lane'] in live:
            k = (x.get('espn') or x.get('game'), nm(x.get('player')), x.get('market'))
            if k not in seen: seen.add(k); pool.append((x, g))
    q = [g for x, g in pool if x.get('own_status') == 'Questionable']; rest = [g for x, g in pool if x.get('own_status') not in (None, 'Questionable')]   # unknown status (no report / no team) left out
    nq, nr = roi(q), roi(rest)
    due = len(q) >= Q_BAR_N or today >= ALLSTAR_BREAK
    out.append(f'LIVE lanes pooled ({len(pool)} bets). Review due: {"YES" if due else "not yet"} ({len(q)}/{Q_BAR_N} Questionable bets; All-Star break {ALLSTAR_BREAK})')
    out.append('  ' + fmt('Questionable at flag', nq)); out.append('  ' + fmt('everyone else', nr))
    out.append('  verdict: ' + (gate_verdict(nq, nr)[1] if due else 'too early (no verdict before the bar)'))
    mt = [g for x, g in pool if x.get('min_tag')]; mr = [g for x, g in pool if not x.get('min_tag')]
    out.append('  ' + fmt('ESPN note mentions minutes limit / limited', roi(mt)) + ' | ' + fmt('no such note', roi(mr)))
    for lane in lanes:
        L = [(x, g) for x, g in F if x['lane'] == lane]
        out.append(f'  lane {lane}{" (LIVE)" if lane in live else ""}:')
        for st in ('Questionable', 'Probable', 'Available', 'not listed'):
            R = [g for x, g in L if x.get('own_status') == st]
            if R: out.append('    ' + fmt(f'own status {st}', roi(R)))
        for lbl, f in (('0 teammates Out/Doubtful', lambda x: x.get('teammates_out') == 0), ('1', lambda x: x.get('teammates_out') == 1),
                       ('2+', lambda x: (x.get('teammates_out') or 0) >= 2)):
            R = [g for x, g in L if x.get('teammates_out') is not None and f(x)]
            if R: out.append('    ' + fmt(f'teammates out {lbl}', roi(R)))
        miss = sum(1 for x, _ in L if x.get('report_error') or x.get('own_status') is None)
        if miss: out.append(f'    rows with no report / no team match: {miss}')
    return out


def nhl_section(recs, G, live, all_lanes=False):
    out = []
    res = {x['espn']: x for x in recs if x.get('kind') == 'nhl_result'}
    F = [(x, G[x['key']]) for x in recs if x.get('kind') == 'nhl_flag' and x.get('key') in G]
    out.append(f'NHL flags logged {sum(1 for x in recs if x.get("kind") == "nhl_flag")}, graded {len(F)}. Review due: '
               f'{"YES" if len(F) >= NHL_BAR_N else "not yet"} ({len(F)}/{NHL_BAR_N})')
    def both_conf(x): return x.get('away_goalie_status') == 'Confirmed' and x.get('home_goalie_status') == 'Confirmed'
    def projected_started(x):
        r = res.get(x.get('espn'))
        if not r: return None
        starters = {nm(v.get('starter')) for v in (r.get('teams') or {}).values()}
        proj = [nm(x.get('away_goalie')), nm(x.get('home_goalie'))]
        # RotoWire may abbreviate a first name ('U. Luukkonen'): match on the last name when the full name misses
        def hit(p): return p in starters or any(s.endswith(p.split('.')[-1]) for s in starters if p)
        return all(hit(p) for p in proj if p)
    for lane in sorted({x['lane'] for x, _ in F}):      # every NHL prop lane (saves / SOG are paper but matter most)
        L = [(x, g) for x, g in F if x['lane'] == lane]
        out.append(f'  lane {lane}{" (LIVE)" if lane in live else ""}:')
        out.append('    ' + fmt('both goalies Confirmed at flag', roi([g for x, g in L if both_conf(x)])))
        out.append('    ' + fmt('a goalie not Confirmed (Expected / other / missing)', roi([g for x, g in L if not both_conf(x)])))
        if lane.startswith('nhl_saves') or any(x.get('market') == 'player_total_saves' for x, _ in L):
            own = [(x, g) for x, g in L if x.get('market') == 'player_total_saves']
            def own_st(x):
                p = nm(x.get('player'))
                return x.get('away_goalie_status') if nm(x.get('away_goalie')) == p else x.get('home_goalie_status') if nm(x.get('home_goalie')) == p else 'not projected'
            for st in sorted({own_st(x) or 'missing' for x, _ in own}):
                out.append('    ' + fmt(f'saves: own goalie status {st}', roi([g for x, g in own if (own_st(x) or 'missing') == st])))
        ps = [(projected_started(x), g) for x, g in L]
        out.append('    ' + fmt('projected goalies both started', roi([g for p, g in ps if p is True])) + ' | ' +
                   fmt('a projected goalie did not start', roi([g for p, g in ps if p is False])))
    return out


def main(argv=sys.argv[1:], root=ROOT, today=None):
    recs = load(os.path.join(root, 'data', 'state', 'prop_news_log.jsonl'))
    G = grades(root); live = live_lanes(); today = today or dt.date.today().isoformat()
    lines = [f'Prop news log review ({len(recs)} records). Read-only; no gate exists until Sean approves one.']
    lines += nba_section(recs, G, live, today, '--all-lanes' in argv)
    lines += nhl_section(recs, G, live, '--all-lanes' in argv)
    print('\n'.join(lines))
    return lines


if __name__ == '__main__':
    main()

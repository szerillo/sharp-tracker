#!/usr/bin/env python3
"""12/9 lane reset, part 5 (Sean via Kirk): NHL props split into four rules (saves under, saves over, SOG under, SOG over), each with its
forward record (n, ROI at our price, 95% CI, CLV vs Pinnacle) and its multi-season backtest at US books; plus other profitable prop flags
from the backtest cells as candidate rules, PAPER ONLY. Props keep CLV vs Pinnacle as a primary check (Sean, Dec 8).

Forward: data/state/props_paper.jsonl (price = book decimal at the flag; clv = the row's CLV vs Pinnacle's closing no-vig, as logged).
The live scanner only flags UNDERS, so the two over rules have no forward rows; they are new paper rules with a backtest only.
Backtest: data/research/props_<sport>.json 'B <market> | price gap <side>' cells, US books only (FD, DK, Caesars): n and ROI per book, pooled
here weighted by bets (labelled derived; the cells carry no per-bet prices, so no CI). Season columns in those cells pool every book.
Candidates: any backtest cell with pooled US-book ROI > 0 on 200+ bets and positive in at least 3 of its seasons (season columns, all books).
Usage: python3 sharp/research/props_split.py PROPS_PAPER RESEARCH_DIR OUT.json OUT.md"""
import os, sys, re, json, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp.research.lane_stats import record, fmt

US = ('FD', 'DK', 'Caesars')
SPLIT = [('saves under', 'player_total_saves', 'under'), ('saves over', 'player_total_saves', 'over'),
         ('SOG under', 'player_shots_on_goal', 'under'), ('SOG over', 'player_shots_on_goal', 'over')]


def us_pool(cell):
    n = 0; s = 0.0; per = {}
    for bk, bv in (cell.get('books') or {}).items():
        if bk not in US: continue
        m = re.match(r'(\d+)-(\d+) ([+-][\d.]+)%', bv)
        if m: nn = int(m.group(1)) + int(m.group(2)); n += nn; s += nn * float(m.group(3)); per[bk] = bv
    return n, (round(s / n, 1) if n else None), per


def pos_seasons(cell):
    v = [float(re.search(r'([+-][\d.]+)%', x).group(1)) for x in (cell.get('seasons') or {}).values() if re.search(r'([+-][\d.]+)%', x)]
    return sum(1 for x in v if x > 0), len(v)


def main(argv):
    pp, rd, oj, om = argv[:4]
    P = [json.loads(l) for l in open(pp)]
    NHL = json.load(open(os.path.join(rd, 'props_nhl.json')))
    out = dict(nhl_split=[], candidates=[])
    md = ['## Part 5: NHL props split, and prop candidates (paper only)', '',
          'Forward = the live scanner\'s graded rows at our book price; CLV = vs Pinnacle\'s closing no-vig (as logged). Backtest = multi-season '
          'price-gap cells at FD, DK and Caesars, pooled by bets (derived; no per-bet prices, so no CI).', '',
          '| Rule | Forward record | CLV vs Pinnacle (mean, n, beat) | Backtest, US books | Call |', '|---|---|---|---|---|']
    for name, mk, side in SPLIT:
        F = [dict(price=1 / p['price'], won=p['won'], event_id=p.get('odds_id'), clv=p.get('clv')) for p in P if p['sport'] == 'nhl' and p['market'] == mk
             and p.get('side', 'under') == side and p.get('won') in (0, 1, 0.5)]
        rec = record(F, cluster='event_id'); cl = [f['clv'] for f in F if f.get('clv') is not None]
        clv = dict(n=len(cl), mean=round(sum(cl) / len(cl), 2) if cl else None, beat=sum(1 for c in cl if c > 0))
        cell = NHL.get(f'B {mk} | price gap {side}') or {}
        n, roi, per = us_pool(cell); ps = pos_seasons(cell)
        call = 'paper (props are paper from 12/9)' + ('' if F else '; new rule, no forward rows: the scanner flags unders only')
        out['nhl_split'].append(dict(rule=name, market=mk, side=side, forward=rec, clv=clv, backtest_us=dict(n=n, roi=roi, books=per, seasons=cell.get('seasons'), positive_seasons=ps), call=call))
        md.append(f"| NHL {name} | {fmt(rec)} | {clv['mean'] if clv['mean'] is not None else 'n/a'} pts, n {clv['n']}, beat {clv['beat']} | "
                  f"{n} bets, {'' if roi is None else f'{roi:+.1f}%'} ({', '.join(f'{k} {v}' for k, v in per.items())}); seasons positive {ps[0]} of {ps[1]} | {call} |")
    md += ['', '### Other prop flags that backtest profitably (candidate rules, paper only)', '',
           '| Sport | Cell | US-book bets | US-book ROI (derived) | Seasons positive (all books) |', '|---|---|---|---|---|']
    for f in sorted(glob.glob(os.path.join(rd, 'props_*.json'))):
        sp = os.path.basename(f)[6:-5]
        try: D = json.load(open(f))
        except Exception: continue
        if not isinstance(D, dict): continue
        for k, cell in D.items():
            if not k.startswith('B ') or not isinstance(cell, dict): continue
            n, roi, per = us_pool(cell); ps = pos_seasons(cell)
            if n >= 200 and roi is not None and roi > 0 and ps[0] >= 3:
                out['candidates'].append(dict(sport=sp, cell=k, n=n, roi=roi, books=per, positive_seasons=ps))
    for c in sorted(out['candidates'], key=lambda c: -c['roi']):
        md.append(f"| {c['sport']} | {c['cell'][2:].replace(' | ', ', ')} | {c['n']} | {c['roi']:+.1f}% | {c['positive_seasons'][0]} of {c['positive_seasons'][1]} |")
    md += ['', 'None of these is a bet. They are paper candidates; each needs its own forward record before any promotion.', '']
    json.dump(out, open(oj, 'w'), indent=1)
    open(om, 'w').write('\n'.join(md) + '\n'); print('\n'.join(md))


if __name__ == '__main__':
    main(sys.argv[1:])

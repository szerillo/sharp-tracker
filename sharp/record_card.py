#!/usr/bin/env python3
"""Lane record card (12/9; F5 / RD7 / BH9, brief tools/claude_push/prompts/td_record_card_1209.txt; Kirk bet-sprint, local branch).

Per lane, from data/state/bet_log.json, every number at OUR price with Sean's flat-1u rule (sharp/research/lane_stats.flat1: a favourite is
bet to win 1u, even or plus money risks 1u; pushes 0 / 0):
  record        n, W-L-P, units, ROI, win %, max drawdown, running-units series (by start time)
  z             z = units / sd(units) under the null that the true win chance equals our price (each bet then has mean 0 and
                variance p * win^2 + (1 - p) * risk^2). Shown beside ROI so +ROI on 40 bets reads as noise.
  held out      rows from the lane's first real-money row on (size > 0 and board_status 'bet'); lanes never bet use the last 8 weeks.
                Same stats on that span (the page shades it).
  calibration   implied probability at our price vs actual hit rate, 5-point buckets, n per bucket; buckets under 30 are greyed, not called.
  baseline      the same sport and bet type over the same held-out span WITHOUT the lane's filter: every other graded bet_log row
                (watch rows included) at its logged price, one per game / market / side. Lane vs baseline ROI; a lane that doesn't beat
                its baseline gets 'no edge over baseline' (display only; nothing changes a tier, cap or size).
Writes data/state/record_card.json. Usage: python3 sharp/record_card.py [bet_log.json] [out.json]"""
import collections, datetime as dt, json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT)
from sharp.research.lane_stats import flat1
from sharp.lane_tiers import lane_of, LIVE_LANES

OOS_WEEKS = 8; CAL_MIN = 30; BUCKET = 0.05


def graded(r): return r.get('won') in (0, 1, 0.5) and isinstance(r.get('price'), (int, float)) and 0 < r['price'] < 1


def zscore(rows):
    """(z, n) under 'true chance = our price'."""
    s = v = 0.0; n = 0
    for r in rows:
        p = r['price']; x = flat1(p, r['won'])
        if x is None or x == (0.0, 0.0): continue
        win = 1.0 if p > 0.5 else (1 - p) / p; risk = p / (1 - p) if p > 0.5 else 1.0
        s += x[0]; v += p * win * win + (1 - p) * risk * risk; n += 1
    return (round(s / math.sqrt(v), 2) if v > 0 else None), n


def stats(rows):
    rows = sorted((r for r in rows if graded(r)), key=lambda r: (r.get('start') or '', r.get('id') or ''))
    X = [flat1(r['price'], r['won']) for r in rows]
    units = sum(x[0] for x in X); risk = sum(x[1] for x in X)
    run = []; peak = cur = 0.0; dd = 0.0
    for r, x in zip(rows, X):
        cur += x[0]; peak = max(peak, cur); dd = min(dd, cur - peak); run.append([(r.get('start') or '')[:10], round(cur, 3)])
    w = sum(1 for r in rows if r['won'] == 1); l = sum(1 for r in rows if r['won'] == 0); p = sum(1 for r in rows if r['won'] == 0.5)
    z, zn = zscore(rows)
    return dict(n=len(rows), w=w, l=l, p=p, units=round(units, 2), roi=round(100 * units / risk, 1) if risk else None,
                win_pct=round(100 * w / (w + l), 1) if w + l else None, max_dd=round(dd, 2), z=z, z_n=zn, running=run)


def calibration(rows):
    B = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        if not graded(r) or r['won'] == 0.5: continue
        b = min(int(r['price'] / BUCKET), int(1 / BUCKET) - 1); B[b][0] += 1; B[b][1] += r['won'] == 1
    return [dict(bucket=f'{int(100 * b * BUCKET)}-{int(100 * (b + 1) * BUCKET)}%', n=n, implied=None, hit=round(100 * h / n, 1), called=n >= CAL_MIN)
            for b, (n, h) in sorted(B.items())] if B else []


def _cal_implied(rows):
    """mean implied probability per bucket (filled separately so calibration() stays a pure count)"""
    S = collections.defaultdict(list)
    for r in rows:
        if graded(r) and r['won'] != 0.5: S[min(int(r['price'] / BUCKET), int(1 / BUCKET) - 1)].append(r['price'])
    return {f'{int(100 * b * BUCKET)}-{int(100 * (b + 1) * BUCKET)}%': round(100 * sum(v) / len(v), 1) for b, v in S.items()}


def oos_start(lane_rows, built):
    bet = sorted((r.get('start') or '') for r in lane_rows if (r.get('size') or 0) > 0 and r.get('board_status') == 'bet' and r.get('start'))
    if bet: return bet[0], 'first real-money row'
    t = dt.datetime.fromisoformat(built.replace('Z', '+00:00')) - dt.timedelta(weeks=OOS_WEEKS)
    return t.strftime('%Y-%m-%dT%H:%M:%SZ'), f'never bet: last {OOS_WEEKS} weeks'


def baseline(all_rows, lane, lane_rows, since):
    kinds = {(r.get('sport'), r.get('bet_type') or r.get('market')) for r in lane_rows}
    mine = {(r.get('event_id'), r.get('market'), r.get('side')) for r in lane_rows}
    seen = set(); out = []
    for r in all_rows:
        if lane_of(r) == lane or not graded(r) or (r.get('start') or '') < since: continue
        if (r.get('sport'), r.get('bet_type') or r.get('market')) not in kinds: continue
        k = (r.get('event_id'), r.get('market'), r.get('side'))
        if k in seen or k in mine: continue
        seen.add(k); out.append(r)
    return out


def build(bl):
    rows = bl['rows']; built = bl.get('built') or dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    by = collections.defaultdict(list)
    for r in rows:
        if r.get('src') == 'watch' or r.get('cat') == 'watch': continue
        ln = lane_of(r)
        if ln: by[ln].append(r)
    cards = []
    for lane, L in sorted(by.items()):
        if not any(graded(r) for r in L): continue
        since, why = oos_start(L, built)
        held = [r for r in L if (r.get('start') or '') >= since]
        base = baseline(rows, lane, held, since)
        allst, hst, bst = stats(L), stats(held), stats(base)
        cal = calibration(L); imp = _cal_implied(L)
        for c in cal: c['implied'] = imp.get(c['bucket'])
        flag = None
        if hst['n'] and bst['n'] and hst['roi'] is not None and bst['roi'] is not None and hst['roi'] <= bst['roi']: flag = 'no edge over baseline'
        cards.append(dict(lane=lane, live=lane in LIVE_LANES, all=allst, held_out=dict(since=since, why=why, **hst),
                          baseline=dict(what='same sport + bet type, same span, without the lane filter', **{k: v for k, v in bst.items() if k != 'running'}),
                          flag=flag, calibration=cal))
    cards.sort(key=lambda c: (not c['live'], -c['all']['n']))
    return dict(built=built, source='data/state/bet_log.json', rule='flat 1u at our price (favourite to win 1u, else risk 1u); pushes 0/0',
                z_rule='z = units / sd under true chance = our price', cards=cards)


def main(argv):
    src = argv[1] if len(argv) > 1 else os.path.join(ROOT, 'data', 'state', 'bet_log.json')
    dst = argv[2] if len(argv) > 2 else os.path.join(ROOT, 'data', 'state', 'record_card.json')
    out = build(json.load(open(src)))
    json.dump(out, open(dst, 'w'), indent=1)
    print(f"[record_card] {len(out['cards'])} lanes ({sum(c['live'] for c in out['cards'])} live) -> {dst}")


if __name__ == '__main__':
    main(sys.argv)

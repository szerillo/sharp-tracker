#!/usr/bin/env python3
"""12/18 noise check for the sharp-row backfill (research/process/SHARP_BACKFILL_2026-12-18.md). Research only; writes nothing in data/.

Takes today's data/state/bet_log.json as BEFORE. AFTER = the same rows with the game id / sport / side that sharp_backfill now gives the
sharp flags the old build left blank. On both it re-runs, with bet_log.py's own functions, the steps that read the game and side:
sharps against (opp / with), the systems-conflict pass (counted / both_sides / middle), tag_bets, grading from final scores (only rows with
no result yet) and sizing. Then it reports every graded sharp row whose cat / size / voided (excluded or not counted) / result changes,
the tag changes, and records by grade x sport x side (over / under / fav / dog) for real money and paper at 1u flat.
Usage: python3 sharp/research/sharp_backfill_check.py [--json out.json]"""
import os, sys, re, json, copy, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
os.chdir(ROOT)
import sharp.bet_log as BL
import sharp.sharp_live as SL
from sharp import meta_store as MS, sharp_backfill as SB

SD = os.path.join(ROOT, 'data', 'state')
DERIVED = ('tags', 'caution', 'opp', 'with', 'counted', 'conflict_with', 'conflict_desc', 'cancelled_later', 'both_sides', 'middle', 'pair_gap_h', 'position', 'corr_same', 'corr_opp', 'also')


def backfill(rows, S):
    """-> {row id: fields} for p: rows with no event_id that the new build would now place. Same calls bet_log.main makes."""
    meta = MS.load(SL.META)
    try: bf = json.load(open(os.path.join(ROOT, 'data', 'polymarket', '_sharp_meta_backfill.json')))
    except Exception: bf = {}
    P = {}
    for l in open(os.path.join(SD, 'sharp_paper.jsonl')):
        p = json.loads(l); P.setdefault(p['cond'], p)
    BY = SB.index_by_sport(S); out = {}; how = collections.Counter()
    for b in rows:
        if not b['id'].startswith('p:') or b.get('event_id'): continue
        p = P.get(b['id'][2:])
        if not p: how['not in flag log'] += 1; continue
        row = dict(title=(meta.get(p['cond']) or {}).get('title') or (bf.get(p['cond']) or {}).get('title') or '', start=p['start'], side=p['side'], mtype=p['mtype'], bet=p['bet'])
        SL.map_rows([row]); h = 'title' if row.get('event_id') else (SB.resolve(row, p, S, BY) or 'blank')
        how[h] += 1
        if not row.get('event_id'): continue
        ev = str(row['event_id'])
        out[b['id']] = dict(event_id=ev, sport=row.get('sport') or b.get('sport'), side=row.get('side_std'),
                            game=BL.gname(S[ev]) if ev in S and S[ev].get('sport') in BL.FULL_NAME_SPORTS else f"{row.get('away', '')} @ {row.get('home', '')}", how=h)
    return out, how


def conflicts(bets):
    """bet_log.main's systems-conflict pass (11/5, 11/14 rules), copied so it can run on the saved rows."""
    COUNTED = ('system A', 'system B', 'lean C', 'sharp A', 'sharp B', 'sharp C', 'tennis')
    per_ = lambda b: '1h' if b['market'].startswith(('1h_', '1p_', '1s_')) else 'fg'
    fam_ = lambda b: 'sharp' if b['cat'].startswith('sharp') else 'bets'
    lean_ = lambda b: {'home': 1, 'not_away': 1, 'away': -1, 'not_home': -1}.get(b['side'], 0)
    grp_ = collections.defaultdict(list)
    for b in bets:
        if b['cat'] in COUNTED and b.get('event_id'): grp_[(str(b['event_id']), per_(b), fam_(b))].append(b)
    for (_, _, fam), L_ in grp_.items():
        L_.sort(key=lambda b: b.get('flagged') or '')
        for i, b in enumerate(L_):
            for k in L_[:i]:
                if k.get('counted') is False or k['side'] == b['side']: continue
                if str(k.get('market', '')).startswith('prop') or str(b.get('market', '')).startswith('prop') or str(k.get('id', '')).startswith('pr:') or str(b.get('id', '')).startswith('pr:'):
                    pk = lambda x: (str(x.get('player') or x.get('bet') or '').lower().split(' over ')[0].split(' under ')[0].strip(), x.get('line'))
                    if pk(k) != pk(b): continue
                if lean_(k) and lean_(k) == lean_(b): continue
                if k['market'] == b['market'] and {k['side'], b['side']} == {'not_home', 'not_away'}:
                    b.setdefault('middle', []).append(k['id']); k.setdefault('middle', []).append(b['id'])
                elif k['market'] == b['market'] and fam == 'sharp':
                    b.setdefault('both_sides', []).append(k['id']); k.setdefault('both_sides', []).append(b['id'])
                elif k['market'] == b['market'] and b.get('counted') is not False:
                    b['counted'] = False; b['conflict_with'] = k['id']
                elif {k['market'].replace('1h_', ''), b['market'].replace('1h_', '')} == {'ml', 'spread'}:
                    b.setdefault('middle', []).append(k['id']); k.setdefault('middle', []).append(b['id'])


def grade_from_scores(bets, RES):
    """bet_log.main's 11/24 rule: a row still ungraded once its game is final is graded from the score. -> ids newly graded."""
    new = []
    for b in bets:
        if b.get('won') is not None or b.get('excluded') or not b.get('event_id') or not b.get('side'): continue
        r = RES.get(b['event_id']); m = b['market']
        if not r or m.startswith(('1q_', '1p_', 'tt_', 'prop_')) or b['sport'] == 'tennis': continue
        h_, a_ = (r.get('f5_home'), r.get('f5_away')) if m.startswith('1h_') else (r['home_score'], r['away_score'])
        if h_ is None: continue
        base = re.sub(r'^(1h|1q|1p)_', '', m); L = float(b['line'] or 0)
        if base in ('total', 'spread') and b['line'] is None: continue
        mg = (L - (h_ + a_)) if (base == 'total' and b['side'] == 'under') else ((h_ + a_) - L) if base == 'total' else (((h_ - a_) if b['side'] == 'home' else (a_ - h_)) + L) if base == 'spread' else ((h_ - a_) if b['side'] == 'home' else (a_ - h_)) if base == 'ml' else None
        if mg is None: continue
        b['margin'] = round(mg, 1); b['won'] = 1 if mg > 0 else 0 if mg < 0 else 0.5; new.append(b['id'])
    return new


def side_kind(b):
    """over / under / fav / dog for a sharp row (bet text for totals; spread line sign; else price, fee included)."""
    if b['market'] == 'total':
        s = (b.get('side') or (b.get('bet') or '').split(' ')[0]).lower()
        return s if s in ('over', 'under') else '?'
    if b['market'] == 'spread' and b.get('line') is not None:
        num = re.findall(r'[-+]\d+(?:\.\d+)?', b.get('bet') or '')
        if num: return 'fav' if float(num[-1]) < 0 else 'dog'
    p = b.get('price')
    return '?' if p is None else 'fav' if p > 0.5 else 'dog'


def run(bets, S, RES):
    for b in bets:
        for k in DERIVED: b.pop(k, None)
    BL.sharps_against(bets, S)
    conflicts(bets)
    newly = grade_from_scores(bets, RES)
    BL.tag_bets(bets)
    for b in bets:
        if b.get('src') != 'sharp': continue
        sz = BL.size_units(b['cat'], b.get('rule'), b.get('sport'), b.get('flagged'), b.get('start'), b.get('against'), b.get('money_with'))
        b['_size_calc'] = sz
        if b.get('excluded') or b.get('counted') is False: b['units_1u'] = None
        else: b['units_1u'] = BL._flat1(b.get('price'), b.get('won'))
    return newly


def rec(L):
    G = [b for b in L if b.get('won') in (0, 1, 0.5) and b.get('units_1u') is not None and b.get('price') and 0 < b['price'] < 1]
    risk = sum(0 if b['won'] == 0.5 else (1.0 if b['price'] <= 0.5 else b['price'] / (1 - b['price'])) for b in G)
    u = sum(b['units_1u'] for b in G)
    # t of the mean return per unit risked (each bet's units / its risk): how many standard errors the ROI is from zero
    x = [b['units_1u'] / (1.0 if b['price'] <= 0.5 else b['price'] / (1 - b['price'])) for b in G]
    t = None
    if len(x) >= 2:
        m = sum(x) / len(x); sd = (sum((v - m) ** 2 for v in x) / (len(x) - 1)) ** 0.5
        t = round(m / (sd / len(x) ** 0.5), 2) if sd else None
    return dict(n=len(G), w=sum(b['won'] == 1 for b in G), l=sum(b['won'] == 0 for b in G), p=sum(b['won'] == 0.5 for b in G),
                units=round(u, 2), roi=round(100 * u / risk, 1) if risk else None, t=t)


def main():
    raw = json.load(open(os.path.join(SD, 'bet_log.json')))['rows']
    S = BL.schedules()
    RES = {}
    for l in open(os.path.join(SD, 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') == 'final' and r.get('home_score') is not None: RES[r['event_id']] = r
    fills, how = backfill(raw, S)
    before = copy.deepcopy(raw); after = copy.deepcopy(raw)
    for b in after:
        f = fills.get(b['id'])
        if f: b.update({k: v for k, v in f.items() if k != 'how'})
    new_b = run(before, S, RES); new_a = run(after, S, RES)
    B = {b['id']: b for b in before}; A = {b['id']: b for b in after}
    sharp_ids = [b['id'] for b in raw if b.get('src') == 'sharp']
    graded_ids = [i for i in sharp_ids if B[i].get('won') is not None]
    voided = lambda b: bool(b.get('excluded')) or b.get('counted') is False
    ch = collections.Counter(); ex = collections.defaultdict(list)
    for i in sharp_ids:
        b, a = B[i], A[i]
        for k, f in (('cat', lambda x: x['cat']), ('size', lambda x: x['_size_calc']), ('voided', voided), ('result', lambda x: x.get('won')),
                     ('units_1u', lambda x: x.get('units_1u')), ('both_sides label', lambda x: bool(x.get('both_sides'))), ('sharp flag against tag', lambda x: 'sharp flag against' in (x.get('tags') or [])),
                     ('any tags', lambda x: bool(x.get('tags'))), ('opp (sharps on the other side)', lambda x: bool(x.get('opp')))):
            if f(b) != f(a):
                ch[k] += 1; ch[k + (' (graded rows)' if i in graded_ids else ' (open rows)')] += 1
                if len(ex[k]) < 5: ex[k].append(i)
    others = collections.Counter()
    for b in raw:
        if b.get('src') == 'sharp': continue
        i = b['id']; x, y = B[i], A[i]
        if set(x.get('tags') or []) != set(y.get('tags') or []): others['tags changed'] += 1
        if voided(x) != voided(y): others['voided changed'] += 1
        if x.get('won') != y.get('won'): others['result changed'] += 1
        for t in ('sharp flag against', 'sharp flag also'):
            if (t in (x.get('tags') or [])) != (t in (y.get('tags') or [])): others[f"'{t}' tag added/removed"] += 1
    # grade-level ROI before vs after, all sharp rows (real + paper) and real money only
    def grp(D, key):
        g = collections.defaultdict(list)
        for i in sharp_ids:
            b = D[i]; g[key(b)].append(b)
        return {k: rec(v) for k, v in sorted(g.items(), key=lambda kv: str(kv[0]))}
    real = lambda b: (b.get('size') or 0) > 0
    roi_grade = dict(before=grp(B, lambda b: b['cat']), after=grp(A, lambda b: b['cat']))
    tables = {}
    for name, D in (('before', B), ('after', A)):
        tables[name] = dict(
            grade_side=grp(D, lambda b: (b['cat'], side_kind(b))),
            grade_sport_side=grp(D, lambda b: (b['cat'], b.get('sport') or '?', side_kind(b))),
            grade_sport_side_real=grp(D, lambda b: (b['cat'], b.get('sport') or '?', side_kind(b), 'real money' if real(b) else 'paper')),
            side_field=grp(D, lambda b: (b['cat'], b.get('side') if b.get('side') in ('over', 'under') else ('blank' if not b.get('side') else 'team side'))))
    res = dict(fill_how=dict(how), filled=len(fills), sharp_rows=len(sharp_ids), graded_sharp=len(graded_ids),
               newly_graded_from_scores=dict(before=len(new_b), after=len(new_a), sharp_after_only=[i for i in new_a if i not in new_b and i in A and A[i].get('src') == 'sharp']),
               sharp_changes=dict(ch), examples=dict(ex), other_rows=dict(others), roi_grade=roi_grade,
               tables={k: {n: {' | '.join(map(str, kk)): vv for kk, vv in t.items()} for n, t in v.items()} for k, v in tables.items()})
    if '--json' in sys.argv: json.dump(res, open(sys.argv[sys.argv.index('--json') + 1], 'w'), indent=1, default=str)
    print(json.dumps({k: res[k] for k in ('fill_how', 'filled', 'sharp_rows', 'graded_sharp', 'newly_graded_from_scores', 'sharp_changes', 'other_rows', 'roi_grade')}, indent=1, default=str))


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""12/9 scoring for docs/research/DEVIG_DRAW_PREREG_2026-12-09.md (bars fixed there, committed first). Research only.

Test 1: which de-vig method (multiplicative, additive, power, Shin) best predicts results (log loss, Brier) and the Pinnacle close (MAE vs
the method-neutral close target) on our props (NBA threes, NHL SOG, NHL saves; T-60 Pinnacle) and EPL 1X2 (Pinnacle ~6 h out).
Test 2: Lezana: are EPL draws / away wins underpriced? ROI by outcome type at the best DK / FD / Caesars close price, 2021-08 on; plus the
soccer sharp-A flags by the outcome they back.
Usage: python3 sharp/research/devig_draw.py INPUT_DIR OUT_DIR
  INPUT_DIR (all from main 374a481c86): nba_props_t60m.jsonl.gz nba_props.jsonl.gz nhl_props_t60m.jsonl.gz nhl_props.jsonl.gz box_nba.jsonl.gz
  box_nhl.jsonl.gz soccer.jsonl.gz hist_schedule.json espn_teams.json bet_log.json props_paper.jsonl soccer_schedule.json (data/soccer/schedule.json)
Writes OUT_DIR/devig_1209.json + .md and OUT_DIR/lezana_1209.json + .md (deterministic: seed 1209, sorted keys)."""
import os, sys, re, json, math, random, collections, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
from sharp.gzlines import lines
from sharp.props_test import stat, nm, fuzzy

SEED = 1209; BOOT = 2000; METHODS = ('multiplicative', 'additive', 'power', 'shin')
PROP_MK = {'nba': ('player_threes',), 'nhl': ('player_shots_on_goal', 'player_total_saves')}
US = ('draftkings', 'fanduel', 'williamhill_us'); SINCE = '2021-08-01'
TRIALS_BEFORE = 1928          # docs/research/TRIAL_REGISTRY.md running total before this round


def ts(s):
    s = s.replace('Z', '+00:00')
    if re.match(r'.*T\d\d:\d\d\+', s): s = s.replace('+00:00', ':00+00:00')
    return dt.datetime.fromisoformat(s)


# ---------------------------------------------------------------- de-vig
def devig(odds, m):
    q = [1 / o for o in odds]; S = sum(q); n = len(q)
    if m == 'multiplicative': return [x / S for x in q]
    if m == 'additive':
        p = [x - (S - 1) / n for x in q]
        return p if min(p) > 0 else None
    if m == 'power':
        lo, hi = 1.0, 10.0
        for _ in range(200):
            k = (lo + hi) / 2; s = sum(x ** k for x in q)
            if s > 1: lo = k
            else: hi = k
        return [x ** ((lo + hi) / 2) for x in q]
    if m == 'shin':
        def P(z): return [(math.sqrt(z * z + 4 * (1 - z) * x * x / S) - z) / (2 * (1 - z)) for x in q]
        lo, hi = 0.0, 0.4
        for _ in range(200):
            z = (lo + hi) / 2
            if sum(P(z)) > 1: lo = z
            else: hi = z
        return P((lo + hi) / 2)


def all_methods(odds):
    """{method: probs}; if additive goes non-positive, every method is scored as multiplicative for that row (prereg)."""
    out = {m: devig(odds, m) for m in METHODS}
    if out['additive'] is None: return {m: out['multiplicative'] for m in METHODS}, True
    return out, False


def boot_ci(groups, fn, seed=SEED):
    """groups: list of lists of per-row values (one list per game); fn(list of values) -> statistic."""
    rng = random.Random(seed); k = len(groups); st = []
    for _ in range(BOOT):
        s = [v for _ in range(k) for v in groups[rng.randrange(k)]]
        if s: st.append(fn(s))
    st.sort(); return [round(st[int(0.025 * len(st))], 6), round(st[int(0.975 * len(st)) - 1], 6)]


def mean(x): return sum(x) / len(x) if x else None


# ---------------------------------------------------------------- props rows
def props_rows(ind):
    rows = []; drop = collections.Counter()
    for sp in ('nba', 'nhl'):
        BYDAY = collections.defaultdict(list)
        for l in lines(os.path.join(ind, f'box_{sp}.jsonl.gz')):
            try: d = json.loads(l)
            except Exception: continue
            box = {nm(k): dict(v, _name=k) for k, v in d['players'].items()}
            BYDAY[d['start'][:10]].append((box, ts(d['start'])))
        def find_box(d):
            st = ts(d['start']); best = None
            names = {nm(o.get('description')) for b in d.get('bookmakers') or [] for m in b['markets'] for o in m['outcomes'] if o.get('description')}
            for day in sorted({(st + dt.timedelta(days=k)).date().isoformat() for k in (-1, 0, 1)}):
                for box, bst in BYDAY.get(day, []):
                    if abs((bst - st).total_seconds()) > 3600: continue
                    hit = sum(1 for n in names if n in box)
                    if hit >= 3 and (best is None or hit > best[0]): best = (hit, box)
            return best[1] if best else None
        def pin(d):
            P = {}
            for b in d.get('bookmakers') or []:
                if b['key'] != 'pinnacle': continue
                for m in b['markets']:
                    if m['key'] not in PROP_MK[sp]: continue
                    for o in m['outcomes']:
                        if o.get('point') is None or o['name'] not in ('Over', 'Under'): continue
                        P.setdefault((m['key'], nm(o.get('description')), o['point']), {})[o['name'].lower()] = o['price']
                        P[(m['key'], nm(o.get('description')), o['point'])]['_desc'] = o.get('description')
            return P
        CL = {}
        for l in lines(os.path.join(ind, f'{sp}_props.jsonl.gz')):
            try: d = json.loads(l)
            except Exception: continue
            if d.get('snap') and d['snap'] >= d['start']: continue
            for k, v in pin(d).items(): CL[(d['game_id'],) + k] = v          # later snapshots in file order replace earlier ones
        seen = set()
        for l in lines(os.path.join(ind, f'{sp}_props_t60m.jsonl.gz')):
            try: d = json.loads(l)
            except Exception: continue
            if d['game_id'] in seen: continue
            seen.add(d['game_id'])
            P = pin(d)
            if not P: continue
            box = find_box(d)
            if box is None: drop['no box score'] += len(P); continue
            for (mk, pl, ln), v in sorted(P.items(), key=lambda x: (x[0][0], x[0][1], x[0][2])):
                if 'over' not in v or 'under' not in v: drop['one side only'] += 1; continue
                p = box.get(pl) or fuzzy(box, v['_desc'])
                if p is None: drop['player not in box'] += 1; continue
                val = stat(sp, mk, p)
                if val is None: drop['no stat'] += 1; continue
                if val == ln: drop['push'] += 1; continue
                c = CL.get((d['game_id'], mk, pl, ln))
                rows.append(dict(game=d['game_id'], sp=sp, mk=mk, odds=[v['under'], v['over']], y=1 if val < ln else 0,
                                 close=[c['under'], c['over']] if c and 'under' in c and 'over' in c else None))
    return rows, drop


# ---------------------------------------------------------------- soccer rows
def team_index(T):
    idx = {}
    for lg in ('epl',):
        for ab, t in (T.get(lg) or {}).items():
            for k in (t.get('name'), t.get('short'), t.get('loc'), t.get('nick')):
                if k: idx[re.sub(r'[^a-z]', '', k.lower())] = ab
    return idx


def ab_of(name, idx):
    n = re.sub(r'[^a-z]', '', (name or '').lower())
    if n in idx: return idx[n]
    best = None
    for k, v in idx.items():
        if len(k) >= 5 and (k in n or n in k) and (best is None or len(k) > len(best[0])): best = (k, v)
    return best[1] if best else None


def soccer_rows(ind):
    T = json.load(open(os.path.join(ind, 'espn_teams.json'))); idx = team_index(T)
    H = json.load(open(os.path.join(ind, 'hist_schedule.json'))).get('epl') or {}
    HI = collections.defaultdict(list)
    for eid, h in H.items():
        if h.get('hs') is None: continue
        HI[(h['home'], h['away'])].append(h)
    snaps = collections.defaultdict(list)
    for l in lines(os.path.join(ind, 'soccer.jsonl.gz')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('key') != 'soccer_epl' or r['start'] < SINCE: continue
        snaps[r['id']].append(r)
    rows = []; drop = collections.Counter()
    for gid in sorted(snaps):
        S = sorted(snaps[gid], key=lambda r: r['t']); st = ts(S[-1]['start'])
        pre = [r for r in S if ts(r['t']) < st and len((r['books'].get('pinnacle') or {}).get('h2h') or []) == 3]
        if not pre: drop['no Pinnacle 1X2 before the start'] += 1; continue
        win = [r for r in pre if 3 * 3600 <= (st - ts(r['t'])).total_seconds() <= 24 * 3600]
        if not win: drop['no Pinnacle snapshot 3-24 h out'] += 1; continue
        fair = min(win, key=lambda r: (abs((st - ts(r['t'])).total_seconds() - 6 * 3600), r['t']))
        close = pre[-1]
        last = [r for r in S if ts(r['t']) < st][-1]
        ha, aa = ab_of(close['home'], idx), ab_of(close['away'], idx)
        cand = [h for h in HI.get((ha, aa), []) if abs((ts(h['start']) - st).total_seconds()) <= 36 * 3600]
        if not cand: drop['no ESPN result matched'] += 1; continue
        h = cand[0]; y = 0 if h['hs'] > h['as_'] else 1 if h['as_'] > h['hs'] else 2        # odds order [home, away, draw]
        best = []
        for i in range(3):
            ps = [(b, (last['books'].get(b) or {}).get('h2h')) for b in US]
            ps = [(b, v[i]) for b, v in ps if v and len(v) == 3 and v[i]]
            best.append(max(ps, key=lambda x: (x[1], x[0])) if ps else None)
        rows.append(dict(game=gid, start=S[-1]['start'], odds=fair['books']['pinnacle']['h2h'], close=close['books']['pinnacle']['h2h'], y=y, us=best,
                         fair_lead_h=round((st - ts(fair['t'])).total_seconds() / 3600, 2)))
    return rows, drop


# ---------------------------------------------------------------- test 1
def score_devig(rows, kind):
    per = collections.defaultdict(lambda: collections.defaultdict(list)); fallback = 0; nclose = 0
    for r in rows:
        F, fb = all_methods(r['odds']); fallback += fb
        C = None
        if r.get('close'):
            Cm, _ = all_methods(r['close']); C = [mean([Cm[m][i] for m in METHODS]) for i in range(len(r['close']))]; nclose += 1
        for m in METHODS:
            p = F[m]
            if kind == 'props':
                pu = min(max(p[0], 1e-9), 1 - 1e-9)
                ll = -math.log(pu if r['y'] == 1 else 1 - pu); br = (pu - r['y']) ** 2
                ae = abs(p[0] - C[0]) if C else None
            else:
                ll = -math.log(max(p[r['y']], 1e-9)); br = sum((p[i] - (1 if i == r['y'] else 0)) ** 2 for i in range(3))
                ae = mean([abs(p[i] - C[i]) for i in range(3)]) if C else None
            per[m]['ll'].append((r['game'], ll)); per[m]['br'].append((r['game'], br))
            if ae is not None: per[m]['ae'].append((r['game'], ae))
    out = dict(rows=len(rows), games=len({r['game'] for r in rows}), close_rows=nclose, additive_fallback_rows=fallback, methods={})
    base = {k: dict(per['multiplicative'][k]) and [v for _, v in per['multiplicative'][k]] for k in ('ll', 'br', 'ae')}
    for m in METHODS:
        o = {k: round(mean([v for _, v in per[m][k]]), 6) if per[m][k] else None for k in ('ll', 'br', 'ae')}
        if m != 'multiplicative':
            G = collections.defaultdict(list)
            for (g, a), (_, b) in zip(per[m]['ll'], per['multiplicative']['ll']): G[g].append(a - b)
            groups = [G[g] for g in sorted(G)]
            d = mean([x for gl in groups for x in gl]); ci = boot_ci(groups, mean)
            o.update(d_ll=round(d, 6), d_ll_ci=ci, beats=ci[1] < 0)
            Gb = collections.defaultdict(list)
            for (g, a), (_, b) in zip(per[m]['br'], per['multiplicative']['br']): Gb[g].append(a - b)
            o.update(d_brier=round(mean([x for gl in Gb.values() for x in gl]), 6))
        out['methods'][m] = o
    return out


def flips(props_paper, method):
    n = c = 0; ex = []
    for l in open(props_paper):
        p = json.loads(l)
        if p.get('market') not in ('player_threes', 'player_shots_on_goal', 'player_total_saves') or p.get('side', 'under') != 'under': continue
        if not p.get('pin_under') or not p.get('pin_over') or not p.get('price'): continue
        thr = 0.04 if p['market'] == 'player_threes' else 0.02
        fm = devig([p['pin_under'], p['pin_over']], 'multiplicative')[0]; fx = devig([p['pin_under'], p['pin_over']], method)
        if fx is None: continue
        a, b = fm * p['price'] - 1 >= thr, fx[0] * p['price'] - 1 >= thr; n += 1
        if a != b: c += 1; ex.append(dict(key=p['key'], ev_mult=round(100 * (fm * p['price'] - 1), 2), ev_new=round(100 * (fx[0] * p['price'] - 1), 2), now_flag=b))
    return dict(method=method, flags_checked=n, flips=c, examples=ex[:10])


# ---------------------------------------------------------------- test 2
def lezana(rows, bet_log, T, SCH=None):
    SCH = SCH or {}
    out = dict(games=len(rows), seasons_from=SINCE, outcomes={})
    for i, name in ((0, 'home win'), (2, 'draw'), (1, 'away win')):
        R = [(r['game'], (r['us'][i][1] - 1) if r['y'] == i else -1.0) for r in rows if r['us'][i]]
        miss = sum(1 for r in rows if not r['us'][i])
        C = [(r['game'], (1 if r['y'] == i else 0) - devig(r['close'], 'multiplicative')[i]) for r in rows]
        G = [[v] for _, v in R]; Gc = [[v] for _, v in C]
        roi = mean([v for _, v in R]); ci = boot_ci(G, mean)
        out['outcomes'][name] = dict(n=len(R), no_us_price=miss, wins=sum(1 for r in rows if r['us'][i] and r['y'] == i), roi=round(roi, 5), roi_ci=ci,
                                     mean_price=round(mean([r['us'][i][1] for r in rows if r['us'][i]]), 4),
                                     vs_pin_close=round(mean([v for _, v in C]), 5), vs_pin_close_ci=boot_ci(Gc, mean),
                                     lane=len(R) >= 300 and ci[0] > 0)
    # sharp-A interaction
    idx_all = {}
    for lg, TT in T.items():
        if lg in ('nfl', 'nba', 'nhl', 'cfb', 'cbb', 'wnba', 'mlb', 'wncaab'): continue
        for ab, t in TT.items():
            idx_all.setdefault(ab, set()).update(re.sub(r'[^a-z]', '', (k or '').lower()) for k in (t.get('name'), t.get('short'), t.get('loc'), t.get('nick')) if k)
    def kind(b):
        if b.get('market') != 'ml': return 'other markets'
        m = re.match(r'Will (.+?) win on', b.get('bet') or ''); no = (b.get('bet') or '').endswith(': No')
        if 'draw' in (b.get('bet') or '').lower(): return 'no draw' if no else 'draw'
        if no: return 'not to win'
        pos = (b.get('position') or '').split('|')[-1]
        if pos in ('home', 'away'): return f'{pos} win'
        if not m: return 'unknown'
        n = re.sub(r'[^a-z]', '', m.group(1).lower()); n2 = re.sub(r'(fc|cf|afc|sc|ac|ss|as|club)$', '', n)
        e = SCH.get(str(b.get('event_id')))          # the tracker's schedule names both teams for the event (all leagues)
        if e:
            def names(t): return {re.sub(r'(fc|cf|afc|sc|ac|club)$', '', re.sub(r'[^a-z]', '', (t or {}).get(k, '').lower())) for k in ('displayName', 'shortDisplayName', 'name', 'location')} - {''}
            hit = [s_ for s_, t in (('home', e.get('home_team')), ('away', e.get('away_team'))) if any(len(k) >= 3 and (k in n or n2 in k) for k in names(t))]
            if len(hit) == 1: return f'{hit[0]} win'
        gm = (b.get('game') or '').split(' @ ')
        if len(gm) != 2:
            # an unmapped Polymarket event keeps its slug, '<league>-<home code>-<away code>-<date>' (home first: 70 of 70 checkable slugs in
            # sharp_paper agree with ESPN's home team); the team backs home when its name starts with the home code, away likewise
            t = (b.get('game') or '').split('-')
            if len(t) < 4: return 'unknown'
            hc, ac = t[1], t[2]
            hit = [s_ for s_, c_ in (('home', hc), ('away', ac)) if c_ and n.startswith(c_)]
            return f'{hit[0]} win' if len(hit) == 1 else 'unknown'
        aw, hm = gm
        hit = [s for s, ab in (('home', hm), ('away', aw)) if any(k and len(k) >= 4 and (k in n or n2 in k or k in n2) for k in idx_all.get(ab, ()))]
        return f'{hit[0]} win' if len(hit) == 1 else 'unknown'
    B = [b for b in json.load(open(bet_log))['rows'] if b.get('src') == 'sharp' and b.get('cat') == 'sharp A' and b.get('sport') == 'soccer'
         and b.get('won') in (0, 1, 0.5) and not b.get('excluded') and b.get('price') and 0 < b['price'] < 1]
    def ret(b): return 0.0 if b['won'] == 0.5 else ((1 - b['price']) / b['price'] if b['won'] == 1 else -1.0)
    grp = collections.defaultdict(list)
    for b in sorted(B, key=lambda b: b['id']): grp[kind(b)].append(b)
    out['sharp_a'] = {}
    for k in sorted(grp):
        L = grp[k]; G = collections.defaultdict(list)
        for b in L: G[b.get('event_id') or b['id']].append(ret(b))
        out['sharp_a'][k] = dict(n=len(L), w=sum(b['won'] == 1 for b in L), l=sum(b['won'] == 0 for b in L), roi=round(mean([ret(b) for b in L]), 5),
                                 roi_ci=boot_ci([G[g] for g in sorted(G)], mean) if len(L) >= 10 else None)
    da = [b for k in ('draw', 'away win') for b in grp.get(k, [])]; hm = grp.get('home win', [])
    if da and hm:
        rng = random.Random(SEED); st = []
        for _ in range(BOOT):
            a = [ret(da[rng.randrange(len(da))]) for _ in da]; h_ = [ret(hm[rng.randrange(len(hm))]) for _ in hm]
            st.append(mean(a) - mean(h_))
        st.sort()
        out['sharp_a_interaction'] = dict(n_draw_away=len(da), n_home=len(hm), diff=round(mean([ret(b) for b in da]) - mean([ret(b) for b in hm]), 5),
                                          ci=[round(st[int(0.025 * BOOT)], 5), round(st[int(0.975 * BOOT) - 1], 5)], skews=st[int(0.025 * BOOT)] > 0)
    return out


def pc(x): return '' if x is None else f'{100 * x:+.1f}%'


def main(argv):
    ind, od = argv[:2]; os.makedirs(od, exist_ok=True)
    PR, pdrop = props_rows(ind); SR, sdrop = soccer_rows(ind)
    t1 = dict(props=score_devig(PR, 'props'), soccer=score_devig(SR, 'soccer'), dropped=dict(props=dict(pdrop), soccer=dict(sdrop)))
    win = [m for m in METHODS[1:] if t1['props']['methods'][m]['beats'] and t1['soccer']['methods'][m]['beats']]
    t1['decision'] = dict(winner=win[0] if win else None, call=f'switch to {win[0]}' if win else 'keep multiplicative')
    fm = win[0] if win else min(METHODS[1:], key=lambda m: t1['props']['methods'][m]['ll'])
    t1['flag_flips'] = dict(flips(os.path.join(ind, 'props_paper.jsonl'), fm), information_only=not win)
    t1['trials'] = dict(this_test=6, registry_total_after=TRIALS_BEFORE + 10)
    json.dump(t1, open(os.path.join(od, 'devig_1209.json'), 'w'), indent=1, sort_keys=True)
    md = ['# De-vig method test, 12/9 (prereg: docs/research/DEVIG_DRAW_PREREG_2026-12-09.md)', '',
          f"Trials: 6 here (3 methods x 2 datasets); registry total after this round {TRIALS_BEFORE + 10}. Primary score log loss; a method beats "
          'multiplicative when the 95% CI (bootstrap by game, 2,000, seed 1209) of its paired log-loss difference is entirely below 0.', '']
    for k, lab in (('props', 'Props (NBA threes, NHL SOG, NHL saves; Pinnacle T-60; under side)'), ('soccer', 'EPL 1X2 (Pinnacle ~6 h out), 2021-08 on')):
        T = t1[k]
        md += [f"## {lab}", '', f"{T['rows']} rows, {T['games']} games, {T['close_rows']} with a Pinnacle close; additive fell back to multiplicative on {T['additive_fallback_rows']} rows.", '',
               '| Method | Log loss | Diff vs multiplicative (95% CI) | Beats? | Brier | Brier diff | MAE vs close target |', '|---|---|---|---|---|---|---|']
        for m in METHODS:
            o = T['methods'][m]; base = m == 'multiplicative'
            dll = '' if base else f"{o['d_ll']:+.6f} ({o['d_ll_ci'][0]:+.6f} to {o['d_ll_ci'][1]:+.6f})"
            bt = '' if base else ('yes' if o['beats'] else 'no')
            db = '' if base else f"{o['d_brier']:+.6f}"
            ae = '' if o['ae'] is None else f"{o['ae']:.5f}"
            md.append(f"| {m} | {o['ll']:.5f} | {dll} | {bt} | {o['br']:.5f} | {db} | {ae} |")
        md.append('')
    f_ = t1['flag_flips']
    md += [f"**Decision: {t1['decision']['call']}.** " + ('' if win else 'No method beats multiplicative on both datasets.'),
           '', f"Flag flips ({f_['method']}{', information only: no winner' if f_['information_only'] else ''}): {f_['flips']} of {f_['flags_checked']} logged props flags "
           'would change side of their EV threshold (2%; threes 4%).', '',
           f"Dropped rows: props {json.dumps(t1['dropped']['props'], sort_keys=True)}; soccer {json.dumps(t1['dropped']['soccer'], sort_keys=True)}.", '']
    open(os.path.join(od, 'devig_1209.md'), 'w').write('\n'.join(md) + '\n')

    sp_ = os.path.join(ind, 'soccer_schedule.json')
    t2 = lezana(SR, os.path.join(ind, 'bet_log.json'), json.load(open(os.path.join(ind, 'espn_teams.json'))), json.load(open(sp_)) if os.path.exists(sp_) else {})
    t2['trials'] = dict(this_test=4, registry_total_after=TRIALS_BEFORE + 10)
    json.dump(t2, open(os.path.join(od, 'lezana_1209.json'), 'w'), indent=1, sort_keys=True)
    md = ['# Lezana EPL draw / away test, 12/9 (prereg: docs/research/DEVIG_DRAW_PREREG_2026-12-09.md)', '',
          f"EPL games from {SINCE} with Pinnacle 1X2 and an ESPN result: {t2['games']}. Fill price = best of DK / FD / Caesars at the last snapshot "
          'before the start (exchange history does not go back to 2021; books carry no fee). Flat 1u risk per bet; 95% CI by bootstrap over games '
          f"(2,000, seed 1209). Trials: 4 here (3 outcome types + 1 interaction); registry total after this round {TRIALS_BEFORE + 10}.", '',
          '| Outcome | n | Wins | Mean price | ROI at fill | 95% CI | Result minus Pinnacle close (95% CI) | Paper lane? |', '|---|---|---|---|---|---|---|---|']
    for k, o in t2['outcomes'].items():
        md.append(f"| {k} | {o['n']} | {o['wins']} | {o['mean_price']} | {pc(o['roi'])} | {pc(o['roi_ci'][0])} to {pc(o['roi_ci'][1])} | "
                  f"{pc(o['vs_pin_close'])} ({pc(o['vs_pin_close_ci'][0])} to {pc(o['vs_pin_close_ci'][1])}) | {'yes' if o['lane'] else 'no'} |")
    md += ['', 'Bar: n >= 300 and the ROI CI lower bound above 0 at the fill price.', '', '## Soccer sharp-A flags by the outcome they back', '',
           '| Backs | n | W-L | ROI | 95% CI |', '|---|---|---|---|---|']
    for k, o in t2['sharp_a'].items():
        md.append(f"| {k} | {o['n']} | {o['w']}-{o['l']} | {pc(o['roi'])} | {'' if not o['roi_ci'] else pc(o['roi_ci'][0]) + ' to ' + pc(o['roi_ci'][1])} |")
    ia = t2.get('sharp_a_interaction')
    md += ['', (f"Interaction: ROI(draw + away) - ROI(home) = {pc(ia['diff'])} (95% CI {pc(ia['ci'][0])} to {pc(ia['ci'][1])}; n {ia['n_draw_away']} vs {ia['n_home']}). "
                f"Skews to draws / away: {'yes' if ia['skews'] else 'no'}.") if ia else 'Interaction: not computable (a group is empty).', '']
    open(os.path.join(od, 'lezana_1209.md'), 'w').write('\n'.join(md) + '\n')
    print(json.dumps(dict(devig=t1['decision'], props_rows=t1['props']['rows'], soccer_rows=t1['soccer']['rows'], flips=f_['flips'],
                          lanes={k: o['lane'] for k, o in t2['outcomes'].items()}, interaction=ia), indent=1))


if __name__ == '__main__':
    main(sys.argv[1:])

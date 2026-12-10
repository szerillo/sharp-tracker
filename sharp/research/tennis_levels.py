#!/usr/bin/env python3
"""12/9 lane reset, part 1 (Sean via Kirk): every tennis lane split by tour level and by surface, ROI at our price with a 95% CI.

Sean's read: most tennis results came from Challenger / qualifying, not ATP / WTA main draws. Levels: ATP main, WTA main, Challenger
(ATP Challenger and WTA 125, the WTA's Challenger tier), ITF, Qualifying (any tour), Team event (Billie Jean King / Davis Cup), Unknown.

How a row's level is assigned (first source that answers wins):
  1. Kalshi's settled market for the match (data/tennis/kalshi_hist/markets.jsonl.gz): matched on both surnames and a start within 2 days.
     Series KXATPCHALLENGERMATCH -> Challenger, KXWTACHALLENGERMATCH -> Challenger (WTA 125), KXATPMATCH -> ATP main, KXWTAMATCH -> WTA main;
     'Qualification' in the market's match text -> Qualifying; 'Billie Jean King' / 'Davis Cup' -> Team event.
  2. The tracker's own event record (data/tennis/events.json, unioned over every saved version since 10/28: events_union): ESPN 'round'
     with 'Qualif' -> Qualifying; tournament name with 'Challenger' -> Challenger, 'ITF' or tour ITF -> ITF, ' - Qualifiers' -> Qualifying,
     'Billie Jean King' / 'Davis' -> Team event; an ESPN event with tour atp -> ATP main. An ESPN WTA event is WTA main only when Kalshi
     listed that tournament in its WTA main-draw series (KXWTAMATCH, which carries every WTA main-draw event; 'WTA Finals' counts);
     ESPN also carries WTA 125 events under tour 'wta' (Angers, Quito, Cali, Bogota, Lima, Buenos Aires ...), and those -> Challenger.
  3. Otherwise Unknown (counted, never guessed).
Surface: the tournament's city (from the Kalshi match text or the event name, or ESPN's venue in data/tennis/results.jsonl) looked up in
data/tennis/surface_map.json by month (a city with one surface in every month listed takes it); the ATP and WTA Finals are Hard; Unknown
when no city resolves (never guessed).
Rows: data/state/bet_log.json tennis rows (graded, not excluded), price = our cost. Usage:
  python3 sharp/research/tennis_levels.py BET_LOG EVENTS_UNION KALSHI_MARKETS_GZ RESULTS_JSONL SURFACE_MAP OUT.json OUT.md"""
import os, sys, re, json, gzip, collections, unicodedata, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp.research.lane_stats import record, fmt

LEVELS = ('ATP main', 'WTA main', 'Challenger', 'ITF', 'Qualifying', 'Team event', 'Unknown')
SER = {'KXATPCHALLENGERMATCH': 'Challenger', 'KXWTACHALLENGERMATCH': 'Challenger', 'KXATPMATCH': 'ATP main', 'KXWTAMATCH': 'WTA main'}


def norm(s): return re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()).strip()
def sur(name): return (norm(name).split() or [''])[-1]
def t_(s):
    s = s.replace('Z', '+00:00')
    if re.match(r'.*T\d\d:\d\d\+', s): s = s.replace('+00:00', ':00+00:00')
    return dt.datetime.fromisoformat(s)


def kalshi_index(path):
    I = collections.defaultdict(list)
    for l in gzip.open(path, 'rt'):
        try: m = json.loads(l)
        except Exception: continue
        g = re.search(r'the (.+?) vs (.+?) professional tennis match in the (.+?) after a ball', m.get('rules_primary') or '')
        if not g: continue
        ser = m['event_ticker'].split('-')[0]
        tm = m.get('occurrence_datetime') or m.get('expected_expiration_time') or m.get('close_time')
        I[tuple(sorted((sur(g.group(1)), sur(g.group(2)))))].append(dict(series=ser, text=g.group(3), time=tm, ticker=m['event_ticker']))
    return I


def city_of(text):
    t = re.sub(r'^\d{4} ', '', text or '')
    t = re.sub(r'^(ATP Challenger|WTA Challenger|WTA 125|ATP|WTA|ITF (Men|Women))\s+', '', t)
    t = re.split(r' (Qualification|Round|Quarterfinal|Semifinal|Final|Group|R\d|- )', t)[0]
    return norm(t)


def wta_main_cities(path):
    C = set()
    for l in gzip.open(path, 'rt'):
        try: m = json.loads(l)
        except Exception: continue
        if not m.get('event_ticker', '').startswith('KXWTAMATCH-'): continue
        g = re.search(r'professional tennis match in the (.+?) after a ball', m.get('rules_primary') or '')
        if g:
            c = city_of(g.group(1))
            if c: C.add(c)
    return C


def classify(row, E, K, RS, WM=frozenset()):
    eid = row['event_id']; e = E.get(eid) or {}; names = (row.get('game') or '').split(' vs ')
    if len(names) == 2:
        key = tuple(sorted((sur(names[0]), sur(names[1]))))
        try: st = t_(row['start'])
        except Exception: st = None
        c = [k for k in K.get(key, []) if st and k.get('time') and abs((t_(k['time']) - st).total_seconds()) < 2 * 86400]
        if c:
            k = c[0]; tx = k['text']
            if 'billie jean king' in tx.lower() or 'davis cup' in tx.lower(): return 'Team event', 'kalshi', city_of(tx), tx
            if 'qualification' in tx.lower(): return 'Qualifying', 'kalshi', city_of(tx), tx
            return SER.get(k['series'], 'Unknown'), 'kalshi', city_of(tx), tx
    tn = e.get('tournament') or ''; tl = tn.lower(); rd = (e.get('round') or (RS.get(eid) or {}).get('round') or '').lower(); tour = (e.get('tour') or '').lower()
    venue = (RS.get(eid) or {}).get('venue') or ''
    cty = norm(venue.split(',')[0]) if venue else city_of(tn)
    if 'billie jean king' in tl or 'davis' in tl: return 'Team event', 'event', cty, tn
    if 'qualif' in rd or '- qualifiers' in tl: return 'Qualifying', 'event', cty, tn
    if 'challenger' in tl or 'wta 125' in tl: return 'Challenger', 'event', cty, tn
    if tour == 'itf' or 'itf' in tl: return 'ITF', 'event', cty, tn
    if e.get('source') == 'espn' and tour == 'atp': return 'ATP main', 'event', cty, tn
    if e.get('source') == 'espn' and tour == 'wta':
        main_ = 'wta finals' in tl or any(c and c in norm(tn) for c in WM)
        return ('WTA main' if main_ else 'Challenger'), 'event+kalshi list', cty, tn
    if 'atp finals' in tl: return 'ATP main', 'event', cty, tn
    return 'Unknown', 'none', cty, tn


def surface(cty, start, SM, text=''):
    tl = (text or '').lower()
    if 'atp finals' in tl or 'world tour finals' in tl or 'wta finals' in tl or re.search(r'\bwta \d*\s*$', tl) or tl.startswith('2026 wta finals'): return 'Hard'
    if not cty: return 'Unknown'
    m = SM.get(cty)
    if m is None:
        m = next((v for k, v in SM.items() if k and (k in cty or cty in k)), None)
    if not m: return 'Unknown'
    mo = str(int(start[5:7]))
    return m.get(mo) or (next(iter(set(m.values()))) if len(set(m.values())) == 1 else 'Unknown')


def cells(a):
    roi = '' if a['roi'] is None else f"{a['roi']:+.1f}%"
    ci = '' if not a['ci95'] else f"{a['ci95'][0]:+.1f} to {a['ci95'][1]:+.1f}"
    return f"{a['n']} | {a['w']}-{a['l']} | {a['units']:+.2f} | {roi} | {ci}"


def main(argv):
    bl, eu, km, rs, sm, oj, om = argv[:7]
    B = [r for r in json.load(open(bl))['rows'] if r.get('sport') == 'tennis' and r.get('src') == 'tennis']
    E = json.load(open(eu)); K = kalshi_index(km); SM = json.load(open(sm)); WM = wta_main_cities(km)
    RS = {}
    for l in open(rs):
        try: r = json.loads(l); RS[str(r['match_id'])] = r
        except Exception: pass
    rows = []; how = collections.Counter()
    for r in B:
        lv, src, cty, tx = classify(r, E, K, RS, WM); how[(lv, src)] += 1
        rows.append(dict(id=r['id'], rule=r['rule'], start=r['start'], price=r.get('price'), won=None if r.get('excluded') else r.get('won'), level=lv, level_src=src,
                         surface=surface(cty, r['start'], SM, tx), tournament=tx, cat=r.get('cat'), board_status=r.get('board_status')))
    out = dict(rows=len(rows), graded=sum(1 for x in rows if x['won'] in (0, 1, 0.5)), assigned_by={f"{a} via {b}": n for (a, b), n in sorted(how.items())}, lanes={})
    md = ['## Part 1: tennis by tour level and surface', '',
          f"{out['graded']} graded tennis rows (of {out['rows']} logged). Level source: Kalshi settled market first, then the tracker's event record; "
          f"{sum(n for (a, b), n in how.items() if a == 'Unknown')} rows Unknown. ROI at our price, flat 1u (favourite to win 1u, plus money risk 1u), 95% bootstrap CI.", '']
    for rule in sorted({x['rule'] for x in rows}):
        L = [x for x in rows if x['rule'] == rule]
        lane = dict(all=record(L), level={}, surface={}, level_x_surface={})
        for lv in LEVELS:
            G = [x for x in L if x['level'] == lv]
            if G: lane['level'][lv] = record(G)
        for s in sorted({x['surface'] for x in L}): lane['surface'][s] = record([x for x in L if x['surface'] == s])
        for (lv, s) in sorted({(x['level'], x['surface']) for x in L}):
            lane['level_x_surface'][f'{lv} | {s}'] = record([x for x in L if x['level'] == lv and x['surface'] == s])
        out['lanes'][rule] = lane
        md += [f"### {rule}: {fmt(lane['all'])}", '', '| Level | Surface | n | W-L | Units | ROI | 95% CI |', '|---|---|---|---|---|---|---|']
        for lv in LEVELS:
            if lv not in lane['level']: continue
            a = lane['level'][lv]
            md.append(f"| **{lv}** | all | {cells(a)} |")
            for k, a in lane['level_x_surface'].items():
                if k.startswith(lv + ' |') and a['n']:
                    md.append(f"| {lv} | {k.split(' | ')[1]} | {cells(a)} |")
        md.append('')
    # pooled across tennis lanes, by level: the eligibility rule (pooled ROI CI not centered below 0 and n >= 30)
    pool = {lv: record([x for x in rows if x['level'] == lv]) for lv in LEVELS if any(x['level'] == lv for x in rows)}
    out['pooled_by_level'] = pool
    out['eligible_levels'] = [lv for lv, a in pool.items() if a['eligible'] and lv not in ('Unknown', 'Team event')]
    md += ['### Pooled across every tennis lane, by level (the eligibility test)', '', '| Level | Pooled record | Eligible |', '|---|---|---|']
    for lv, a in pool.items(): md.append(f"| {lv} | {fmt(a)} | {'yes' if lv in out['eligible_levels'] else 'no: ' + (a['why'] if not a['eligible'] else 'not a tour level')} |")
    md += ['', f"Eligible levels: {', '.join(out['eligible_levels']) or 'none'}.", '']
    json.dump(out, open(oj, 'w'), indent=1, sort_keys=True)
    open(om, 'w').write('\n'.join(md) + '\n')
    json.dump(rows, open(oj.replace('.json', '_rows.json'), 'w'), indent=0)
    print('\n'.join(md))


if __name__ == '__main__':
    main(sys.argv[1:])

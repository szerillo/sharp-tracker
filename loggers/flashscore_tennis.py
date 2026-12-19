#!/usr/bin/env python3
"""Flashscore tennis results, Python side (Kirk 12/10, Sean 12/9 23:40 ET): results for ALL tennis incl. Challenger / ITF, so lower-level
tennis rows can be graded (ESPN covers ATP / WTA tour only; Kalshi only the matches it lists). The browser side
(loggers/flashscore_tennis.mjs) only reads page text; this file decides what to read, parses it, and keeps the logs.

  python3 loggers/flashscore_tennis.py merge LIST.json TARGETS.json   listing -> data/tennis/flashscore_matches.json; write the detail targets
  python3 loggers/flashscore_tennis.py parse DETAILS.json             match pages -> data/tennis/flashscore_results.jsonl (one row per final)

Targets: singles matches first seen in the listing, started 2.5+ hours ago (listing time, ET), no final row yet, fewer than MAX_TRIES
reads, first seen within 4 days; at most 40 per run (the browser side's cap).
Result row: mid, url, p1 / p2 (full names from the page title, Flashscore order = listing home / away), category ('CHALLENGER MEN - SINGLES'),
tournament, round, level (ATP main / WTA main / Challenger / ITF / Qualifying / Team event / Unknown), sets [[p1, p2], ...], winner
('p1' / 'p2' / 'void'), first_set_winner, first_set_complete, retired, walkover, start (YYYY-MM-DD from the page), read_at.
winner_side(home, away, start, R) -> 'home' / 'away' / 'void' / None for the graders (surname match, start within 2 days).
"""
import json, os, re, sys, unicodedata, datetime as dt

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
TD = os.path.join(ROOT, 'data', 'tennis')
MATCHES = os.path.join(TD, 'flashscore_matches.json'); RESULTS = os.path.join(TD, 'flashscore_results.jsonl')
MAX_TRIES = 6; MAX_TARGETS = 120; AFTER_H = 2.5; KEEP_DAYS = 4; SCHED_FALLBACK_H = 10
FINAL = re.compile(r'(?i)^(finished|after|retired|walkover|w\.o\.|awarded|cancelled|abandoned)')


def now(): return dt.datetime.now(dt.timezone.utc)


def load_json(p, d):
    try: return json.load(open(p))
    except Exception: return d


def norm(s): return re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()).strip()


def level_of(category, tournament=''):
    c = (category or '').upper(); t = (tournament or '').lower()
    if 'DOUBLES' in c: return 'Doubles'
    if 'qualif' in t or 'QUALIF' in c: return 'Qualifying'
    if 'DAVIS' in c or 'BILLIE' in c or 'TEAM' in c: return 'Team event'
    if 'CHALLENGER' in c or 'WTA 125' in c or c.startswith('WTA125'): return 'Challenger'
    if c.startswith('ITF'): return 'ITF'
    if c.startswith('ATP - SINGLES'): return 'Exhibition' if 'next gen' in t else 'ATP main'
    if c.startswith('WTA - SINGLES'): return 'WTA main'
    return 'Unknown'


def listing_start(time_txt, seen_at):
    """'15:00' on the listing (ET, the day the listing was read) -> UTC ISO, or None (live / finished rows show a status, not a time)."""
    m = re.match(r'^(\d{1,2}):(\d{2})', time_txt or '')
    if not m: return None
    et = dt.timezone(dt.timedelta(hours=-5))
    d = dt.datetime.fromisoformat(seen_at.replace('Z', '+00:00')).astimezone(et)
    return d.replace(hour=int(m.group(1)), minute=int(m.group(2)), second=0, microsecond=0).astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def merge(listing, M, t_now):
    """Fold one listing into the matches map (mid -> record) and return the detail targets."""
    seen_at = listing.get('at') or t_now.strftime('%Y-%m-%dT%H:%M:%SZ')
    for r in listing.get('rows') or []:
        if not r.get('mid') or not r.get('url') or 'doubles' in (r.get('cls') or ''): continue
        hdr = r.get('header') or ''
        cat = (re.search(r'((?:ATP|WTA|CHALLENGER|ITF|DAVIS|BILLIE|UNITED|EXHIBITION)[A-Z0-9 ]*- (?:SINGLES|DOUBLES|MIXED)[A-Z ]*)', hdr) or [None, ''])[1].strip()
        tour = hdr.split(cat)[0].strip() if cat else hdr
        m = M.setdefault(r['mid'], dict(mid=r['mid'], url=r['url'], home=r.get('home'), away=r.get('away'), category=cat, tournament=tour,
                                         first_seen=seen_at, tries=0))
        st = listing_start(r.get('time'), seen_at)
        if st and not m.get('start'): m['start'] = st
        if 'event__match--live' in (r.get('cls') or '') and not m.get('live_seen'): m['live_seen'] = seen_at
        if 'event__match--scheduled' in (r.get('cls') or ''): m['sched_seen'] = True
    cut = (t_now - dt.timedelta(days=KEEP_DAYS)).strftime('%Y-%m-%dT%H:%M:%SZ')
    for k in [k for k, m in M.items() if m['first_seen'] < cut]: del M[k]
    def due(m):
        if m.get('final') or m['tries'] >= MAX_TRIES or level_of(m.get('category'), m.get('tournament')) == 'Doubles': return False
        # 12/19: a row with no listing time and never seen live (finished when first listed, or a page-format change: the 12/17
        # redesign stranded 499 rows this way, incl. every Challenger set-1 pick) falls back to when it was first listed; a row that
        # was listed as scheduled waits SCHED_FALLBACK_H so its few reads are not spent before the match is played
        t0 = m.get('start') or m.get('live_seen')
        wait = AFTER_H
        if not t0: t0 = m.get('first_seen'); wait = SCHED_FALLBACK_H if m.get('sched_seen') else AFTER_H
        return bool(t0) and (t_now - dt.datetime.fromisoformat(t0.replace('Z', '+00:00'))).total_seconds() >= wait * 3600
    T = sorted((m for m in M.values() if due(m)), key=lambda m: (m['tries'], m.get('start') or m.get('first_seen') or ''))[:MAX_TARGETS]
    return [dict(mid=m['mid'], url=m['url']) for m in T]


def parse_detail(d):
    """One match page -> result row, or None when the match is not final (or the page did not load)."""
    if d.get('error'): return None
    status = next((s for s in d.get('status') or [] if s), '')
    if not FINAL.match(status): return None
    def sets(side):
        S = {}
        for cls, txt in side:
            m = re.search(r'smh__part--(\d)(?!-)\b', cls)
            t = txt.strip()
            if m and t.isdigit():
                v = int(t)
                if v > 7 and len(t) >= 2 and int(t[0]) in (6, 7): v = int(t[0])   # '77' / '63' = games + tiebreak points (old reads)
                S[int(m.group(1))] = v
        return S
    h, a = sets(d.get('home') or []), sets(d.get('away') or [])
    S = [[h[i], a[i]] for i in sorted(set(h) & set(a))]
    st = status.lower(); retired = 'retired' in st; walkover = 'walkover' in st or 'w.o' in st or 'awarded' in st
    void = walkover or 'cancelled' in st or 'abandoned' in st
    title = d.get('title') or ''
    names = (re.search(r'\|\s*(.+?)\s+v\s+(.+?)\s+\d{1,2}/\d{1,2}/\d{4}', title) or [None, None, None])
    date = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', title)
    crumbs = (d.get('crumbs') or [''])[0]
    cm = re.match(r'(?i)tennis\s*((?:ATP|WTA|CHALLENGER|ITF|DAVIS|BILLIE|UNITED|EXHIBITION)[A-Z0-9 ]*- (?:SINGLES|DOUBLES|MIXED)[A-Z ]*?)\s*([A-Z][^,]*?)(?:,\s*([^-]*?))?(?:\s*-\s*(.*))?$', crumbs)
    cat, tour, rnd = (cm.group(1).strip(), cm.group(2).strip(), (cm.group(4) or '').strip()) if cm else ('', crumbs, '')
    hs, as_ = sum(1 for x, y in S if x > y), sum(1 for x, y in S if y > x)
    if void: winner = 'void'
    elif retired:
        # retired: the score panel's 'current' cell holds sets won; the player still standing wins (more sets won, else the last set leader)
        winner = 'p1' if hs > as_ else 'p2' if as_ > hs else (('p1' if S[-1][0] > S[-1][1] else 'p2') if S else None)
    else: winner = 'p1' if hs > as_ else 'p2' if as_ > hs else None
    if winner is None: return None
    fs = S[0] if S else None
    fs_done = bool(fs) and ((max(fs) >= 6 and abs(fs[0] - fs[1]) >= 2) or max(fs) == 7)
    return dict(mid=d['mid'], url=d.get('url'), p1=names[1], p2=names[2], category=cat, tournament=tour, round=rnd, level=level_of(cat, f'{tour} {rnd}'),
                sets=S, winner=winner, first_set_winner=('p1' if fs[0] > fs[1] else 'p2') if fs_done else None, first_set_complete=fs_done,
                retired=retired, walkover=walkover, status=status,
                start=f'{date.group(3)}-{int(date.group(2)):02d}-{int(date.group(1)):02d}' if date else None,
                read_at=now().strftime('%Y-%m-%dT%H:%M:%SZ'))


def load_results(path=RESULTS):
    R = {}
    try:
        for l in open(path):
            try: r = json.loads(l); R[r['mid']] = r
            except Exception: pass
    except FileNotFoundError: pass
    return R


def _sur(n): return (norm(n).split() or [''])[-1]


def match(home, away, start, R=None):
    """(result row, home_is_p1) for this pairing (surnames either order, Flashscore start date within 2 days), or (None, None)."""
    R = load_results() if R is None else R
    h, a = _sur(home), _sur(away)
    try: d0 = dt.date.fromisoformat((start or '')[:10])
    except Exception: return None, None
    for r in R.values():
        p1, p2 = _sur(r.get('p1')), _sur(r.get('p2'))
        if not h or not a or not r.get('start') or abs((dt.date.fromisoformat(r['start']) - d0).days) > 2 or {p1, p2} != {h, a}: continue
        return r, p1 == h
    return None, None


def winner_side(home, away, start, R=None):
    """'home' / 'away' / 'void' / None: the Flashscore final for this pairing."""
    r, hp1 = match(home, away, start, R)
    if not r: return None
    if r['winner'] == 'void': return 'void'
    return 'home' if (r['winner'] == 'p1') == hp1 else 'away'


def first_set_side(home, away, start, R=None):
    """'home' / 'away' / None: who won a COMPLETED first set."""
    r, hp1 = match(home, away, start, R)
    if not r or not r.get('first_set_complete') or not r.get('first_set_winner'): return None
    return 'home' if (r['first_set_winner'] == 'p1') == hp1 else 'away'


def main(argv):
    mode = argv[0]
    if mode == 'merge':
        M = load_json(MATCHES, {}); L = load_json(argv[1], {})
        if not (L.get('rows') or []): print('[flashscore] empty listing: nothing merged'); return 3
        rows = [r for r in L['rows'] if 'doubles' not in (r.get('cls') or '')]
        if len(rows) >= 20 and not any(listing_start(r.get('time'), L.get('at') or '1970-01-01T00:00:00Z') for r in rows) and not any(r.get('home') for r in rows):
            print(f'[flashscore] {len(rows)} singles rows but no start time and no player name read: the page layout changed (loggers/flashscore_extract.mjs)')
            return 5                                                       # 12/19: fail loud (red run + phone alert) instead of silently reading nothing
        T = merge(L, M, now())
        json.dump(M, open(MATCHES, 'w'), separators=(',', ':'), sort_keys=True)
        json.dump(dict(targets=T), open(argv[2], 'w'))
        print(f'[flashscore] {len(L["rows"])} listed, {len(M)} tracked, {len(T)} to read'); return 0
    if mode == 'parse':
        M = load_json(MATCHES, {}); D = load_json(argv[1], {}).get('details') or []; R = load_results(); new = 0; err = 0
        for d in D:
            m = M.get(d.get('mid'))
            if m: m['tries'] = m.get('tries', 0) + 1
            if d.get('error'): err += 1
            r = parse_detail(d)
            if not r: continue
            if m: m['final'] = True
            if r['mid'] not in R: R[r['mid']] = r; new += 1
        os.makedirs(TD, exist_ok=True)
        with open(RESULTS, 'w') as f:
            for r in sorted(R.values(), key=lambda r: (r.get('start') or '', r['mid'])): f.write(json.dumps(r) + '\n')
        json.dump(M, open(MATCHES, 'w'), separators=(',', ':'), sort_keys=True)
        print(f'[flashscore] {len(D)} pages read, {err} errors, {new} new finals, {len(R)} in the log')
        return 4 if D and err == len(D) else 0
    print(__doc__); return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

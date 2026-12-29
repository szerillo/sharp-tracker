#!/usr/bin/env python3
"""Kalshi match-winner settlements for tennis (11/19): grades the x: matches (Challenger / ITF events ESPN does not carry), which were
never graded before. Series: KXATPCHALLENGERMATCH, KXWTACHALLENGERMATCH, KXATPMATCH, KXWTAMATCH. One row per Kalshi event (two player
markets): the winner is the player whose market settled yes; a scalar settlement (walkover or no ball played) or anything other than
exactly one yes gives no result. Writes data/tennis/kalshi_match_results.json, merged with what is already there (incremental: only
markets closed since the last build, less a day, are fetched).
Usage: python3 sharp/tennis_kalshi_results.py [--since YYYY-MM-DD]"""
import os, sys, re, json, time, unicodedata, datetime as dt, urllib.request, urllib.error
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
OUT = os.path.join(ROOT, 'data', 'tennis', 'kalshi_match_results.json')
KAPI = 'https://api.elections.kalshi.com/trade-api/v2'
SERIES = ('KXATPCHALLENGERMATCH', 'KXWTACHALLENGERMATCH', 'KXATPMATCH', 'KXWTAMATCH')
# 12/19 (Sean: "are the records updating for the Challenger set 1 bets?"): 30 Challenger first-set paper rows sat ungraded because the
# only first-set sources were ESPN (tour only), a Kalshi ticker logged with the row (tour set series only) and Flashscore (its listing
# reader broke 12/17). Kalshi lists set winners for Challenger / ITF too: their SET 1 settlements are stored under 'set1' (same format).
SET1_SERIES = ('KXATPSETWINNER', 'KXWTASETWINNER', 'KXATPCHALLENGERSETWINNER', 'KXWTACHALLENGERSETWINNER', 'KXITFSETWINNER', 'KXITFWSETWINNER')
FIRST = '2026-10-25'          # the tennis paper logs start in late October


def get(u, tries=4):
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker'}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(3 * (i + 1)); continue
            time.sleep(1 + i)
        except Exception: time.sleep(1 + i)
    return None


def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\bn/a\b', ' ', s)              # 12/19: feed names like 'Moise Kouame N/A' (the 'a' became the surname)
    return [t for t in re.sub(r'[^a-z\s-]', ' ', s).replace('-', ' ').split() if t]


def same_player(a, b):
    """Same rule as loggers/tennis_lines.py: same surname (first initials agree when both have one), or for reversed name order a shared
    token of 4+ letters that is one side's surname."""
    ta, tb = norm(a), norm(b)
    if not ta or not tb: return False
    if ta[-1] == tb[-1]:
        fa, fb = ta[:-1], tb[:-1]
        return not fa or not fb or fa[0][0] == fb[0][0]
    return (ta[-1] in tb and len(ta[-1]) >= 4) or (tb[-1] in ta and len(tb[-1]) >= 4)


def build(since=None):
    D = json.load(open(OUT)) if os.path.exists(OUT) else {'events': {}}
    E = D.get('events', {}); S1 = D.get('set1', {})
    start = since or (D.get('built', FIRST + 'T00:00:00Z')[:10])
    t0 = int((dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc) - dt.timedelta(days=1)).timestamp())
    t_first = int(dt.datetime.fromisoformat(FIRST).replace(tzinfo=dt.timezone.utc).timestamp())
    done = set(D.get('set1_series_done') or [])          # set series already backfilled from FIRST (a failed first fetch retries from FIRST)
    got = 0
    for s in SERIES + SET1_SERIES:
        store = S1 if s in SET1_SERIES else E
        cur = ''
        for _ in range(200):
            t_s = t0 if s not in SET1_SERIES or s in done or since else t_first
            r = get(f"{KAPI}/markets?series_ticker={s}&status=settled&limit=1000&min_close_ts={t_s}" + (f"&cursor={cur}" if cur else ''))
            if r is None: print(f'[kalshi results] {s}: fetch failed, keeping what is stored'); break
            for m in r.get('markets', []):
                if s in SET1_SERIES and not m['event_ticker'].endswith('-1'): continue      # set 1 only (event ticker ...-26DEC19SHATRO-1)
                ev = store.setdefault(m['event_ticker'], dict(series=s, time=m.get('occurrence_datetime') or m.get('close_time'), players={}))
                ev['players'][m.get('yes_sub_title') or m['ticker']] = m.get('result'); got += 1
            cur = r.get('cursor') or ''
            if not cur or not r.get('markets'):
                if s in SET1_SERIES: done.add(s)                 # read to the end: backfilled
                break
    for ev in list(E.values()) + list(S1.values()):
        yes = [p for p, res in ev['players'].items() if res == 'yes']
        ev['winner'] = yes[0] if len(yes) == 1 and len(ev['players']) == 2 and all(v in ('yes', 'no') for v in ev['players'].values()) else None
    D = dict(built=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), source='Kalshi settled markets: ' + ', '.join(SERIES + SET1_SERIES), events=E, set1=S1, set1_series_done=sorted(done))
    os.makedirs(os.path.dirname(OUT), exist_ok=True); json.dump(D, open(OUT, 'w'), separators=(',', ':'), sort_keys=True)
    print(f"[kalshi results] {got} markets read; {len(E)} events stored, {sum(1 for e in E.values() if e['winner'])} with a winner; "
          f"{len(S1)} set-1 events, {sum(1 for e in S1.values() if e['winner'])} with a winner")
    return D


def load():
    return (json.load(open(OUT)) if os.path.exists(OUT) else {}).get('events', {})


def load_set1():
    """Kalshi set-1 settlements (every level incl. Challenger / ITF), same shape as load()."""
    return (json.load(open(OUT)) if os.path.exists(OUT) else {}).get('set1', {})


def set1_side(home, away, start, K1, hours=96):
    """'p1' (home won set 1) / 'p2' / None, from the Kalshi set-1 settlements. 'void' (not played) is returned as None: a first-set row
    with no set played just waits (the match grader voids it), so a scalar set-1 settlement never grades a pick."""
    w = winner_side(home, away, start, K1, hours)
    return w if w in ('p1', 'p2') else None


def winner_side(home, away, start, K, hours=96):
    """home / away player names and the scheduled start of a paper row. -> 'p1' (home won), 'p2' (away won), 'void' or None. Both players
    must match one Kalshi event settled within `hours` of the start; the nearest such event counts.
    11/24: the window was 48h, and a paper row whose estimated start was two days early (Piros-Muller, Gaston-Henning, Gaston-Martineau)
    never matched. A Kalshi event settled scalar on both sides (no winner) means the match was not played as listed: the Billie Jean King
    Cup ties of 11/20-22 settled every not-played singles rubber that way (Feistel-Hennemann, Sawangkaew-Teichmann, Burel-Hunter ...).
    That returns 'void', so the row leaves the record instead of waiting for a result that never comes."""
    if not home or not away or not start: return None
    s_ = start if re.search(r'T\d\d:\d\d:\d\d', start) else start.replace('Z', ':00Z')
    st = dt.datetime.fromisoformat(s_.replace('Z', '+00:00'))
    best = None
    for k in K.values():
        if len(k.get('players') or {}) != 2: continue
        try: kt = dt.datetime.fromisoformat(k['time'].replace('Z', '+00:00'))
        except Exception: continue
        gap = abs((kt - st).total_seconds())
        if gap > hours * 3600: continue
        n1, n2 = list(k['players'])
        if (same_player(n1, home) and same_player(n2, away)) or (same_player(n1, away) and same_player(n2, home)):
            if best is None or gap < best[0]: best = (gap, k)
    if not best: return None
    k = best[1]
    if k.get('winner'): return 'p1' if same_player(k['winner'], home) else 'p2'
    if all(v == 'scalar' for v in k['players'].values()): return 'void'
    return None


if __name__ == '__main__':
    a = sys.argv[1:]
    build(a[a.index('--since') + 1] if '--since' in a else None)

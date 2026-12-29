#!/usr/bin/env python3
"""NBA props blend PAPER lane (Sean, Dec 23). Paper only: never placed, never in the official record, no lane/board pick.

What it is: the Dec 23 study's Variant B ("market + model calibration layer"; workspace research/nba_model_2026/REPORT.md) run
forward on every NBA main-line prop (points, rebounds, assists, threes, PRA) from 2026-12-23 on, frozen:
  * rows are built by sharp/nba_blend/build_study.py, a byte-identical copy of the study's builder (sha256 pinned in the tests),
  * scored by sharp/nba_blend/score.py with the study's fitted numbers in frozen_1223.json (MODEL_HASH on every row),
  * bet rule B unchanged: blend edge >= 2 pts vs the best FanDuel/Caesars price + our 1.16c fill gap, prices -300..+300.
Inputs (all as of ~60 min before tip; nothing from after T-60 feeds a decision):
  * prop prices: data/oddsapi/derivs/nba_props_core_t60m.jsonl.gz (the daily props_archive.yml T-60 snapshot, Odds API),
  * Pinnacle spread/total: Odds API historical snapshot at the same T-60 time, cached in data/nba_blend/pin_t60.jsonl.gz,
  * player/team history: data/boxscores/nba.jsonl.gz, only games dated before the game day (the builder asserts it).
Because the T-60 prices are archived the next morning, rows are computed and graded together once the box score is in.
Each bet row also carries the Kalshi price at T-60 for the same player/stat/strike when Kalshi listed one (ask + taker fee).

Pass bar (fixed Dec 23, before any forward row; ROI at our prices only, no closing-line value per Sean's Dec 23 rule):
  PASS  = >= 400 graded bets, ROI > 0 at FD/Caesars + 1.16c, and the 90% date-clustered bootstrap interval's low end > 0.
  KILL  = checked from 150 bets on: stop if ROI < -5% or the 90% interval's high end < 0.
  A PASS makes it a candidate for a paper filter on the live threes/rebounds unders, never a live lane by itself.
Writes data/state/nba_blend_paper.jsonl (one row per bet) and data/state/nba_blend_paper.json (summary for the board).
Nothing after T-60 feeds a decision, except that the builder (unchanged from the study) takes the last Pinnacle spread/total at
least 50 minutes before tip, which can be up to 10 minutes after the T-60 prop snapshot.
Usage: ODDS_API_KEY=... python3 sharp/nba_blend/paper.py [--no-fetch] [--since YYYY-MM-DD] [--dry]"""
import os, sys, json, gzip, glob, math, time, random, shutil, tempfile, subprocess, collections, urllib.request, urllib.error, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT)
from sharp.nba_blend import score as S

START = '2026-12-23'
DATA = os.environ.get('NBA_BLEND_DATA') or os.path.join(ROOT, 'data')      # override only for local test runs
CORE60 = os.path.join(DATA, 'oddsapi', 'derivs', 'nba_props_core_t60m.jsonl.gz')
BOX = os.path.join(DATA, 'boxscores', 'nba.jsonl.gz')
ARCH = os.path.join(DATA, 'archive', 'nba')
PIN = os.path.join(DATA, 'nba_blend', 'pin_t60.jsonl.gz')
ROWS = os.path.join(DATA, 'state', 'nba_blend_paper.jsonl')
SUMMARY = os.path.join(DATA, 'state', 'nba_blend_paper.json')
API = 'https://api.the-odds-api.com/v4'; KX = 'https://api.elections.kalshi.com/trade-api/v2'
SERIES = {'pts': 'KXNBAPTS', 'reb': 'KXNBAREB', 'ast': 'KXNBAAST', 'tpm': 'KXNBA3PT', 'pra': 'KXNBAPRA'}
PASS_N, KILL_N, KILL_ROI = 400, 150, -0.05


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if len(s) > 17 else dt.datetime.fromisoformat(s.replace('Z', ':00+00:00'))
def etday(s): return (ts(s) - dt.timedelta(hours=5)).date()          # same ET-day rule as the builder


def get(u, tries=3):
    err = None
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker'}), timeout=40))
        except urllib.error.HTTPError as e:
            err = e
            if e.code in (401, 404, 422): break
        except Exception as e: err = e
        time.sleep(2 * (i + 1))
    raise RuntimeError(f'GET failed {u.split("apiKey")[0]}: {err}')


def read_gz(p):
    if not os.path.exists(p): return []
    out = []
    for l in gzip.open(p, 'rt'):
        try: out.append(json.loads(l))
        except Exception: pass
    return out


def core60_games(since):
    G = {}
    for d in read_gz(CORE60):
        if d.get('status') != 'ok' or not d.get('start') or str(etday(d['start'])) < since: continue
        G.setdefault(d['game_id'], d)
    return G


# ---------- Pinnacle spread / total at T-60 (Odds API historical, one call per distinct T-60 time) ----------
def pin_rows_from_snapshot(snap, ids):
    out = []
    for ev in snap.get('data') or []:
        if ev.get('id') not in ids: continue
        books = {}
        for b in ev.get('bookmakers') or []:
            if b.get('key') != 'pinnacle': continue
            p = {}
            for m in b.get('markets') or []:
                o = {x.get('name'): x for x in m.get('outcomes') or []}
                if m['key'] == 'spreads' and ev['home_team'] in o and ev['away_team'] in o:
                    p['sp'] = [o[ev['home_team']]['point'], o[ev['home_team']]['price'], o[ev['away_team']]['price']]
                if m['key'] == 'totals' and 'Over' in o and 'Under' in o:
                    p['tot'] = [o['Over']['point'], o['Over']['price'], o['Under']['price']]
            if p: books['pinnacle'] = p
        if not books: continue           # Pinnacle missing in this snapshot: not cached, retried next run
        out.append(dict(t=snap.get('timestamp'), id=ev['id'], sport='nba', key='basketball_nba', start=ev.get('commence_time'),
                        home=ev.get('home_team'), away=ev.get('away_team'), books=books))
    return out


def fetch_pin(games, key):
    have = {r['id'] for r in read_gz(PIN)}
    need = {g: d for g, d in games.items() if g not in have}
    by_asked = collections.defaultdict(set)
    for g, d in need.items(): by_asked[d['asked']].add(g)
    n = 0
    for asked, ids in sorted(by_asked.items()):
        if (dt.datetime.now(dt.timezone.utc) - ts(asked)).days > 7: continue      # give up on a game Pinnacle never priced (study: missing -> flag)
        u = f'{API}/historical/sports/basketball_nba/odds?apiKey={key}&bookmakers=pinnacle&markets=spreads,totals&oddsFormat=decimal&date={asked}'
        rows = pin_rows_from_snapshot(get(u) or {}, ids)
        if rows:                  # written per call, so a later failure never loses credits already spent
            os.makedirs(os.path.dirname(PIN), exist_ok=True)
            with gzip.open(PIN, 'at') as f:
                for r in rows: f.write(json.dumps(r, separators=(',', ':')) + '\n')
            n += len(rows)
    return n


# ---------- stage the study builder's inputs ----------
def to_p3(d):
    """core60 record -> the props archive's line format (the builder matches the text '"snap":"t60"')"""
    return dict(game_id=d['game_id'], sport='nba', start=d['start'], home=d.get('home'), away=d.get('away'), snap='t60', asked=d['asked'],
                ts=d.get('snap') or d['asked'], markets=d.get('markets'), status=d['status'], bookmakers=d.get('bookmakers') or [])


def stage(tmp):
    os.symlink(BOX, os.path.join(tmp, 'data_boxscores_nba.jsonl.gz'))
    p3ids = set()
    for f in sorted(glob.glob(os.path.join(ARCH, 'p3_props_nba_*.jsonl.gz'))):
        os.symlink(f, os.path.join(tmp, 'data_archive_nba_' + os.path.basename(f)))
        for l in gzip.open(f, 'rt'):
            if '"snap":"t60"' in l:
                i = l.find('"game_id":"'); p3ids.add(l[i + 11:i + 43])
    for f in glob.glob(os.path.join(ARCH, 'p2_eu_nba_*.jsonl.gz')):
        os.symlink(f, os.path.join(tmp, 'data_archive_nba_' + os.path.basename(f)))
    if os.path.exists(PIN): os.symlink(PIN, os.path.join(tmp, 'data_archive_nba_p2_eu_nba_9999pin.jsonl.gz'))
    n = 0; seen = set()
    with gzip.open(os.path.join(tmp, 'data_archive_nba_p3_props_nba_9999core60.jsonl.gz'), 'wt') as f:
        for d in read_gz(CORE60):          # only games the archive lacks, so nothing is counted twice
            if d.get('status') != 'ok' or d['game_id'] in p3ids or d['game_id'] in seen: continue
            seen.add(d['game_id']); f.write(json.dumps(to_p3(d), separators=(',', ':')) + '\n'); n += 1
    return n


def build(tmp):
    r = subprocess.run([sys.executable, '-I', os.path.join(HERE, 'build_study.py'), tmp], capture_output=True, text=True, timeout=1500)
    if r.returncode != 0: raise RuntimeError('builder failed: ' + r.stderr[-800:])
    return read_gz(os.path.join(tmp, 'rows.jsonl.gz')), r.stdout.strip().splitlines()[-1]


# ---------- Kalshi price at T-60 (best effort; a miss is recorded, not an error) ----------
def nm(s):
    import unicodedata, re
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'\b(jr|sr|ii|iii|iv)\b', '', s); return re.sub(r'[^a-z]', '', s)


_KXM = {}
def kalshi_markets(series, tip):
    k = (series, tip.date())
    if k in _KXM:
        if isinstance(_KXM[k], Exception): raise _KXM[k]
        return _KXM[k]
    _KXM[k] = RuntimeError('kalshi unreachable earlier this run')     # an outage is tried once per series and day, not per bet
    lo, hi = int(tip.timestamp()), int((tip + dt.timedelta(hours=10)).timestamp()); out = []; cur = ''
    for _ in range(20):
        d = get(f'{KX}/markets?series_ticker={series}&min_close_ts={lo}&max_close_ts={hi}&limit=1000' + (f'&cursor={cur}' if cur else ''))
        out += d.get('markets') or []; cur = d.get('cursor') or ''
        if not cur: break
    _KXM[k] = out; return out


def kalshi_price(row, side, tip):
    """cost per $1 payout at T-60 = ask + Kalshi taker fee 0.07 p (1-p). over = YES at the 'N+' strike = line; under = NO."""
    if row['line'] != math.floor(row['line']) + 0.5: return dict(kx='integer line, no Kalshi twin')
    try: M = kalshi_markets(SERIES[row['stat']], tip)
    except Exception as e: return dict(kx=f'kalshi error: {str(e)[:80]}')
    who = nm(row['player'])
    m = [x for x in M if x.get('floor_strike') == row['line'] and nm((x.get('title') or '').split(':')[0]) == who]
    if not m: return dict(kx='not listed')
    t = m[0]['ticker']; t60 = int((tip - dt.timedelta(minutes=60)).timestamp())
    try: C = get(f'{KX}/series/{SERIES[row["stat"]]}/markets/{t}/candlesticks?start_ts={t60 - 3 * 3600}&end_ts={t60}&period_interval=1').get('candlesticks') or []
    except Exception as e: return dict(kx=f'kalshi error: {str(e)[:80]}', kx_ticker=t)
    C = [c for c in C if c.get('end_period_ts', 0) <= t60]
    if not C: return dict(kx='no quote by T-60', kx_ticker=t)
    c = C[-1]
    yb = float((c.get('yes_bid') or {}).get('close_dollars') or 0); ya = float((c.get('yes_ask') or {}).get('close_dollars') or 0)
    ask = ya if side == 'over' else (1 - yb if yb > 0 else 0)
    if not (0 < ask < 1): return dict(kx='no ask at T-60', kx_ticker=t)
    return dict(kx='ok', kx_ticker=t, kx_ask=round(ask, 4), kx_cost=round(ask + 0.07 * ask * (1 - ask), 4), kx_quote_ts=c['end_period_ts'])


# ---------- summary + pass bar ----------
def boot(rows, key, draws=2000, seed=20261223):
    byd = collections.defaultdict(list)
    for r in rows: byd[r['day']].append(r[key])
    days = sorted(byd); rnd = random.Random(seed); sims = []
    for _ in range(draws):
        s = c = 0
        for d in rnd.choices(days, k=len(days)): s += sum(byd[d]); c += len(byd[d])
        sims.append(s / c)
    sims.sort(); return sims[int(0.05 * draws)], sims[int(0.95 * draws) - 1]


def verdict(n, roi, lo, hi):
    if n >= KILL_N and (roi < KILL_ROI or hi < 0): return 'KILL'
    if n >= PASS_N: return 'PASS' if roi > 0 and lo > 0 else 'NOT PASSED'
    return 'COLLECTING'


def summarize(rows):
    g = [r for r in rows if r.get('ret') is not None]
    n = len(g); s = dict(updated=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), model_hash=S.MODEL_HASH[:12], start=START,
                         pass_bar=f'PASS at {PASS_N}+ bets: ROI > 0 at FD/Caesars + 1.16c and 90% interval low end > 0. '
                                  f'KILL from {KILL_N} bets: ROI < {int(100 * KILL_ROI)}% or 90% interval high end < 0. No closing-line value.',
                         n=n)
    if n == 0: s.update(verdict='COLLECTING', roi=None, wl='0-0'); return s
    roi = sum(r['ret'] for r in g) / n; lo, hi = boot(g, 'ret') if n >= 2 else (roi, roi)
    w = sum(r['ret'] > 0 for r in g); l = sum(r['ret'] < 0 for r in g)
    kx = [r for r in g if r.get('kx_ret') is not None]
    s.update(roi=round(100 * roi, 2), lo90=round(100 * lo, 2), hi90=round(100 * hi, 2), wl=f'{w}-{l}', units=round(sum(r['ret'] for r in g), 2),
             verdict=verdict(n, roi, lo, hi), by_cell=dict(collections.Counter(f"{r['stat']} {r['side']}" for r in g).most_common()),
             kalshi=dict(n=len(kx), roi=round(100 * sum(r['kx_ret'] for r in kx) / len(kx), 2) if kx else None),
             last_day=max(r['day'] for r in g))
    return s


def main():
    args = sys.argv[1:]
    since = args[args.index('--since') + 1] if '--since' in args else START
    games = core60_games(since)
    key = os.environ.get('ODDS_API_KEY')
    if '--no-fetch' not in args:
        if not key: raise SystemExit('ODDS_API_KEY missing')
        print('pinnacle T-60 rows added', fetch_pin(games, key))
    have = set()
    old = []
    if os.path.exists(ROWS):
        for l in open(ROWS):
            try: r = json.loads(l)
            except Exception: continue
            if r.get('key') in have: continue          # a row duplicated by a merge counts once
            old.append(r); have.add(r['key'])
    tmp = tempfile.mkdtemp(prefix='nbablend_')
    try:
        print('core60 games staged', stage(tmp))
        R, tail = build(tmp); print('builder:', tail)
    finally: shutil.rmtree(tmp, ignore_errors=True)
    new = []; scored = 0
    for r in R:
        if r['day'] < since: continue
        scored += 1; S.score(r); b = S.pick(r)
        if not b: continue
        k = f"{r['gid']}|{r['stat']}|{r['pn']}"
        if k in have: continue
        win = None if r['y'] == r['line'] else ((r['y'] > r['line']) == (b['side'] == 'over'))
        g = games.get(r['gid']); tip = ts(g['start']) if g else None
        row = dict(key=k, day=r['day'], gid=r['gid'], eid=r['eid'], player=r['player'], team=r['team'], opp=r['opp'], stat=r['stat'],
                   line=r['line'], side=b['side'], price=round(b['price'], 4), cost=round(b['cost'], 4), p_blend=round(b['p'], 4),
                   p_market=round(r['fair'] if b['side'] == 'over' else 1 - r['fair'], 4), edge=round(b['edge'], 4),
                   p_model=round(r['pA'] if b['side'] == 'over' else 1 - r['pA'], 4), y=r['y'],
                   result='push' if win is None else ('win' if win else 'loss'), ret=round(S.ret(b['cost'], win), 4),
                   model_hash=S.MODEL_HASH[:12], paper=True, never_placed=True)
        if tip:
            kx = kalshi_price(r, b['side'], tip); row.update(kx)
            if kx.get('kx_cost'): row['kx_ret'] = round(S.ret(kx['kx_cost'], win), 4)
        new.append(row); have.add(k)
    new.sort(key=lambda x: (x['day'], x['key']))
    if '--dry' in args:
        for x in new[:20]: print(json.dumps(x))
        print(f'DRY: scored {scored} rows since {since}, {len(new)} bets; nothing written'); return
    if new:
        os.makedirs(os.path.dirname(ROWS), exist_ok=True)
        with open(ROWS, 'a') as f:
            for x in new: f.write(json.dumps(x, separators=(',', ':')) + '\n')
    summ = summarize(old + new); summ['rows_scored_since_start'] = scored
    os.makedirs(os.path.dirname(SUMMARY), exist_ok=True)   # 12/23 CI fail: a day with 0 new bets on a fresh sparse checkout has no data/state/
    with open(SUMMARY, 'w') as f: json.dump(summ, f, indent=1)
    print(f'NBA-BLEND scored {scored} rows since {since}, {len(new)} new paper bets; record {summ["wl"]} roi {summ.get("roi")} verdict {summ["verdict"]}')


if __name__ == '__main__':
    main()

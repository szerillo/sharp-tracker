#!/usr/bin/env python3
"""Live fills by the Polymarket sharp accounts (Sean, 11/2: follow the sharps). Every 5 minutes (prices_fast, trades group): for each
account on data/state/poly_sharps_list.json (top 200 by CLV, sharp/poly_rescore.py), pull its recent taker fills from
data-api.polymarket.com, keep pregame fills on game moneylines / spreads / totals (no UFC: the backtest was negative there) of $100+
risk-equivalent (shares x min(p, 1-p)), and append them to data/polymarket/sharp_fills.jsonl. Market metadata (question, type, line,
outcomes, tokens, start) comes from the Gamma API and is cached in data/polymarket/_sharp_meta.json (12/9: size-capped, old entries roll
to data/polymarket/_sharp_meta_parts/; read and written through sharp/meta_store.py).
12/30: a refused or failed request is an error, never "no fills" or "not a game". All requests together get FETCH_S + LOOK_S seconds, so this
job always reaches its alert and its save well inside the 7-minute step. One phone alert per outage, one when it is over (health()).
Usage: python3 loggers/poly_sharps.py"""
import os, json, gzip, time, threading, datetime as dt, urllib.request, urllib.error, urllib.parse
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
from sharp import meta_store         # 12/9: hot file + dated parts (the single file hit 48 MB)
import polydata                      # Data API v2 (v1 retired 11/2 and returned 410: no fills were logged 11/2 evening to 11/4)
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
PD = os.path.join(ROOT, 'data', 'polymarket'); LIST = os.path.join(ROOT, 'data', 'state', 'poly_sharps_list.json')
OUT = os.path.join(PD, 'sharp_fills.jsonl'); PROPS = os.path.join(PD, 'sharp_prop_fills.jsonl'); META = os.path.join(PD, '_sharp_meta.json'); STATE = os.path.join(PD, '_sharp_state.json')
D = "https://data-api.polymarket.com"; G = "https://gamma-api.polymarket.com"; MIN_USD = 100.0
LEAGUES = {'nfl', 'nba', 'nhl', 'cfb', 'cbb', 'mlb', 'wnba', 'epl', 'bun', 'ucl', 'mls'}   # cbb added 11/2: top 200 +0.39 CLV (z 3.0) on 2025-26
TYPES = {'moneyline': 'ml', 'spreads': 'spread', 'totals': 'total'}


FETCH_S = 100; LOOK_S = 40      # seconds for all account reads (normal: about 10) and all market lookups
STOP_AFTER = 20                 # failures in a row that end a round of requests: Polymarket is refusing, asking 400 more times changes nothing


class Refused(RuntimeError):
    """The request failed or was refused: there is no data, which is not the same as an empty answer."""


def get(url, end, tries=3):
    """JSON of one compressed request, or Refused. Never waits past `end` (time.monotonic)."""
    why = 'no time left'
    for i in range(tries):
        left = end - time.monotonic()
        if left <= 0.5: break
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sharp-tracker', 'Accept-Encoding': 'gzip'}), timeout=min(15, left)); b = r.read()
            return json.loads(gzip.decompress(b) if (r.headers.get('Content-Encoding') or '').lower() == 'gzip' else b)
        except urllib.error.HTTPError as e:
            why = f'HTTP {e.code}'
            if e.code != 429 and e.code < 500: break
        except Exception as e: why = type(e).__name__
        if i < tries - 1: time.sleep(max(0, min(1.5 * (i + 1), end - time.monotonic())))
    raise Refused(why)


def fills(w, end):
    d = get(f"{polydata.BASE}/trades?{urllib.parse.urlencode(dict(limit=100, user=w, takerOnly='true'))}", end)
    if not isinstance(d, dict) or not isinstance(d.get('data'), list): raise Refused('answer has no trade list')
    return [polydata._v1(t) for t in d['data']]


def markets(chunk, end):
    M = get(f"{G}/markets?" + '&'.join(f'condition_ids={c}' for c in chunk), end)
    if not isinstance(M, list): raise Refused('answer is not a market list')
    return M


def read_all(jobs, fn, seconds, workers=8, stop_after=STOP_AFTER):
    """fn(job, end) for every job -> ({job index: answer}, {reason: count}). Jobs that failed or were not reached have no answer. Returns by
    the deadline even when a connection hangs (daemon threads, not waited for)."""
    end = time.monotonic() + seconds; out = {}; why = {}; lock = threading.Lock(); st = dict(i=0, row=0, busy=workers, closed=False); done = threading.Event()
    def work():
        while True:
            with lock:
                if st['closed'] or st['i'] >= len(jobs) or st['row'] >= stop_after or time.monotonic() >= end:
                    st['busy'] -= 1
                    if not st['busy']: done.set()
                    return
                i = st['i']; st['i'] += 1
            try: r = fn(jobs[i], end); e = None
            except Exception as x: r = None; e = str(x) if isinstance(x, Refused) else type(x).__name__
            with lock:
                if st['closed']: return
                if e is None: out[i] = r; st['row'] = 0
                else: why[e] = why.get(e, 0) + 1; st['row'] += 1
    for _ in range(workers): threading.Thread(target=work, daemon=True).start()
    done.wait(max(0, end - time.monotonic()) + 1)
    with lock: st['closed'] = True
    return out, why


DOWN, UP = 'Sharp account fills: problem', 'Sharp account fills: working again'
ACC_SHARE = 0.2          # this share of the accounts unread = a bad run
MK_FAILS = 5             # failed market lookups in a row (over any number of runs) = a bad run
BAD_ROW = 3; BAD_12 = 6  # an outage opens after 3 bad runs in a row, or on a feed that comes and goes: 6 of the last 12. Never on one bad run
OPEN_S = 14 * 60         # and the last good run must be this old (overnight, runs are 15+ minutes apart anyway, so age alone says nothing)
CLOSE_S = 60 * 60        # over = no bad run for an hour, so a feed that comes and goes is one outage


def ntfy(title, msg):
    topic = os.environ.get('NTFY_TOPIC')
    if not topic: return False
    try: urllib.request.urlopen(urllib.request.Request(f"https://ntfy.sh/{topic}", data=msg.encode(), method='POST', headers={'Title': title, 'Priority': 'high' if title == DOWN else 'default'}), timeout=10); return True
    except Exception as e: print(f"[poly_sharps] ntfy failed: {type(e).__name__}", flush=True); return False


def last_sent():
    """DOWN / UP / None: the newest of our two messages in the phone topic's last 12 hours. The saved state is lost when a later step of the
    job is killed (nothing is committed), and without this every run of such an outage would alert again."""
    topic = os.environ.get('NTFY_TOPIC')
    if not topic: return None
    try:
        L = [json.loads(l) for l in urllib.request.urlopen(f"https://ntfy.sh/{topic}/json?poll=1&since=12h", timeout=10).read().decode().splitlines() if l.strip()]
        L = [m for m in L if m.get('title') in (DOWN, UP)]
        return max(L, key=lambda m: m.get('time') or 0)['title'] if L else None
    except Exception: return None


def health(st, n, miss, nb, bad_b, why, now=None):
    """Judge this run and send at most one alert per outage and one when it is over. n / miss = accounts / accounts not read; nb / bad_b =
    market lookups / failed ones. Kept in st['_health']. `open` is what reaches Telegram: sharp/audit.py turns it into a failed check and the
    Mac's watcher (tools/betting/tracker_ci_watch.py) sends that once, and once more when it clears. ntfy has had no topic since November."""
    now = now or time.time(); h = st.setdefault('_health', {})
    prev = h.get('ok_at') or max([v for k, v in st.items() if not k.startswith('_')] or [now])      # first run: the newest fill we hold
    h['mk'] = (h.get('mk') or 0) + bad_b if bad_b and 2 * bad_b >= nb else 0 if nb else h.get('mk') or 0
    acc = n > 0 and miss >= ACC_SHARE * n; mk = h['mk'] >= MK_FAILS; bad = acc or mk
    h['runs'] = ((h.get('runs') or []) + [int(bad)])[-12:]
    what = ' '.join(([f"{miss} of {n} sharp accounts could not be read."] if acc else []) + ([f"{h['mk']} market lookups in a row failed, so some fills cannot be tied to a game yet."] if mk else []))
    if bad:
        h['bad_at'] = now; print(f"[poly_sharps] ERROR: {what} {why}", flush=True)
        if not h.get('open') and (now - prev >= OPEN_S and h['runs'][-BAD_ROW:] == [1] * BAD_ROW or sum(h['runs']) >= BAD_12): h['open'] = now; h['told'] = False
        if h.get('open'): h['what'] = f"{what} Reasons: {why}"
        if h.get('open') and not h.get('told'): h['told'] = last_sent() == DOWN or ntfy(DOWN, f"{h['what']}. New sharp flags can be missing until this clears.")
        return
    if not h.get('open') and now - prev >= 30 * 60 and last_sent() == DOWN: h.update(open=now, bad_at=now, told=True)      # state was lost during an outage
    h['ok_at'] = now
    if h.get('open') and now - h.get('bad_at', 0) >= CLOSE_S:
        if h.get('told'): ntfy(UP, "The sharp accounts have been readable for an hour. Recent fills missed meanwhile were read again.")
        h['open'] = None; h['told'] = False


def main():
    if not os.path.exists(LIST): print('[poly_sharps] no account list'); return
    LS = json.load(open(LIST)); acc = {a['w']: a for a in LS['accounts']}
    for sp_ in LS.get('specialists') or []: acc.setdefault(sp_['w'], dict(w=sp_['w'], rank=None, specialist=sp_['sports'], since=sp_.get('since')))   # logged, not flagged (11/2: archive to test)
    st = json.load(open(STATE)) if os.path.exists(STATE) else {}
    meta = dict(meta_store.load(META))
    first = set(st.get('_unread') or []); order = sorted(acc, key=lambda w: w not in first)          # accounts missed last run go first
    got, why = read_all(order, fills, FETCH_S); res = {order[i]: T for i, T in got.items()}
    st['_unread'] = [w for w in order if w not in res]
    need = {t['conditionId'] for T in res.values() for t in T if t.get('conditionId') and (t['conditionId'] not in meta or 'stat' not in meta[t['conditionId']])}
    need = list(need); chunks = [need[i:i + 20] for i in range(0, len(need), 20)]
    ans, why2 = read_all(chunks, markets, LOOK_S, workers=4, stop_after=8)
    open_ = {c for i, ch in enumerate(chunks) if i not in ans for c in ch}          # not answered: unknown, which is not "not a game"
    health(st, len(acc), len(st['_unread']), len(chunks), len(chunks) - len(ans), {**why, **why2})
    for i, M in ans.items():
        for m in M:
            try: outs = json.loads(m.get('outcomes') or '[]'); toks = json.loads(m.get('clobTokenIds') or '[]')
            except Exception: outs, toks = [], []
            meta[m['conditionId']] = dict(type=TYPES.get(m.get('sportsMarketType')), stat=m.get('sportsMarketType'), q=m.get('question'), line=m.get('line'), outcomes=outs, tokens=toks,
                                          start=m.get('gameStartTime'), slug=(m.get('events') or [{}])[0].get('slug') or m.get('slug'),
                                          title=(m.get('events') or [{}])[0].get('title'))
        for c in chunks[i]: meta.setdefault(c, dict(type=None, stat=None))     # not returned (settled/closed): remember it, or it is refetched every run (11/4: minutes per run)
    seen = set()
    for fp in (OUT, PROPS):              # 12/30: props too, since an account held back below is read again (prop rows keep only the side bet)
        if not os.path.exists(fp): continue
        for l in open(fp):
            try: r = json.loads(l); seen.add((r['tx'], r['cond'], r.get('outcome') or r['bet']))
            except Exception: pass
    new = []; props = []
    for w, T in res.items():
        last = max(st.get(w, 0), acc[w].get('since') or 0)          # since: when the account joined the list, so its older bets are not read as new
        for t in T:
            ts = int(t.get('timestamp') or 0); c = t.get('conditionId'); m = meta.get(c) or {}
            if ts <= last or not m.get('start') or len(m.get('outcomes') or []) != 2: continue
            prop = not m.get('type') and bool(m.get('stat'))                # player / game props: archived only (11/2), never flagged
            if not m.get('type') and not prop: continue
            if not prop and (m.get('slug') or '').split('-')[0] not in LEAGUES: continue      # game lines: only leagues in the backtest
            start = dt.datetime.fromisoformat(m['start'].replace(' ', 'T').replace('+00', '+00:00')).timestamp()
            if ts >= start: continue
            p = float(t['price']); usd = float(t['size']) * min(p, 1 - p)
            if usd < MIN_USD or not 0.01 <= p <= 0.99: continue
            o = t.get('outcome'); outs = m['outcomes']
            if o not in outs: continue
            bet = o if t['side'] == 'BUY' else outs[1 - outs.index(o)]
            price = p if t['side'] == 'BUY' else 1 - p                 # what the account paid for the side it now holds
            k = (t.get('transactionHash'), c, bet if prop else o)
            if k in seen: continue
            seen.add(k)
            spk = {'epl': 'soccer', 'ucl': 'soccer', 'mls': 'soccer', 'bun': 'soccer'}.get(m['slug'].split('-')[0], m['slug'].split('-')[0])
            if prop:
                props.append(dict(ts=ts, w=w, rank=acc[w]['rank'], specialist=bool(acc[w].get('specialist')), cond=c, slug=m['slug'], stat=m['stat'], q=m.get('q'),
                                  line=m.get('line'), outcomes=outs, bet=bet, price=round(price, 4), usd=round(usd, 2), start=m['start'], tx=t.get('transactionHash')))
                continue
            new.append(dict(ts=ts, w=w, rank=acc[w]['rank'], both=spk in (acc[w].get('sport_top50') or []), specialist=bool(acc[w].get('specialist')), cond=c, slug=m['slug'], title=m.get('title'), mtype=m['type'], q=m.get('q'), line=m.get('line'),
                            outcomes=outs, outcome=o, side=t['side'], bet=bet, price=round(price, 4), size=float(t['size']), usd=round(usd, 2),
                            start=m['start'], tx=t.get('transactionHash')))
        if any(int(t.get('timestamp') or 0) > last and t.get('conditionId') in open_ for t in T): continue      # keep the place: these fills are read again next run
        if T: st[w] = max([last] + [int(t.get('timestamp') or 0) for t in T])
    with open(OUT, 'a') as f:
        for r in sorted(new, key=lambda r: r['ts']): f.write(json.dumps(r) + '\n')
    with open(PROPS, 'a') as f:                                      # prop fills: built up for a later test (Polymarket props were too thin on 11/2)
        for r in sorted(props, key=lambda r: r['ts']): f.write(json.dumps(r) + '\n')
    with open(STATE + '.tmp', 'w') as f: json.dump(st, f)
    os.replace(STATE + '.tmp', STATE); print('[poly_sharps]', meta_store.save(META, meta))
    print(f"[poly_sharps] {len(acc)} accounts ({len(st['_unread'])} unread), {len(open_)} markets unanswered, {sum(len(T) for T in res.values())} recent fills, {len(new)} new pregame game-line fills and {len(props)} prop fills of ${MIN_USD:.0f}+")


if __name__ == '__main__':
    main()

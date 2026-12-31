#!/usr/bin/env python3
"""Strict reads of Polymarket's public listing and trades for the account-list rebuild and the history pulls (12/30). A refusal is never "no
data": every call raises Refused, so an empty answer always means Polymarket really sent an empty one. Requests ask for compression (pages of
more than 50 events are refused without it) and use /events/keyset (the old /events?offset= address is marked retired, sunset 2026-05-01)."""
import gzip, json, time, urllib.request, urllib.error, urllib.parse
import polydata
BASE = "https://gamma-api.polymarket.com"
PAGE = 50          # an NBA event carries 500+ markets: 100 events can be a 98 MB answer


class Refused(RuntimeError):
    """The request failed or was refused. The caller has NO data; it does not have an empty answer."""


def get(url, tries=5, timeout=60, wait=2.0):
    why = None
    for i in range(tries):
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sharp-tracker', 'Accept-Encoding': 'gzip'}), timeout=timeout); b = r.read()
            return json.loads(gzip.decompress(b) if (r.headers.get('Content-Encoding') or '').lower() == 'gzip' else b)
        except urllib.error.HTTPError as e:
            try: body = e.read()[:200].decode('utf-8', 'replace')
            except Exception: body = ''
            why = f"HTTP {e.code} {body}".strip()
            if e.code != 429 and e.code < 500: break          # a plain refusal: asking again will not change it
        except Exception as e: why = f"{type(e).__name__}: {e}"
        if i < tries - 1: time.sleep(wait * (i + 1))
    raise Refused(f"{url.split('?')[0]}: {why}")


def page(base=BASE, cursor=None, limit=PAGE, **q):
    """One listing page -> (events, next cursor or None)."""
    if cursor: q['after_cursor'] = cursor
    d = get(f"{base}/events/keyset?{urllib.parse.urlencode(dict(q, limit=limit))}")
    if not isinstance(d, dict) or not isinstance(d.get('events'), list): raise Refused(f"{base}/events/keyset: answer has no event list")
    E = d['events']; nxt = d.get('next_cursor') or None
    if len(E) >= limit and not nxt: raise Refused(f"{base}/events/keyset: full page without a cursor for the next one")
    return E, nxt


def pages(base=BASE, max_events=200000, limit=PAGE, **q):
    """Every page of a listing (an empty page with a cursor is not the end). Raises, never stops short."""
    cur = None; seen = set(); n = 0
    while True:
        E, cur = page(base, cur, limit, **q); n += len(E)
        yield E
        if not cur: return
        if cur in seen: raise Refused(f"{base}/events/keyset: the same page came back twice")
        seen.add(cur)
        if n >= max_events: raise Refused(f"{base}/events/keyset: more than {max_events} events for {q}")


def trades(condition, max_rows=10000):
    """A market's taker fills, newest first, in the row shape of polydata.trades. Any failed page raises (polydata returns the pages before it)."""
    out = []; cur = None
    while True:
        d = get(f"{polydata.BASE}/trades?{urllib.parse.urlencode(dict(limit=500, condition=condition, takerOnly='true', **({'cursor': cur} if cur else {})))}", timeout=30)
        if not isinstance(d, dict) or not isinstance(d.get('data'), list): raise Refused(f"trades of {condition}: answer has no trade list")
        out += [polydata._v1(t) for t in d['data']]; pg = d.get('pagination') or {}; cur = pg.get('next_cursor')
        if not d['data'] or not pg.get('has_more') or not cur or len(out) >= max_rows: return out[:max_rows]

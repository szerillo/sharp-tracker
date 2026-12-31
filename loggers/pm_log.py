#!/usr/bin/env python3
"""Polymarket prices, LOG ONLY (12/30). The two price jobs lost Polymarket on 2026-11-12: it refuses a page of more than 50 games without a
compression header, and both read the refusal as "no games" (docs/polymarket_price_gap_2026-11-12.md).
The one switch is PM_PRICES_LIVE in sharp/constants.py.
  off (now)  rows go to data/<sport>/ticks_pm/<ET date>/ and data/polymarket/log/<ET date>/, two folders no board, flag, close or bet code reads.
             One small file per run, never rewritten: a day file that grows is stored again in full by every commit, and one past 80 MB stops
             every price push (tools/size_guard.sh). The snapshot keeps the three lines nearest even per game and market
  on         rows go back to data/<sport>/ticks/ and data/polymarket/, and best_price (sharp/fair.py) counts them with the fee
Every row carries its fee and cost (price + fee). These are prices of the global site; we bet at Polymarket US, whose fee is used."""
import gzip, json, os, sys, time, urllib.error, urllib.parse, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from sharp import constants as C
BASE = "https://gamma-api.polymarket.com"; PAGE = 50; MAX_PAGES = 40


class Refused(RuntimeError):
    """The listing was refused or failed: no data, which is not the same as no games."""


def live(): return bool(C.PM_PRICES_LIVE['value'])


def get(url, tries=3, timeout=30, stop=lambda: False):
    why = 'out of time'
    for i in range(tries):
        if stop(): break
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'sharp-tracker', 'Accept-Encoding': 'gzip'}), timeout=timeout); b = r.read()
            return json.loads(gzip.decompress(b) if (r.headers.get('Content-Encoding') or '').lower() == 'gzip' else b)
        except urllib.error.HTTPError as e:
            why = f'HTTP {e.code}'
            if e.code != 429 and e.code < 500: break
        except Exception as e: why = type(e).__name__
        if i < tries - 1: time.sleep(1.5 * (i + 1))
    raise Refused(why)


def open_events(tag, end_min, end_max, stop=lambda: False):
    """Open events of a tag that end between end_min (ISO) and end_max (datetime), soonest first. Raises Refused; never returns a short list."""
    import datetime as dt
    out = []; q = dict(tag_slug=tag, closed='false', order='endDate', ascending='true', end_date_min=end_min, limit=PAGE)
    for _ in range(MAX_PAGES):
        d = get(f"{BASE}/events/keyset?{urllib.parse.urlencode(q)}", stop=stop)
        if not isinstance(d, dict) or not isinstance(d.get('events'), list): raise Refused('answer has no event list')
        E = d['events']; out += E; q['after_cursor'] = d.get('next_cursor')
        if not q['after_cursor']: return out
        try:
            if E and dt.datetime.fromisoformat(E[-1]['endDate'].replace('Z', '+00:00')) > end_max: return out
        except Exception: pass
    raise Refused(f'more than {MAX_PAGES} pages')


def run_file(folder, day, now):
    d = os.path.join(folder, day); os.makedirs(d, exist_ok=True); return os.path.join(d, f'{now:%H%M%S}Z.jsonl.gz')


def main_lines(todo, keep=3):
    """[(event, market, last)] -> game lines only, per game and market type the `keep` lines priced nearest even."""
    by = {}
    for x in todo:
        if x[1].get('sportsMarketType') not in ('moneyline', 'spreads', 'totals'): continue
        try: off = abs(float(json.loads(x[1].get('outcomePrices') or '[]')[0]) - 0.5)
        except Exception: off = 1.0
        by.setdefault((x[0].get('slug'), x[1]['sportsMarketType']), []).append((off, len(by), x))
    return [x for (_, t), L in by.items() for _, _, x in (L if t == 'moneyline' else sorted(L, key=lambda v: v[0])[:keep])]


def fee(ask, ts):
    """{cost: price + net fee (what the board would rank by), fee, fee_gross (taken at the fill, before the weekly rebate)}"""
    if ask is None: return {}
    f = C.exch_fee('Polymarket', ask, ts); return dict(cost=round(ask + f, 5), fee=round(f, 5), fee_gross=round(C.exch_fee('Polymarket', ask, ts, routing=False), 5))


def near(levels, best, bid):
    """Dollars resting within 3 cents of the best price."""
    return round(sum(float(x['size']) * float(x['price']) for x in levels if (float(x['price']) >= best - 0.03 if bid else float(x['price']) <= best + 0.03)), 2)

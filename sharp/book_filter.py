"""12/29 (Sean: "just BC I can't bet at DK doesnt mean we shouldnt include for people who can ... build the stuff to be able to filter
results w/o certain books. and have hard and fast rules for WHEN we are tracking price for all books"). docs/PRICE_RULES.md.

THE PRICE RULE. Every flagged row stores the price at every book and exchange we read at four fixed moments:
  flag   the pass that flagged it (the record's price is taken here)
  p5     5 minutes after the flag (first read 5 to 25 minutes after)
  p60    60 minutes after the flag (first read 60 to 80 minutes after)
  t60    one hour before the start (last read 80 to 60 minutes before)
A moment before the flag or after the start is left out; nothing is copied in from another moment. A quote older than MAX_AGE is no price.

Row field (bet_log.json):  px = {moment: {'t': iso, 'by': {venue: cost}, 'read': [venues read at that moment]}}
  cost = implied probability of the price, the exchange's fee already in (bet_log.cost), at the row's own line.
  A venue in 'read' and not in 'by' had no line (or no fresh quote) at that moment. A venue not in 'read' was not looked at.
A row with no px (history, and lanes that keep one book) is read as: one venue read, its price = the row's own venue and price.

THE BOOK FILTER. For a chosen set of books / exchanges:
  ok        a chosen venue had the line at the moment: the row counts, priced at the best (lowest cost) chosen venue
  no_line   every chosen venue was read and none had it: not a bet for this reader, left out of the record
  unknown   a chosen venue was never read on this row: not countable (never shown as a win or a loss)
Records stay 1 unit flat: a favourite is bet to win 1u, even or plus money risks 1u (the page's flat1).
The page does the same sums in portal/book_filter.js; tests/test_book_filter_1229.py pins both against rows worked by hand."""
import bisect, datetime as dt, math

BOOKS = ('DK', 'FD', 'Caesars')
EXCHANGES = ('Novig', 'Kalshi', 'Polymarket', 'ProphetX')
ALL = BOOKS + EXCHANGES
LABEL_SHORT = {'DK': 'DraftKings', 'FD': 'FanDuel', 'Caesars': 'Caesars', 'Novig': 'Novig', 'Kalshi': 'Kalshi', 'Polymarket': 'Polymarket', 'ProphetX': 'ProphetX'}
MOMENTS = ('flag', 'p5', 'p60', 't60')
MAX_AGE = 20 * 60          # one cycle of the 20-minute tape. A flag price is a read in the 20 minutes up to and including the flag; older or later is no price
# 12/29 (Sean: "The public bet [to] I would put +3 instead of +6"): the public bet-to = the flag price + 3 points of price, never past
# -250 (0.714); a flag already past -250 shows itself. The page: portal/book_filter.js and portal/act_now.js carry the same two numbers.
BET_TO_PTS, BET_TO_CEIL = 0.03, 0.714
# Jan 1 (Sean: 6% across the board): and never more than 6% worse than the flag price (+150 = 42.4%, not 43%). A record counts a flag by the rule of its day.
WORSE, WORSE_FROM = 0.06, '2027-01-02T05:00:00Z'
WINDOW = 20 * 60           # 'N minutes after' = the first read from N to N + 20 minutes after the flag
_CANON = {'dk': 'DK', 'draftkings': 'DK', 'draft kings': 'DK', 'fd': 'FD', 'fanduel': 'FD', 'caesars': 'Caesars', 'williamhill_us': 'Caesars', 'czr': 'Caesars',
          'novig': 'Novig', 'kalshi': 'Kalshi', 'polymarket': 'Polymarket', 'pm': 'Polymarket', 'prophetx': 'ProphetX'}


def canon(v):
    """Our name for a venue, or None when it is not a book or exchange the filter knows (Pinnacle, BetRivers, a no-vig number...)."""
    return _CANON.get(str(v or '').strip().lower())


def moment_px(row, moment='flag'):
    """{'by': {venue: cost}, 'read': [venues]} for a row at a moment. No px on the row -> the one venue it stored (flag only)."""
    m = (row.get('px') or {}).get(moment)
    v, p = canon(row.get('venue')), row.get('price')
    own = {v: float(p)} if moment == 'flag' and v and isinstance(p, (int, float)) and not isinstance(p, bool) and 0 < p < 1 else {}
    if isinstance(m, dict) and isinstance(m.get('by'), dict):
        by = {canon(k): float(c) for k, c in m['by'].items() if canon(k) and isinstance(c, (int, float)) and 0 < c < 1}
        by.update(own)      # the row's own recorded price is always the flag price at its venue (a sharp flag's Polymarket price is not on the tape)
        return dict(by=by, read=sorted({canon(k) for k in (m.get('read') or []) if canon(k)} | set(by)))
    return dict(by=own, read=sorted(own))


def price_for(row, chosen, moment='flag'):
    """(status, cost, venue) for a row under a chosen venue set: 'ok' / 'no_line' / 'unknown' (see the module text)."""
    chosen = [c for c in (canon(x) for x in chosen) if c]
    m = moment_px(row, moment)
    have = {v: c for v, c in m['by'].items() if v in chosen}
    if have:
        v = min(sorted(have), key=have.get)
        return 'ok', round(have[v], 4), v
    if chosen and all(c in m['read'] for c in chosen): return 'no_line', None, None
    return 'unknown', None, None


def bet_to(price, flagged=None):
    """The worst price still worth taking for a flag at `price` (cost): + BET_TO_PTS, never past WORSE or BET_TO_CEIL; past
    BET_TO_CEIL already -> itself. flagged = for a record: a flag from before WORSE_FROM keeps + BET_TO_PTS alone."""
    if not isinstance(price, (int, float)) or isinstance(price, bool) or not 0 < price < 1: return None
    if price >= BET_TO_CEIL: return round(price, 4)
    b = round(min(price + BET_TO_PTS, BET_TO_CEIL), 4)
    return b if flagged and str(flagged) < WORSE_FROM else min(b, math.floor(price * (1 + WORSE) * 1e4 + 1e-6) / 1e4)


def counted(row, chosen, moment='flag'):
    """price_for() for a filtered RECORD: a chosen price past the bet-to is ('past', None, None). The board refused it at these books."""
    st, c, v = price_for(row, chosen, moment); bt = bet_to(row.get('price'), row.get('flagged'))
    return ('past', None, None) if st == 'ok' and bt is not None and c > bt + 1e-9 else (st, c, v)


def quote(row, chosen):
    """An OPEN row for a reader with `chosen` books: dict(status, price, venue, bet_to, inside, block). The bet-to always comes from the
    row's own flag price (the price that made it a bet); block says why it is not a bet for this reader, None when it is."""
    st, c, v = price_for(row, chosen); bt = bet_to(row.get('price'))
    if not [x for x in chosen if canon(x)]: return dict(status='unknown', price=None, venue=None, bet_to=bt, inside=False, block='no book or exchange is switched on')
    if st != 'ok':
        return dict(status=st, price=None, venue=None, bet_to=bt, inside=False, block='none of your books had this line at the flag' if st == 'no_line' else 'no price recorded at your books')
    inside = bt is None or c <= bt + 1e-9
    return dict(status='ok', price=c, venue=v, bet_to=bt, inside=inside, block=None if inside else 'past the bet-to at your books')


def starts(rows):
    """{venue: first day (YYYY-MM-DD) it has a recorded flag price on any row}."""
    out = {}
    for r in rows:
        d = str(r.get('flagged') or '')[:10]
        if len(d) != 10: continue
        for v in moment_px(r)['by']:
            if v not in out or d < out[v]: out[v] = d
    return out


def flat_units(price, won):
    """1 unit flat at `price` (cost): favourite bets to win 1u, even or plus money risks 1u. None when ungraded or the price is unusable."""
    if won not in (0, 0.5, 1) or not isinstance(price, (int, float)) or not 0 < price < 1: return None
    if won == 0.5: return 0.0
    if price > 0.5: return 1.0 if won == 1 else -price / (1 - price)
    return (1 - price) / price if won == 1 else -1.0


def flat_risk(price):
    return price / (1 - price) if price > 0.5 else 1.0


def record(rows, chosen, moment='flag'):
    """The record of `rows` for a chosen venue set, 1u flat. Rows the filter cannot price are counted apart, never graded."""
    out = dict(n=0, graded=0, w=0, l=0, p=0, units=0.0, risked=0.0, no_line=0, unknown=0, past=0, venues={})
    for r in rows:
        st, c, v = counted(r, chosen, moment)
        if st != 'ok': out[st] += 1; continue
        out['n'] += 1; out['venues'][v] = out['venues'].get(v, 0) + 1
        u = flat_units(c, r.get('won'))
        if u is None: continue
        out['graded'] += 1; out['units'] += u; out['risked'] += flat_risk(c)
        out['w' if r['won'] == 1 else 'l' if r['won'] == 0 else 'p'] += 1
    out['units'] = round(out['units'], 3); out['risked'] = round(out['risked'], 3)
    out['roi'] = round(100 * out['units'] / out['risked'], 1) if out['risked'] else None
    return out


def props_px(book_prices, flagged, read=BOOKS):
    """px for a prop row that stored every book's DECIMAL price at the flag (props_paper_1217 'book_prices'). Books only: no exchange is
    read by the public prop job, so an exchange-only filter reads 'unknown' on these rows until that data exists."""
    by = {}
    for b, d in (book_prices or {}).items():
        v = canon(b)
        if v and isinstance(d, (int, float)) and not isinstance(d, bool) and d > 1: by[v] = round(1 / d, 4)
    if not by: return None
    return dict(flag=dict(t=flagged, by=by, read=sorted(set(read) | set(by))))


def with_after(px, after):
    """px with the books' price read exactly 5 minutes after the flag (sharp/price_after.py) in place of the tape's later read. The exchanges
    keep the tape's price. A book read at 5 minutes without the number has no price there: the tape's later one is dropped."""
    if not after or not isinstance(after.get('by'), dict): return px
    rd = {canon(v) for v in after.get('read') or []} - {None}
    if not rd: return px
    old = (px or {}).get('p5') or {}; by = {v: c for v, c in (old.get('by') or {}).items() if v not in rd}
    by.update({canon(v): c for v, c in after['by'].items() if canon(v) in rd and isinstance(c, (int, float)) and 0 < c < 1})
    return {**(px or {}), 'p5': dict(t=after.get('t'), by=by, read=sorted(rd | set(old.get('read') or [])))}


def carry(old, new):
    """px of this build with what the last build already had. The 5-minute board job has no tape, so a moment it cannot read must not
    vanish from the page; a venue this build did look at always wins."""
    out = dict(new or {})
    for m, o in (old or {}).items():
        if m not in MOMENTS or not isinstance(o, dict) or not isinstance(o.get('by'), dict): continue
        n = out.get(m)
        if not n: out[m] = o; continue
        rd = set(n.get('read') or [])
        out[m] = dict(n, by={**{v: c for v, c in o['by'].items() if v not in rd}, **n['by']}, read=sorted(rd | set(o.get('read') or [])))
    return out or None


def _iso(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def _last(L, t, age):
    i = bisect.bisect_right(L, (t, 9)) - 1
    return L[i] if i >= 0 and t - L[i][0] <= age else None


def _first(L, lo, hi):
    i = bisect.bisect_left(L, (lo, -1))
    return L[i] if i < len(L) and L[i][0] <= hi else None


def moments(series, t0, st, read=None):
    """px for a game-line row from the tape. series = {venue: sorted [(unix time, cost)]} for the row's exact market / side / line
    (bet_log.Tape.s[key]); t0 = flag, st = start (unix). `read` = the venues the tape logs for this sport (default: those in series)."""
    S = {canon(v): L for v, L in (series or {}).items() if canon(v) and L}
    rd = sorted({c for c in (canon(x) for x in (read or S)) if c} | set(S))
    out = {}

    def put(name, t, pick):
        by = {}
        for v, L in S.items():
            x = pick(L)
            if x and 0 < x[1] < 1: by[v] = round(x[1], 4)
        if by: out[name] = dict(t=_iso(t), by=by, read=rd)

    if not S or not (st > t0): return out
    put('flag', t0, lambda L: _last(L, t0, MAX_AGE))
    for name, lag in (('p5', 300), ('p60', 3600)):
        lo = t0 + lag
        if lo < st: put(name, lo, lambda L, lo=lo: _first(L, lo, min(lo + WINDOW, st)))
    if st - 3600 > t0: put('t60', st - 3600, lambda L: _last(L, st - 3600, MAX_AGE))
    return out

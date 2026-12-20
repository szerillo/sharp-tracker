#!/usr/bin/env python3
"""NFL key numbers for line shopping and price caps (Sean GO, Dec 20 2026; research/process/NFL_KEY_NUMBERS_2026-12-20.md).

Pure functions, no network. Used by venue_compare.py (NFL spread / total / 1H spread / 1H total shopping across lines),
place_lock.py (key-number price check) and the sharp-tracker board (sharp/nfl_keys.py is a byte-for-byte copy; keep them equal).

WHAT A HALF POINT IS WORTH (cents, at a -110 starting price; research rule 9, already ~5 cents under the measured worth):
  full-game sides   3 = 20, 7 = 15, 6/10/14 = 10, every other number = 5
  full-game totals  5 per half point, 51 = 10, 38 = 0 (lands 0.7%)
  1H totals         20 = 20 (40 per full point); 17 when the game total <= 41, 23/24 when it is 43-50, 27 when it is 49+ = 15 (30 per
                    full point); 18/22/25/29 = 0 (dead, ~1%); second tier 16/30 = 10, 19 = 10 (8 in games over 42.5),
                    28 = 8, 21 = 6, 26 = 5; everything else 5
  (band edges follow the research rows, which pool games within 1.5 points: 17 up to a 41.5 game total (8.3% there), 23/24 43-50.5,
   27 from 49; the spec's "<=41 / 43-50 / 49+" with the .5 totals books actually post)
  1H sides          0 (tied at the half) = 15; 3 and 7 = 10 (worth 14-17, rule 8, minus the same ~5 cents of safety); everything else 5
A move through several numbers adds the cents. Cents are turned into implied probability at the -110 starting price
(20.5 vs 19.5 = 40 cents = -110 -> -150 = +0.0762), so the same move is worth the same win-probability at any price: 1H u19.5 at +115
(0.4651) = 1H u20.5 at 0.5413 (-118). The research's equal-value table says -117 from +115 and -165 from -120; this gives -118 / -164.

RULES BUILT HERE
  1/2  1H totals: 20 is the biggest number. When the game total is about 37-48 never take an under below 20 (19.5) or an over above 20
       (20.5) unless that price beats the right-side number by more than the cap. With no right-side quote, the reference is 20.5/19.5
       at -110, so a 1H u19.5 needs about +123 or better (rule 10 says break-even ~+125-130).
  3    1H 17 / 23 / 24 / 27 worth 30 cents a full point in the game-total bands above.
  5/6  full-game sides 3, 7, 6/10/14, rest.
  7    full-game totals 5 cents, 51 = 10, 38 = 0.
  8    1H side 0 = 15 cents a half point.
  9    shopping: the better number wins unless its price is worse by more than its worth (equivalent() comparison; quotes within
       TIE = 0.25 points of probability count as equal, so fee rounding never hands a tie to the worse number).
EXPERT TAILS: the posted line stays the bet. An alt line is used only when it is strictly better: a better number for the bettor at the
same or better price (expert_alt_ok). Key-number equivalence never moves an expert tail to a worse number or a pricier better number.
"""
import math

BASE = -110                      # starting price the cent figures were measured at
FG_SIDE = {3: 20, 7: 15, 6: 10, 10: 10, 14: 10, 0: 0}      # 0: a full-game tie is far under 1% (review r1 #10)
FG_SIDE_DEFAULT = 5
FG_TOTAL = {51: 10, 38: 0}
FG_TOTAL_DEFAULT = 5
H1_SIDE = {0: 15, 3: 10, 7: 10}
H1_SIDE_DEFAULT = 5
H1_TOTAL_DEAD = (18, 22, 25, 29)
H1_TOTAL_DEFAULT = 5
# second-tier 1H numbers (research table 2: 16 ~5%, 19 ~3-4.4%, 21/26/28 2-4%, 30 ~4%; ~3 cents a half point per 1% landing, minus safety).
# Live smoke 12/20: with 19 at the 5c default, BAL@PIT 1H u18.5 +135 outranked u19.5 +115; 19 lands ~3.9% in a 39.5 game.
# Review r2: the second tier keeps ~0-3 cents of safety (not 5); 21/26 held low per research rule 4 (20.5 -> 21.5 ~15c a full point,
# 26 weak); 19 = 10 only in game totals <= 42.5 (lands 3.9-4.4%), 8 above (2.8-3.1%). 24 at 51.5 (9.4%) / 27 at 43.5 (7.8%) stay at the
# default by the spec's bands.
H1_TOTAL_SECOND = {16: 10, 19: 10, 21: 6, 26: 5, 28: 8, 30: 10}
WRONG_SIDE_20_BAND = (37.0, 48.5)   # "game total about 37-48" (48.5 included: 48.5 games still land 20 ~9%)
H1_SHARE = 0.495                     # average 1H total = 49.5% of the game total (used only when the game total is unknown)
MARKETS = ('spread', 'total', '1h_spread', '1h_total')
TIE = 0.0025                     # quotes within a quarter point of probability (fee estimates, rounding) count as equal: the better number wins


# ---------- prices ----------
def prob(american):
    a = float(american)
    return 100.0 / (a + 100.0) if a > 0 else -a / (-a + 100.0)


def american(p):
    p = float(p)
    if not 0 < p < 1: raise ValueError(f'probability {p} out of range')
    return round(-100 * p / (1 - p)) if p > 0.5 else round(100 * (1 - p) / p)


def _from_cents(c):
    return c + 100.0 if c >= 0 else c - 100.0


def _cents(a):
    a = float(a)
    return a - 100.0 if a >= 100 else a + 100.0 if a <= -100 else 0.0


def cents_to_prob(c):
    """Implied-probability worth of c cents measured from -110 (40 -> 0.0762, 20 -> 0.0414). Negative c -> negative."""
    if c == 0: return 0.0
    s = 1 if c > 0 else -1
    return s * (prob(_from_cents(_cents(BASE) - abs(c))) - prob(BASE))


# ---------- markets ----------
def norm_market(market, period=None):
    """('spread','1h') -> '1h_spread'; '1H total' / '1h_total' / 'total' pass through. None if not an NFL line market we price."""
    m = str(market or '').lower().strip().replace(' ', '_').replace('-', '_')
    per = str(period or 'fg').lower().strip().replace(' ', '_').replace('-', '_')
    if m in ('spread', 'total') and per in ('1h', 'h1', 'first_half', '1st_half', 'half_1', '1st_h'): m = '1h_' + m
    for a in ('1st_half_', 'first_half_', 'h1_'):
        if m.startswith(a): m = '1h_' + m[len(a):]
    return m if m in MARKETS else None


def is_total(market): return market.endswith('total')


def guess_fg_total(market, line, fg_total=None):
    """The game total for the 1H bands: the given one, else the 1H line / 0.495 (1H 20.5 -> 41.4)."""
    if fg_total is not None: return float(fg_total)
    if market == '1h_total' and line is not None: return round(float(line) / H1_SHARE, 1)
    return None


def key_cents(market, k, fg_total=None):
    """Cents a half point is worth at integer k (k = the margin for sides, the points for totals)."""
    k = abs(int(k))
    if market == 'spread': return FG_SIDE.get(k, FG_SIDE_DEFAULT)
    if market == 'total': return FG_TOTAL.get(k, FG_TOTAL_DEFAULT)
    if market == '1h_spread': return H1_SIDE.get(k, H1_SIDE_DEFAULT)
    if market == '1h_total':
        if k == 20: return 20
        if k in H1_TOTAL_DEAD: return 0
        g = fg_total
        if g is not None:
            if k == 17 and g <= 41.5: return 15
            if k in (23, 24) and 43.0 <= g <= 50.5: return 15
            if k == 27 and g >= 49.0: return 15
        if k == 19 and g is not None and g > 42.5: return 8
        return H1_TOTAL_SECOND.get(k, H1_TOTAL_DEFAULT)
    raise ValueError(f'market {market} not priced here')


def better_dir(market, side):
    """+1 when a HIGHER line is better for the bettor (spread side as signed from the bettor, under), -1 for over."""
    s = str(side or '').lower()
    if is_total(market):
        if s.startswith('o'): return -1
        if s.startswith('u'): return 1
        raise ValueError(f'total side must be over/under, got {side!r}')
    return 1


def move_cents(market, side, line_from, line_to, fg_total=None):
    """Signed cents gained by betting line_to instead of line_from (positive = line_to is the better number). Half-point steps; landing on
    an integer or leaving one each count that integer's half-point worth. 19.5 -> 20.5 under = +40; -3 -> -3.5 = -20; -2.5 -> -3.5 = -40."""
    a, b = float(line_from), float(line_to)
    if abs(a * 2 - round(a * 2)) > 1e-9 or abs(b * 2 - round(b * 2)) > 1e-9:
        raise ValueError(f'lines must be on half points ({line_from}, {line_to})')
    if a == b: return 0
    g = guess_fg_total(market, a, fg_total)
    lo, hi = sorted((a, b)); tot = 0; x = lo
    while x < hi - 1e-9:
        nxt = x + 0.5
        k = x if abs(x - round(x)) < 1e-9 else nxt        # the integer this half step touches
        tot += key_cents(market, round(k), g)
        x = nxt
    sign = 1 if (b > a) == (better_dir(market, side) > 0) else -1
    return sign * tot


def move_prob(market, side, line_from, line_to, fg_total=None):
    """move_cents as implied probability (from -110). Positive = line_to is better, worth that much more price."""
    return cents_to_prob(move_cents(market, side, line_from, line_to, fg_total))


def equivalent(price, market, side, line, ref_line, fg_total=None):
    """The fee-inclusive price (0-1) of a quote at `line`, restated at ref_line: price - worth(ref_line -> line).
    Lower = cheaper. Compare quotes on different numbers with this."""
    return float(price) - move_prob(market, side, ref_line, line, fg_total)


def cap_at(cap, market, side, ref_line, line, fg_total=None):
    """A price cap written for ref_line, moved to `line` in equivalent terms (better number -> higher cap, worse -> lower)."""
    return None if cap is None else float(cap) + move_prob(market, side, ref_line, line, fg_total)


# ---------- rule 1: the wrong side of 20 ----------
def wrong_side_20(market, side, line, fg_total=None):
    """True for a 1H total under below 20 or over above 20 when the game total is ~37-48.5 (game total unknown -> 1H line / 0.495)."""
    if market != '1h_total' or line is None: return False
    g = guess_fg_total(market, line, fg_total)
    if g is None or not (WRONG_SIDE_20_BAND[0] <= g <= WRONG_SIDE_20_BAND[1]): return False
    s = str(side).lower(); L = float(line)
    return (s.startswith('u') and L < 20) or (s.startswith('o') and L > 20)


def right_side_line(side, line):
    """The nearest number on the right side of 20 (u19.5 -> 20.5, o20.5 -> 19.5; u19 -> 20.5)."""
    return 20.5 if str(side).lower().startswith('u') else 19.5


def wrong_side_ok(price, market, side, line, fg_total=None, right_price=None):
    """(ok, why). A wrong-side-of-20 quote is allowed only when it beats the right-side number in equivalent terms: against the best
    right-side quote when there is one, else against the right-side number at -110 (u19.5 then needs about +123)."""
    if not wrong_side_20(market, side, line, fg_total): return True, None
    rl = right_side_line(side, line)
    ref = prob(BASE) if right_price is None else float(right_price)
    need = ref - move_prob(market, side, line, rl, fg_total)          # its price must be at least this much cheaper
    p = float(price)
    if p < need - TIE:
        return True, None
    src = f'{rl:g} at {american(ref):+d}' if right_price is not None else f'{rl:g} at -110 (no {rl:g} posted)'
    return False, (f"1H {'under' if str(side).lower().startswith('u') else 'over'} {float(line):g} is the wrong side of 20 "
                   f"(lands ~9% in these games); it needs {american(need):+d} or better to match {src}, it is {american(p):+d}")


# ---------- shopping ----------
def shop(quotes, market, side, ref_line, fg_total=None, expert=False, cap=None):
    """Pick the best quote across lines. quotes: [{'line': L, 'price': fee-incl 0-1, ...}] (any extra keys are kept).
    Returns (best or None, ranked list). Each ranked row gets equiv (price restated at ref_line), cap_here (cap moved to its line),
    worth_cents (vs ref_line) and status 'ok' | 'over cap' | 'wrong side of 20' | 'not strictly better (expert)'.
    expert=True: only ref_line quotes and strictly-better alt lines (better number, price <= best ref_line price, or <= cap when the
    posted line has no quote) are eligible; key-number equivalence is never used to take a worse number.
    Ties in equiv go to the better number (rule 9: the better number wins unless its price is worse by more than the cap)."""
    rows = []
    for q in quotes:
        r = dict(q); L = float(q['line']); p = float(q['price'])
        r['worth_cents'] = move_cents(market, side, ref_line, L, fg_total)
        r['equiv'] = round(equivalent(p, market, side, L, ref_line, fg_total), 5)
        r['cap_here'] = None if cap is None else round(cap_at(cap, market, side, ref_line, L, fg_total) if not expert else cap, 5)
        r['status'] = 'ok'
        rows.append(r)
    right = {}
    for r in rows:
        if market == '1h_total' and not wrong_side_20(market, side, r['line'], fg_total):
            right[r['line']] = min(right.get(r['line'], 9), r['price'])
    for r in rows:
        if r['cap_here'] is not None and r['price'] > r['cap_here'] + 1e-9:
            r['status'] = 'over cap'; continue
        if not expert and wrong_side_20(market, side, r['line'], fg_total):
            rl = right_side_line(side, r['line'])
            ok, why = wrong_side_ok(r['price'], market, side, r['line'], fg_total, right.get(rl))
            if not ok: r['status'] = 'wrong side of 20'; r['why'] = why
    if expert:
        base = [r['price'] for r in rows if abs(r['line'] - ref_line) < 1e-9 and r['status'] == 'ok']
        lim = min(base) if base else cap
        for r in rows:
            if r['status'] != 'ok' or abs(r['line'] - ref_line) < 1e-9: continue
            if not _better_num(market, side, ref_line, r['line']):
                r['status'] = 'not strictly better (expert)'; r['why'] = 'worse number than the posted line'
            elif lim is None or r['price'] > lim + 1e-9:
                r['status'] = 'not strictly better (expert)'; r['why'] = 'better number but pricier than the posted line'
    if expert:   # expert: cheapest eligible price; an eligible alt is already <= the posted line's best price, ties -> better number
        key = lambda r: (round(r['price'], 4), -_dir_line(market, side, r['line']))
    else:
        key = lambda r: (round(r['equiv'], 4), -_dir_line(market, side, r['line']))
    ranked = sorted(rows, key=lambda r: (r['status'] != 'ok',) + key(r))
    if not expert and ranked and ranked[0]['status'] == 'ok':   # near-ties (within TIE) go to the better number (rule 9)
        lo = ranked[0]['equiv']
        near = [r for r in ranked if r['status'] == 'ok' and r['equiv'] <= lo + TIE + 1e-12]
        top = max(near, key=lambda r: (_dir_line(market, side, r['line']), -r['equiv']))
        ranked.remove(top); ranked.insert(0, top)
    best = ranked[0] if ranked and ranked[0]['status'] == 'ok' else None
    return best, ranked


def _better_num(market, side, ref_line, line):
    return (float(line) - float(ref_line)) * better_dir(market, side) > 1e-9


def _dir_line(market, side, line):
    return float(line) * better_dir(market, side)


def lock_check(d, price=None):
    """place_lock's key-number check (12/20). d = {market, side, line (the line being placed), ref_line (the asked/posted line; default
    = line), cap (fee-incl 0-1, written for ref_line; optional), price (fee-incl 0-1; the HIGHER of it and the order's price is checked),
    fg_total, expert (bool), ref_price (expert: best price on the posted line; an alt line must not cost more), right_price (best
    right-side-of-20 price, optional)}. Returns a plain-word block reason or None.
      - expert: never a worse number than the posted line; an alt line never above the posted cap (not moved).
      - ours: the price must fit the cap moved to this line in equivalent terms; a 1H total on the wrong side of 20 must beat the
        right-side number (right_price, else that number at -110)."""
    if not d: return None
    m = norm_market(d.get('market'), d.get('period'))
    if m is None: return f"nfl key check: market {d.get('market')!r} is not an NFL spread/total/1H line"
    side = d.get('side'); line = d.get('line')
    if line is None: return 'nfl key check: no line given'
    ref = d.get('ref_line', line)
    ps = [float(x) for x in (price, d.get('price')) if x is not None]   # review r1 #2: the order's own price can't be overridden lower
    if not ps: return 'nfl key check: no price given'
    p = max(ps); fg = d.get('fg_total'); cap = d.get('cap')
    sk = 'under' if str(side).lower().startswith('u') else 'over' if str(side).lower().startswith('o') else 'side'
    if is_total(m) and sk == 'side': return f'nfl key check: total side must be over/under, got {side!r}'
    if d.get('expert'):
        if float(line) != float(ref) and not _better_num(m, sk, ref, line):
            return f'expert tail: {float(line):g} is a worse number than the posted {float(ref):g}; never placed'
        if cap is not None and p > float(cap) + 1e-9:
            return f'expert tail: price {american(p):+d} past the posted cap {american(float(cap)):+d}'
        rp = d.get('ref_price')                                       # review r1 #12: an alt line no pricier than the posted line's best
        if rp is not None and float(line) != float(ref) and p > float(rp) + 1e-9:
            return f'expert tail: {float(line):g} at {american(p):+d} is pricier than the posted {float(ref):g} at {american(float(rp)):+d}'
        return None
    if cap is not None:
        c = cap_at(cap, m, sk, ref, line, fg)
        if p > c + 1e-9:
            return (f'price {american(p):+d} at {float(line):g} is past the cap moved to that number ({american(c):+d}; '
                    f'{american(float(cap)):+d} at {float(ref):g}, key-number worth {move_cents(m, sk, ref, line, fg)} cents)')
    ok, why = wrong_side_ok(p, m, sk, line, fg, d.get('right_price'))
    return None if ok else why


def neighbors(market, side, line, steps=2):
    """Lines to quote around `line`: +-0.5 .. +-steps*0.5 (default +-1 point)."""
    L = float(line)
    return [round(L + 0.5 * k, 1) for k in range(-steps, steps + 1)]


def note(market, side, ref_line, best, fg_total=None):
    """One plain-word line for alerts: which number won and why."""
    if not best: return 'no line within the cap'
    L = best['line']
    if abs(L - float(ref_line)) < 1e-9: return f'took the posted number {L:g}'
    c = move_cents(market, side, ref_line, L, fg_total)
    return (f"took {L:g} instead of {float(ref_line):g}: {'better' if c > 0 else 'worse'} number worth {abs(c)} cents "
            f"(key numbers), priced {american(best['price']):+d} = {american(best['equiv']):+d} at {float(ref_line):g}")


if __name__ == '__main__':
    import argparse, json
    a = argparse.ArgumentParser(description='NFL key-number equivalence: restate prices across lines')
    a.add_argument('--market', required=True, help='spread|total|1h_spread|1h_total')
    a.add_argument('--side', required=True); a.add_argument('--ref-line', type=float, required=True)
    a.add_argument('--fg-total', type=float)
    a.add_argument('--quote', action='append', default=[], help='LINE:AMERICAN e.g. 20.5:-117 (repeat)')
    a.add_argument('--expert', action='store_true')
    x = a.parse_args()
    qs = [dict(line=float(s.split(':')[0]), price=prob(float(s.split(':')[1])), american=s.split(':')[1]) for s in x.quote]
    b, r = shop(qs, x.market, x.side, x.ref_line, x.fg_total, expert=x.expert)
    for q in r: q['equiv_american'] = american(q['equiv'])
    print(json.dumps(dict(best=b, ranked=r, note=note(x.market, x.side, x.ref_line, b, x.fg_total)), indent=1))

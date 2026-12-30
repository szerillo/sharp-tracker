"""12/29 (Sean, 7:27 PM: the NHL favorite system should be ONE row that offers a choice, moneyline OR puck line -1.5, with a short note on both).

A rule in RULES keeps its one fill, one row and one board call (the puck line, as always). The row also carries the same team's moneyline:
  row['either'] = dict(ml=dict(price, venue, fair, at, now, now_venue),        price = what the moneyline cost when the row flagged ('at' = when it was read)
                       spread=dict(now, now_venue),                            the puck line's flag price stays in row['price']
                       p_win, prefer 'ml' | 'spread', why, note,               which one the study leans to at today's price, in plain words
                       won=dict(ml, spread), units_1u=dict(ml, spread))        both results, once the game is final
Nothing here changes a call, a size, a tag or the record: those still read the puck line. Which of the two we really bet is private
(tools/betting on Sean's Mac: either_bet.py + tracker_private.py grade the row on that one).

The lean (research/process/NHL_PL_VS_ML_1229.md, top-down, return at closing prices, 354 games since 2020-21): puck line only for a HOME favorite
under 57% to win; moneyline for 57% and up, and for every road favorite (road favorites under 57% also did better on the moneyline: +15% v +7%, 58 games).
Overall the two are NOT proven different (moneyline +7.7%, puck line +5.4%)
and the split was found after the fact, so the note says "leans", never more."""
RULES = {'nhl_pl_fav_strong_opp'}
SPLIT = 0.57
WHY = {'spread': 'favorites under 57% to win: puck line +18%, moneyline +11%, 199 games',
       'home': 'favorites at 57% or more: moneyline +4%, puck line -10%, 155 games',
       'away': 'road favorites: moneyline +4%, puck line -8%, 89 games'}
CAUTION = 'a lean, not proven'


def prefer(p_win, side):
    """-> ('ml' | 'spread', why) or (None, None) when the chance to win is not known. p_win = Pinnacle's no-vig chance (our fair price without it)."""
    if side not in ('home', 'away') or not isinstance(p_win, (int, float)) or isinstance(p_win, bool) or not 0 < p_win < 1: return None, None
    if side == 'home' and p_win < SPLIT: return 'spread', WHY['spread']
    return 'ml', WHY[side]


def american(p): return None if p is None or not 0 < p < 1 else -round(100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)
def _am(p): return 'no price' if american(p) is None else f'{american(p):+d}'


def quote(eq, side, team, ts, best_price):
    """The team's moneyline now -> dict(price, venue, fair, p_win, at); price None when no bettable venue has it. best_price = sharp.fair.best_price."""
    b = best_price(eq, 'ml', None, side, ts, team); fr = eq.fair('ml', None, side, ts, team) or {}
    pin = ((fr.get('detail') or {}).get('Pinnacle') or {}).get('p'); f = fr.get('fair')
    return dict(price=round(b[0]['cost'], 5) if b else None, venue=b[0]['venue'] if b else None, fair=round(f, 5) if f is not None else None,
                p_win=round(pin if pin is not None else f, 5) if (pin if pin is not None else f) is not None else None, at=ts)


def note(team, ml, spread, pick, why):
    """One line that names both bets."""
    head = f"Pick ONE: {team} moneyline {_am(ml)} or {team} -1.5 {_am(spread)}."
    return head + (f" Numbers lean {'moneyline' if pick == 'ml' else 'puck line'} ({why}; {CAUTION})." if pick else ' No lean: the chance to win could not be read.')


def on_fill(row, q):
    """Keep the first readable moneyline on the ledger fill. -> True when the fill changed."""
    if row.get('ml_alt') or not q or q.get('price') is None: return False
    row['ml_alt'] = {k: q[k] for k in ('price', 'venue', 'fair', 'at')}; return True


def view(f, q, team):
    """The live part for the board's fill f (system_fires.json). f['now'] = the puck line's best price now (American odds) or None."""
    n = f.get('now'); a = n.get('price') if isinstance(n, dict) else None; pl = None if a is None else (100 / (a + 100) if a > 0 else -a / (-a + 100))
    pick, why = prefer(q.get('p_win'), f.get('side'))
    return dict(ml=dict(now=q['price'], now_venue=q['venue']), spread=dict(now=round(pl, 5) if pl is not None else None, now_venue=n.get('venue') if pl is not None else None),
                p_win=q.get('p_win'), prefer=pick, why=why, note=note(team, q['price'], pl, pick, why), read_at=q['at'])


def for_row(fill, live, old=None):
    """The bet log's row['either'] from the ledger fill, the board's live part (None once the game left the board: keep the last one) and the last build."""
    src = live or old or {}; ml = dict(fill.get('ml_alt') or {}); last = src.get('ml') or {}
    return dict(ml=dict(price=ml.get('price'), venue=ml.get('venue'), fair=ml.get('fair'), at=ml.get('at'), now=last.get('now'), now_venue=last.get('now_venue')),
                spread=dict({k: (src.get('spread') or {}).get(k) for k in ('now', 'now_venue')}), **{k: src.get(k) for k in ('p_win', 'prefer', 'why', 'note', 'read_at')})


def grade(b, units):
    """Both results from the row's own margin (goals against the puck line; an NHL final always has a winner). units = bet_log.units."""
    e = b.get('either')
    if not isinstance(e, dict): return
    if b.get('won') is None or b.get('margin') is None or b.get('line') is None or b.get('excluded'): e.pop('won', None); e.pop('units_1u', None); return
    g = b['margin'] - float(b['line']); m = 1 if g > 0 else 0 if g < 0 else 0.5
    e['won'] = dict(ml=m, spread=b['won']); e['units_1u'] = dict(ml=units(e['ml'].get('price'), m, 1.0), spread=units(b.get('price'), b['won'], 1.0))


def records(bets):
    """{rule: {ml: {w, l, priced, units_1u}, spread: {...}}} over the graded rows that count. Units only where the price was saved: the moneyline is saved
    from 12/29 on, so older rows give a win-loss record and no units."""
    out = {}
    for b in bets:
        e = b.get('either')
        if not isinstance(e, dict) or not e.get('won') or b.get('counted') is False or b.get('in_record') is False: continue
        R = out.setdefault(b['rule'], {k: dict(w=0, l=0, priced=0, units_1u=0.0) for k in ('ml', 'spread')})
        for k in ('ml', 'spread'):
            w, u = e['won'][k], e['units_1u'][k]; R[k]['w'] += w == 1; R[k]['l'] += w == 0
            if u is not None: R[k]['priced'] += 1; R[k]['units_1u'] = round(R[k]['units_1u'] + u, 3)
    return out

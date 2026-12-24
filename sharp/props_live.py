#!/usr/bin/env python3
"""Prop price-gap paper leans, live (11/6; research in docs/props_2026-11-06.md). The backtest found US books pricing some prop UNDERS
better than Pinnacle's no-vig fair at the same line, and those unders winning: NBA threes unders 2453-2198 (+7.9%, 4 of 4 seasons), NHL
goalie-saves unders 99-54 (+24.9%), NHL shots-on-goal unders 1098-1075 (+5.3%).
Live: the Odds API current odds (same source as the backtest) for games starting in the next 3 hours; a lean when FD, Caesars or DK
prices the under 2%+ better than Pinnacle's no-vig fair at the same line. First time per game / player / market / line. Graded on the
ESPN box score after the game. Paper until it has a forward record.
Writes data/state/props_live.json (board) and data/state/props_paper.jsonl (record). Usage: ODDS_API_KEY=... python3 sharp/props_live.py"""
import os, sys, json, re, time, urllib.request, datetime as dt, unicodedata
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..')); sys.path.insert(0, ROOT)
from sharp.props_test import stat, nm
from sharp.team_names import espn_name
from sharp.fairprice import check as fair_check   # 11/7: power + proportional Pinnacle fair, the book's own fair, Pinnacle freshness
KEY = os.environ.get('ODDS_API_KEY'); API = 'https://api.the-odds-api.com/v4'
PLAN = {'nba': ('basketball_nba', 'player_threes', 'basketball/nba'), 'nhl': ('icehockey_nhl', 'player_total_saves,player_shots_on_goal', 'hockey/nhl'),
        'nfl': ('americanfootball_nfl', 'player_rush_yds,player_anytime_td', 'football/nfl')}
# 11/8 (docs/nfl_props_2026-11-08.md): NFL rushing-yards OUTLIER book. Pinnacle hangs one line, a bettable book hangs one line 4.5+ yards away,
# and 2+ other books sit within a yard of Pinnacle: bet the side the gap favours at the outlier (its line is lower -> over, higher -> under).
# 2023-26 one snapshot per game: 65-35, +21.9%, 4 of 4 seasons; 2.5-4 yards away was flat (+3.5%). 100 bets, so paper.
OUTLIER = {'nfl': dict(market='player_rush_yds', gap=4.5, agree=2)}
OTHER = 'betrivers,bovada,betonlineag'     # fetched to count agreement with Pinnacle; not bet
# 11/8 (docs/nfl_props_2026-11-08.md, Yes/No props): NFL anytime-touchdown YES where Pinnacle's Yes/No no-vig puts the scorer at 25-50% and
# FD / Caesars / DK pay 2%+ over that fair. 2023-26, one bet per player and game at the best price: 538-1033, +10.4%, every season positive
# (+12 / +7 / +12 / +8); scorers under 25% were -3.1%, so the band is the rule. Paper. NBA double-doubles and NHL anytime goals: nothing.
BINARY = {'nfl': dict(market='player_anytime_td', lo=0.25, hi=0.50, ev=0.02)}
BOOKS = {'fanduel': 'FD', 'williamhill_us': 'Caesars', 'draftkings': 'DK'}
PAPER = os.path.join(ROOT, 'data', 'state', 'props_paper.jsonl'); OUT = os.path.join(ROOT, 'data', 'state', 'props_live.json')
NOW = dt.datetime.now(dt.timezone.utc); EV_MIN = 0.02; STAKE = 0.25


def get(u):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker'}), timeout=30))
        except urllib.error.HTTPError as e:
            if e.code in (401, 404, 422): return None
            time.sleep(2 * (i + 1))
        except Exception: time.sleep(2 * (i + 1))
    return None


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def espn_event(sp, home, away, start):
    try: S = json.load(open(os.path.join(ROOT, 'data', sp, 'schedule.json')))
    except Exception: return None
    for k, e in S.items():
        try:
            if abs((ts(e['start'].replace('Z', ':00Z') if len(e['start']) == 17 else e['start']) - start).total_seconds()) > 5400: continue
        except Exception: continue
        # 12/17: Odds API names mapped to ESPN's spelling ('Los Angeles Clippers' -> 'LA Clippers'; sharp/team_names.py)
        if nm((e.get('home_team') or {}).get('displayName')) == espn_name(sp, home) and nm((e.get('away_team') or {}).get('displayName')) == espn_name(sp, away): return k
    return None


def main():
    rows = []
    if os.path.exists(PAPER):
        for l in open(PAPER):
            try: rows.append(json.loads(l))
            except Exception: pass
    seen = {r['key'] for r in rows}; new = 0
    QM = {}             # 12/23 (Sean): odds_id -> this pass's quotes, reused by the edge recheck below (no extra Odds API call)
    from sharp import props_recheck as _RC
    _fd_state = {}      # 12/17 4:30 PM: Pinnacle NBA game lines + roster cache for the threes underdog check, one fetch per pass
    if KEY:
        for sp, (sk, markets, _) in PLAN.items():
            evs = get(f"{API}/sports/{sk}/events?apiKey={KEY}") or []
            for e in evs:
                st = ts(e['commence_time']); h = (st - NOW).total_seconds() / 3600
                # 11/7 (Sean): the backtest priced every prop 10-14 min before tip; flag only inside the last hour (was 3 h)
                if not 0.15 < h <= float(os.environ.get('PROPS_H', 1)): continue
                d = get(f"{API}/sports/{sk}/events/{e['id']}/odds?apiKey={KEY}&regions=us,eu&markets={markets}&bookmakers=pinnacle,{','.join(BOOKS)}{',' + OTHER if sp in OUTLIER else ''}&oddsFormat=decimal")
                if not d: continue
                if sp in OUTLIER:
                    o_ = OUTLIER[sp]; L = {}       # player -> book -> {line: (over, under, ts)}
                    for b in d.get('bookmakers') or []:
                        for m in b['markets']:
                            if m['key'] != o_['market']: continue
                            for o in m['outcomes']:
                                if o.get('point') is None or o['name'] not in ('Over', 'Under'): continue
                                q_ = L.setdefault(o.get('description'), {}).setdefault(b['key'], {}).setdefault(o['point'], {})
                                q_[o['name'].lower()] = o['price']; q_['ts'] = m.get('last_update') or b.get('last_update')
                    for player, books in L.items():
                        P = books.get('pinnacle') or {}
                        pl = [ln for ln, v in P.items() if 'over' in v and 'under' in v]
                        if len(pl) != 1: continue
                        ln0 = pl[0]
                        for bk, name in BOOKS.items():
                            bl = [ln for ln, v in (books.get(bk) or {}).items() if 'over' in v and 'under' in v]
                            if len(bl) != 1 or abs(bl[0] - ln0) < o_['gap']: continue
                            agree = sum(1 for k2, B2 in books.items() if k2 not in (bk, 'pinnacle') and any(abs(ln - ln0) <= 1 for ln in B2))
                            if agree < o_['agree']: print(f'[props_live] skip {player} rush {bl[0]} at {name}: Pinnacle {ln0} but only {agree} other books near it'); continue
                            side = 'over' if bl[0] < ln0 else 'under'; v = books[bk][bl[0]]; price = v[side]
                            key = f"{e['id']}|{o_['market']}|{player}|{bl[0]}|{side}"
                            if key in seen: continue
                            seen.add(key); new += 1
                            rows.append(dict(key=key, sport=sp, odds_id=e['id'], espn=espn_event(sp, e['home_team'], e['away_team'], st), game=f"{e['away_team']} @ {e['home_team']}",
                                             start=e['commence_time'], market=o_['market'], player=player, line=bl[0], side=side, book=name, price=price, rule='outlier book',
                                             pin_line=ln0, gap=round(abs(bl[0] - ln0), 1), agree=agree, pin_over=P[ln0]['over'], pin_under=P[ln0]['under'],
                                             pin_ts=P[ln0].get('ts'), book_ts=v.get('ts'), flagged=NOW.strftime('%Y-%m-%dT%H:%M:%SZ')))
                    if sp in BINARY:
                        b_ = BINARY[sp]; Y = {}      # player -> book -> {'Yes': price, 'No': price, 'ts': ..}
                        for b in d.get('bookmakers') or []:
                            for m in b['markets']:
                                if m['key'] != b_['market']: continue
                                for o in m['outcomes']:
                                    if o['name'] not in ('Yes', 'No'): continue
                                    q_ = Y.setdefault(o.get('description'), {}).setdefault(b['key'], {}); q_[o['name']] = o['price']; q_['ts'] = m.get('last_update') or b.get('last_update')
                        for player, books in Y.items():
                            P = books.get('pinnacle') or {}
                            if 'Yes' not in P or 'No' not in P: continue
                            fy = (1 / P['Yes']) / (1 / P['Yes'] + 1 / P['No'])
                            if not b_['lo'] <= fy < b_['hi']: continue
                            best = max(((bk, v['Yes']) for bk, v in books.items() if bk in BOOKS and 'Yes' in v), key=lambda x: x[1], default=None)
                            if not best or fy * best[1] - 1 < b_['ev']: continue
                            key = f"{e['id']}|{b_['market']}|{player}|yes"
                            if key in seen: continue
                            fc = fair_check(P['Yes'], P['No'], best[1], None, None, P.get('ts'), books[best[0]].get('ts'), NOW, max_age=5)
                            if not fc['fresh']: print(f"[props_live] skip {player} anytime TD {BOOKS[best[0]]}: {fc['stale_why']}"); continue
                            seen.add(key); new += 1
                            rows.append(dict(key=key, sport=sp, odds_id=e['id'], espn=espn_event(sp, e['home_team'], e['away_team'], st), game=f"{e['away_team']} @ {e['home_team']}",
                                             start=e['commence_time'], market=b_['market'], player=player, line=0.5, side='over', book=BOOKS[best[0]], price=best[1], rule='anytime td',
                                             fair=round(fy, 4), fair_power=fc['pin_fair_power'], ev=round(100 * (fy * best[1] - 1), 1), ev_strict=fc['ev_strict'], pin_yes=P['Yes'], pin_no=P['No'],
                                             pin_ts=P.get('ts'), book_ts=books[best[0]].get('ts'), flagged=NOW.strftime('%Y-%m-%dT%H:%M:%SZ')))
                    continue
                Q = {}
                for b in d.get('bookmakers') or []:
                    for m in b['markets']:
                        for o in m['outcomes']:
                            if o.get('point') is None or o['name'] not in ('Over', 'Under'): continue
                            q_ = Q.setdefault((m['key'], o.get('description'), o['point']), {}).setdefault(b['key'], {})
                            q_[o['name'].lower()] = o['price']; q_['ts'] = m.get('last_update') or b.get('last_update')
                QM[e['id']] = Q
                for (mk, player, ln), B in Q.items():
                    P = B.get('pinnacle')
                    if not P or 'over' not in P or 'under' not in P: continue
                    fu = (1 / P['under']) / (1 / P['over'] + 1 / P['under'])
                    best = max(((bk, v['under']) for bk, v in B.items() if bk in BOOKS and 'under' in v), key=lambda x: x[1], default=None)
                    if not best or fu * best[1] - 1 < EV_MIN: continue
                    key = f"{e['id']}|{mk}|{player}|{ln}"
                    if key in seen: continue
                    bv = B[best[0]]
                    # 11/7 backtest (props grid, 2023-26): a Pinnacle quote 5+ min old lost (NBA 14-19, NHL 7-9); NBA threes only when the book's
                    # own no-vig is 4+ points below Pinnacle's; replaced 11/8 by EV 4%+, see below. NHL keeps the 2% rule.
                    fc = fair_check(P['under'], P['over'], best[1], bv.get('under'), bv.get('over'), P.get('ts'), bv.get('ts'), NOW, max_age=5)
                    if not fc['ok']:
                        print(f"[props_live] skip {player} {mk} u{ln} {BOOKS[best[0]]} {best[1]}: {fc['stale_why'] or 'no edge on the power-devig fair'} ({fc['ev_strict']}%)"); continue
                    # 11/8 (docs/nfl_props_2026-11-08.md, Sean): the 4-point fair-gap filter was fit to the 10-minute snapshot and flipped at the
                    # 60-minute window the feed now uses (2-4 points was +13.3% there). EV 4%+ on the stricter Pinnacle fair holds at both windows
                    # (+11.6% at T-10, +11.2% at T-60, every season positive), so threes use that instead.
                    if mk == 'player_threes' and fc['ev_strict'] < 4:
                        print(f"[props_live] skip {player} threes u{ln} {BOOKS[best[0]]} {best[1]}: only {fc['ev_strict']}% EV on the strict fair (threes need 4%)"); continue
                    seen.add(key); new += 1
                    # 12/17 4:30 PM (Sean): the threes lane bets underdogs only. Stamp the player's team fav / dog on Pinnacle's game moneyline ONCE,
                    # here (same definition and price guard as the dog-B2B pilot). None = unreadable / unknown = no underdog = not a live bet.
                    fdx = {}
                    if sp == 'nba' and mk == 'player_threes':
                        try:
                            from sharp import props_paper_1217 as _P17f
                            fd_, why_ = _P17f.threes_favdog(get, API, KEY, e, st, player, _fd_state)
                        except Exception as ex_:
                            fd_, why_ = None, f'underdog check failed: {ex_!r}'
                        fdx = dict(favdog=fd_, favdog_why=why_) if why_ else dict(favdog=fd_)
                        print(f"[props_live] threes {player} u{ln}: team {fd_ or 'unknown'}{' (' + why_ + ')' if why_ else ''}")
                    rows.append(dict(key=key, sport=sp, odds_id=e['id'], espn=espn_event(sp, e['home_team'], e['away_team'], st), game=f"{e['away_team']} @ {e['home_team']}",
                                     **fdx,
                                     start=e['commence_time'], market=mk, player=player, line=ln, side='under', book=BOOKS[best[0]], price=best[1], fair=round(fu, 4),
                                     ev=round(100 * (fu * best[1] - 1), 1), pin_under=P['under'], pin_over=P['over'], book_over=bv.get('over'),
                                     fair_power=fc['pin_fair_power'], book_fair=fc['book_fair'], fair_gap=fc['fair_gap'], ev_strict=fc['ev_strict'],
                                     pin_ts=P.get('ts'), book_ts=bv.get('ts'), flagged=NOW.strftime('%Y-%m-%dT%H:%M:%SZ')))
                    _RC.stamp_flag(rows[-1], NOW)      # 12/23: the flag is the row's first edge verdict
    # 12/23 7:21 PM (Sean): recheck every open row's edge bar on every pass from the odds fetched above (sharp/props_recheck.py). Rows flagged
    # this pass keep their flag verdict; rechecks stop STOP_MIN (10) before the start. A failure prints and leaves the last verdict.
    try:
        _n_rc = _RC.recheck_main(rows, QM, NOW, NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), ev_min=EV_MIN)
        if _n_rc: print(f'[props_live] edge rechecked on {_n_rc} open rows')
    except Exception as ex:
        print(f'[props_live] edge recheck failed (last verdicts kept): {ex!r}')
    # 11/9 (Sean, list item 2): closing line value. In the last run before the start (signals run every 10 minutes, so inside 12 minutes
    # of the start), one Pinnacle-only call per game for the markets we flagged (1 credit per market). Stored on each row:
    #   close_line   Pinnacle's closing line for the player (props) - a move toward the side we took is line value even if the price is unknown
    #   close_fair   Pinnacle's closing no-vig probability for our side at OUR line (when Pinnacle still hangs that line)
    #   clv          100 x (close_fair - 1/price taken): points of probability we beat (+) or missed (-) the close by, at the book's price
    #   beat_fair    close_fair minus the no-vig fair we flagged at (did Pinnacle move toward our side?)
    if KEY:
        due = {}
        for r in rows:
            if r.get('close_ts') or r.get('won') is not None: continue
            m_ = (ts(r['start']) - NOW).total_seconds() / 60
            if 0 < m_ <= 12: due.setdefault((r['sport'], r['odds_id']), []).append(r)
        for (sp, oid), R in due.items():
            mks = ','.join(sorted({r['market'] for r in R}))
            d = get(f"{API}/sports/{PLAN[sp][0]}/events/{oid}/odds?apiKey={KEY}&regions=eu&markets={mks}&bookmakers=pinnacle&oddsFormat=decimal")
            Q = {}
            for b in (d or {}).get('bookmakers') or []:
                for m in b['markets']:
                    for o in m['outcomes']:
                        Q.setdefault((m['key'], nm(o.get('description'))), {})[(o['name'].lower(), o.get('point'))] = o['price']
            for r in R:
                r['close_ts'] = NOW.strftime('%Y-%m-%dT%H:%M:%SZ'); q = Q.get((r['market'], nm(r['player'])))
                if not q: r['close_note'] = 'Pinnacle off the market at the close'; continue
                if r['market'] == 'player_anytime_td':
                    y, n_ = q.get(('yes', None)), q.get(('no', None))
                    if y and n_: r['close_fair'] = round((1 / y) / (1 / y + 1 / n_), 4); r['close_line'] = 0.5
                else:
                    lines_ = sorted({pt for (nm_, pt) in q if ('over', pt) in q and ('under', pt) in q})
                    if lines_: r['close_line'] = min(lines_, key=lambda x: abs(x - r['line']))
                    ov, un = q.get(('over', r['line'])), q.get(('under', r['line']))
                    if ov and un:
                        fo = (1 / ov) / (1 / ov + 1 / un); r['close_fair'] = round(fo if r.get('side') == 'over' else 1 - fo, 4)
                if r.get('close_fair') is not None:
                    r['clv'] = round(100 * (r['close_fair'] - 1 / r['price']), 2)
                    if r.get('fair') is not None: r['beat_fair'] = round(100 * (r['close_fair'] - r['fair']), 2)
                elif r.get('close_line') is not None and r['close_line'] != r['line']:
                    r['close_note'] = f"Pinnacle closed at {r['close_line']} (no price at {r['line']})"
                if r['market'] != 'player_anytime_td' and r.get('close_line') is not None:
                    # line value: how far Pinnacle moved toward our side between the flag and the close, from Pinnacle's own line at the flag
                    # (the outlier rows bet a different number from Pinnacle's; the other rows bet Pinnacle's number)
                    ref = r.get('pin_line', r['line'])
                    r['line_value'] = round((r['close_line'] - ref) if r.get('side') == 'over' else (ref - r['close_line']), 1)
            print(f"[props_live] close check {sp} {oid}: {len(R)} leans, markets {mks}")
    # grade on the ESPN box score
    # 12/24 (Kirk): the player is found by athlete id, team and game, never by name alone; no clear player = ungraded (sharp/player_match.py)
    import sharp.player_match as PM
    box = {}; fix_ = PM.fixes()
    for r in rows:
        if r.get('won') is None and not r.get('espn') and ' @ ' in (r.get('game') or '') and ts(r['start']) <= NOW - dt.timedelta(hours=3.5):
            a_, _, h_ = r['game'].partition(' @ ')      # 12/17: rows logged before the team-name fix (no ESPN id) retry the lookup
            r['espn'] = espn_event(r['sport'], h_, a_, ts(r['start']))
        if not PM.needs_grade(r, NOW, fix_) or not r.get('espn') or ts(r['start']) > NOW - dt.timedelta(hours=3.5): continue
        k = (r['sport'], r['espn'])
        if k not in box:
            d = get(f"https://site.api.espn.com/apis/site/v2/sports/{PLAN[r['sport']][2]}/summary?event={r['espn']}")
            done_ = ((((d or {}).get('header') or {}).get('competitions') or [{}])[0].get('status') or {}).get('type', {}).get('completed')
            if not done_: box[k] = None; continue
            from sharp.props_test import summary_same_game
            if not summary_same_game(d, r['start']): box[k] = 'WRONG'      # 12/17: another day's game or no date -> ungraded, every row noted
            else: box[k] = PM.GameBox(d, r['sport'], get, NOW, fix_)
        if box[k] == 'WRONG': r['grade_note'] = 'ESPN event date missing or not this game (left ungraded)'; continue
        B = box[k]
        if B is None: continue
        st_, p = B.look(r)
        if st_ in ('hold', 'wait'): continue
        if p is None: r['won'] = 'void'; r['units'] = 0.0; continue
        v = stat(r['sport'], r['market'], p)
        if v is None: continue
        won = 0.5 if v == r['line'] else 1 if (v < r['line']) == (r.get('side', 'under') == 'under') else 0
        r['won'] = won; r['actual'] = v; r['units'] = round(STAKE * ((r['price'] - 1) if won == 1 else -1 if won == 0 else 0), 3)
    with open(PAPER, 'w') as f:
        for r in rows: f.write(json.dumps(r) + '\n')
    g = [r for r in rows if r.get('won') in (0, 0.5, 1)]
    rec = dict(n=len(g), won=sum(1 for r in g if r['won'] == 1), lost=sum(1 for r in g if r['won'] == 0), units=round(sum(r['units'] for r in g), 2))
    # 12/18 (Sean): per-market record so each board dropdown shows its own lane (saves vs shots vs assists vs threes), not the all-props total
    rec['by_market'] = {m: dict(n=len(v), won=sum(1 for r in v if r['won'] == 1), lost=sum(1 for r in v if r['won'] == 0), units=round(sum(r['units'] for r in v), 2))
                        for m in sorted({r.get('market') for r in g if r.get('market')}) for v in [[r for r in g if r.get('market') == m]]}
    c_ = [r for r in rows if r.get('clv') is not None]
    lv_ = [r for r in rows if r.get('line_value') is not None]
    if lv_: rec['line_value'] = dict(n=len(lv_), avg=round(sum(r['line_value'] for r in lv_) / len(lv_), 2), positive=sum(1 for r in lv_ if r['line_value'] > 0))
    if c_:    # 11/9: closing line value, overall and by rule (the faster read than wins and losses)
        rule_ = lambda r: r.get('rule') or ('threes under' if r['market'] == 'player_threes' else 'nhl under')
        rec['clv'] = dict(n=len(c_), avg=round(sum(r['clv'] for r in c_) / len(c_), 2), beat=sum(1 for r in c_ if r['clv'] > 0),
                          by_rule={k: dict(n=len(v), avg=round(sum(r['clv'] for r in v) / len(v), 2), beat=sum(1 for r in v if r['clv'] > 0))
                                   for k in sorted({rule_(r) for r in c_}) for v in [[r for r in c_ if rule_(r) == k]]})
        try:    # 12/17 (Sean): a promotion bar's "closing value > 0" counts only moved Pinnacle closes (sharp/promotion_bar.py)
            from sharp.promotion_bar import closing_value
            cv = closing_value(c_); rec['clv'].update(moved_n=cv['moved_n'], flat_n=cv['flat_n'], moved_avg=cv['clv_moved'], moved_ok=cv['ok'])
            for k, v in rec['clv']['by_rule'].items():
                cv = closing_value([r for r in c_ if rule_(r) == k]); v.update(moved_n=cv['moved_n'], moved_avg=cv['clv_moved'], moved_ok=cv['ok'])
        except Exception as e: print(f'[props_live] moved-close CLV skipped: {e}')
    open_ = [r for r in rows if r.get('won') is None and ts(r['start']) > NOW - dt.timedelta(hours=4)]
    # 12/9 (Sean via Kirk, lane reset, corrected 20:04 ET; sharp/lane_tiers.py): NHL props are two live lanes (saves under, SOG under) and
    # NBA threes unders stays live. Their open rows in this board copy carry lane / tier / live true, the flag the auto-bettor reads.
    # Rows of any other props lane (NFL anytime TD, paper) are left exactly as before. The paper record is unchanged.
    from sharp.lane_tiers import LANE_RESET_FROM, LIVE_LANES, PROPS_SPLIT, prop_size_u
    def lane_(r):
        if r['sport'] == 'nba' and r['market'] == 'player_threes': return 'nba_threes_under_gap'
        if r['sport'] == 'nhl': return PROPS_SPLIT.get(r['market'], 'nhl_prop_under_gap')
        return f"{r['sport']}_prop_under_gap"
    # 12/10 (Sean): live rows carry size_u (units; 1u = $500): 0.5 props default, nfl_pass_td_gap 0.25 (lane_tiers.PROPS_LANE_SIZE).
    # 12/17 r2 (Sean): a threes-lane row on the same player / stat / side as a live 0.25u threes pilot (stamped earlier) is NOT live: the two
    # lanes never both bet it. Unreadable pilot log -> every threes-lane row held off the board this pass (fail closed, printed).
    try:
        from sharp import props_paper_1217 as _P17
        _pk = _P17.pilot_held_keys(); _tb = lambda r: _P17.threes_blocked(r, _pk)
    except Exception as ex:
        print(f'[props_live] pilot keys unreadable, threes-lane rows held off the live board this pass: {ex!r}')
        _tb = lambda r: True
    def _yield(r):
        return lane_(r) == 'nba_threes_under_gap' and _tb(r)
    # 12/17 4:30 PM (Sean): threes-lane rows flagged from THREES_DOG_ONLY_FROM are live only when stamped favdog 'dog'; the others are PAPER
    # under the sub-lane nba_threes_under_gap_fav_paper (live False, never actionable).
    from sharp.lane_tiers import THREES_LANE, THREES_FAV_PAPER, threes_dog_ok
    def _favpaper(r):
        return lane_(r) == THREES_LANE and not threes_dog_ok(r)
    open_ = [dict(r, lane=THREES_FAV_PAPER, tier='paper', live=False, paper_only=True) if _favpaper(r)
             else dict(r, lane=lane_(r), tier='live', live=True, size_u=prop_size_u(lane_(r))) if lane_(r) in LIVE_LANES and not _yield(r)
             else (dict(r, lane=lane_(r), yielded_to_pilot=True) if lane_(r) in LIVE_LANES else r) for r in open_]
    # 12/17 4:30 PM (Sean: one bet per player / stat / side, never 1.0u on one player): a second live threes-lane row on the same game / player /
    # stat / side (another line) is not live; the first flagged keeps it. Any failure here holds every threes-lane row off this pass.
    try:
        from sharp.props_paper_1217 import Held as _Held
        _one = _Held()
        for i, r in enumerate(open_):
            if r.get('live') is True and r.get('lane') == THREES_LANE:
                if r in _one: open_[i] = dict(r, live=False, tier='paper', dup_player=True)
                else: _one.add(r)
    except Exception as ex:
        print(f'[props_live] threes one-per-player check failed, threes-lane rows held off the live board this pass: {ex!r}')
        open_ = [dict(r, live=False, tier='paper') if r.get('lane') == THREES_LANE else r for r in open_]
    # 12/9 (Kirk bet-sprint): prop lanes from sharp/props_paper_lanes.py log to their own file (CLV log kept there). Run BEFORE the board is
    # written; any failure is printed and swallowed, so the board above cannot change. 12/9 23:25 ET (Sean): their rows that pass
    # props_paper_lanes.is_live (lane in LIVE_LANES, fresh Pinnacle, positive strict-fair edge) go on the board with live true; others stay off it.
    try:
        from sharp import props_paper_lanes
        props_paper_lanes.run(KEY, get, API, PLAN, NOW, espn_event, window_h=float(os.environ.get('PROPS_H', 1)))
        for r in props_paper_lanes.load(props_paper_lanes.LOG):
            if r.get('won') is None and ts(r['start']) > NOW - dt.timedelta(hours=4) and props_paper_lanes.is_live(r):
                open_.append(dict(r, tier='live', live=True, size_u=prop_size_u(r.get('lane'))))
    except Exception as ex:
        print(f'[props_live] paper lanes failed (live board unaffected): {ex!r}')
    # 12/17 (Sean): 0.1u pilot rows from sharp/props_paper_1217.py already stamped live in earlier passes go on the board too
    _add_pilots(open_)
    open_[:] = _outcomes(open_)
    _espn_starts(open_)
    json.dump(dict(built=NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), record=rec, rows=open_, lanes=dict(live=sorted(LIVE_LANES), reset_from=LANE_RESET_FROM)), open(OUT, 'w'), indent=1)
    print(f'[props_live] {new} new, {len(open_)} open, record {rec}')
    # 12/16 (Sean, Dec 15 decision 10): NBA threes unders at a 3-hour window, PAPER ONLY, own file (sharp/props_threes_3h.py). Runs after the
    # board is written; any failure is printed and swallowed, so the live board, record and lanes above cannot change.
    try:
        from sharp import props_threes_3h
        props_threes_3h.run(KEY, get, API, NOW, espn_event)
    except Exception as ex:
        print(f'[props_live] threes 3h paper failed (live board unaffected): {ex!r}')
    # 12/17 (Sean, PROPS_FOLLOWUPS_2026-12-17): nine prop PAPER lanes (sharp/props_paper_1217.py), logging only. Runs after the board is
    # written; any failure is printed and swallowed, so the live board, record and lanes above cannot change.
    try:
        from sharp import props_paper_1217
        props_paper_1217.run(KEY, get, API, NOW, espn_event)
    except Exception as ex:
        print(f'[props_live] paper lanes 1217 failed (live board unaffected): {ex!r}')
    # 12/17 (Sean): pilot rows stamped live in THIS pass are added and the board rewritten (same rows + the new pilots), so they don't
    # wait for the next pass. Any failure leaves the board written above as it is.
    # 12/23 (Sean, edge recheck): the pilot rows already on the board are refreshed too (their recheck verdicts were stamped in that run),
    # so the placers see this pass's verdict, not the last pass's.
    try:
        _na = _add_pilots(open_); _nr = _refresh_pilots(open_)
        if _na or _nr:
            open_[:] = _outcomes(open_)
            _espn_starts(open_)
            json.dump(dict(built=NOW.strftime('%Y-%m-%dT%H:%M:%SZ'), record=rec, rows=open_, lanes=dict(live=sorted(LIVE_LANES), reset_from=LANE_RESET_FROM)), open(OUT, 'w'), indent=1)
            print(f'[props_live] board rewritten: {_na} new pilot rows, {_nr} pilot rows refreshed, {len(open_)} open')
    except Exception as ex:
        print(f'[props_live] pilot board rewrite failed (board above unaffected): {ex!r}')
    _RC.flush()       # 12/23: research log of every recheck (paper; never a bet rule)
    # 12/20 (Sean, docs/BOARD_ACTIONABLE_1220.md): prop queue + T-90 pre-check for the board's COMING UP list. Information only: writes
    # data/state/props_precheck.json and nothing else, runs last, any failure is printed and swallowed (the board above cannot change).
    try:
        from sharp import props_precheck
        props_precheck.run(KEY, get, API, NOW)
    except Exception as ex:
        print(f'[props_live] prop pre-check failed (live board unaffected): {ex!r}')


START_STAMP_MIN = 5    # 12/24: stamp ESPN's start when it differs from the Odds API commence_time by more than this


def stamp_espn_start(rows, espn_start):
    """12/24 (Sensabaugh bug: Odds API said 00:40Z, ESPN tipped 00:30Z, the placer bet 6 min after tip). espn_start(sport, espn_id) ->
    ISO start or None. When ESPN's start differs from the row's Odds API start by > START_STAMP_MIN minutes the row gets start_odds (the
    Odds API time, kept once), start_espn, and start = the EARLIER of the two (recheck stop, board and placers then use it). Board copy
    only (props_paper.jsonl keeps commence_time). Returns how many rows were stamped. Never raises."""
    n = 0
    for r in rows:
        try:
            if not r.get('espn'): continue
            e = espn_start(r.get('sport'), str(r['espn']))
            if not e: continue
            et = ts(e.replace('Z', ':00Z') if len(e) == 17 else e); ot = ts(r.get('start_odds') or r['start'])
            if abs((et - ot).total_seconds()) <= START_STAMP_MIN * 60: continue
            r.setdefault('start_odds', r['start'])
            r['start_espn'] = et.strftime('%Y-%m-%dT%H:%M:%SZ')
            r['start'] = min(et, ot).strftime('%Y-%m-%dT%H:%M:%SZ')
            n += 1
        except Exception as ex:
            print(f"[props_live] ESPN start stamp skipped for {r.get('key')}: {ex!r}")
    return n


def _espn_starts(open_):
    """ESPN starts for the open board rows: the live scoreboard (one read per sport and date, 8 s, no retries), else data/<sp>/schedule.json."""
    try:
        cache, sched = {}, {}
        def espn_start(sp, eid):
            if sp not in PLAN: return None
            r0 = next((r for r in open_ if r.get('sport') == sp and str(r.get('espn')) == eid), None)
            day = (ts(r0.get('start_odds') or r0['start']) - dt.timedelta(hours=5)).strftime('%Y%m%d') if r0 else NOW.strftime('%Y%m%d')
            if (sp, day) not in cache:
                try:
                    u = f"https://site.api.espn.com/apis/site/v2/sports/{PLAN[sp][2]}/scoreboard?dates={day}&limit=500"
                    j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'sharp-tracker'}), timeout=8))
                    cache[(sp, day)] = {str(e.get('id')): e.get('date') for e in j.get('events') or []}
                except Exception as ex:
                    print(f'[props_live] ESPN scoreboard {sp} {day} unreadable ({ex!r}); schedule.json used'); cache[(sp, day)] = {}
            if eid in cache[(sp, day)]: return cache[(sp, day)][eid]
            if sp not in sched:
                try: sched[sp] = json.load(open(os.path.join(ROOT, 'data', sp, 'schedule.json')))
                except Exception: sched[sp] = {}
            return (sched[sp].get(eid) or {}).get('start')
        n = stamp_espn_start(open_, espn_start)
        if n: print(f'[props_live] {n} rows: ESPN start differs from the Odds API by > {START_STAMP_MIN} min (start = earlier, start_espn stamped)')
    except Exception as ex:
        print(f'[props_live] ESPN start stamp failed (board unchanged otherwise): {ex!r}')


def _outcomes(open_):
    """12/19 ~8:45 PM (Sean): a row the placer scratched on the player's own Kalshi line (data/state/placer_outcomes.jsonl, no fill) goes off
    the live list (live False, scratched + reason); a not-fillable row stays live with the reason. Never raises (board unchanged)."""
    try:
        from sharp import record_outcomes
        return record_outcomes.board_rows(open_)
    except Exception as ex:
        print(f'[props_live] placer outcomes skipped (board unchanged): {ex!r}')
        return list(open_)


def _refresh_pilots(open_):
    """12/23: replace pilot rows already on the board with this pass's copy from the pilot log (fresh recheck stamps). Returns how many
    changed. Never raises: a failure prints and changes nothing."""
    try:
        from sharp import props_paper_1217
        fresh = {r.get('key'): r for r in props_paper_1217.board_rows(NOW)}
        n = 0
        for i, r in enumerate(open_):
            f = fresh.get(r.get('key'))
            if f is not None and f.get('recheck') != r.get('recheck'):
                open_[i] = f; n += 1
        return n
    except Exception as ex:
        print(f'[props_live] pilot refresh skipped (board unaffected): {ex!r}')
        return 0


def _add_pilots(open_):
    """Append open live 0.1u pilot rows (sharp/props_paper_1217.board_rows) whose key isn't on the board yet. Returns how many were added.
    Never raises: a failure prints and adds nothing."""
    try:
        from sharp import props_paper_1217
        have = {r.get('key') for r in open_}
        add = [r for r in props_paper_1217.board_rows(NOW) if r.get('key') not in have]
        open_.extend(add)
        return len(add)
    except Exception as ex:
        print(f'[props_live] pilot rows skipped (board unaffected): {ex!r}')
        return 0

if __name__ == '__main__':
    main()

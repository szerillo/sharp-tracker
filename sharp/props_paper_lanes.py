#!/usr/bin/env python3
"""Prop paper lanes (12/9, Kirk bet-sprint; candidates from docs/research/PROPS_SPLIT_1209.md, ids from sharp/lane_tiers.PAPER_CANDIDATES).

PAPER ONLY. These rows never reach the live board (data/state/props_live.json) or the auto-bettor: they go to their own log,
data/state/props_paper_lanes.jsonl, with tier 'paper' and live false, and the live props record is untouched.

The rules copy the backtest cells in sharp/props_test.py exactly: for every Pinnacle line that has both sides, Pinnacle's proportional
no-vig fair f for a side; a US book (FD, Caesars, DK) pays price p on that side at the same line; EV = f * p - 1.
  nhl_assists_gap        NHL player_assists, either side, EV 4%+    backtest US books 489 bets, +19.2%, 4 of 4 seasons
  nba_points_under_gap   NBA player_points, under only, EV 2%+      backtest US books 2,535 bets, +2.3%, 3 of 4 seasons
  nfl_pass_td_gap        NFL player_pass_tds, either side, EV 2%+   backtest US books 234 bets, +6.9%, 3 of 4 seasons
One row per game / market / player / line / side (the best of the three books), the first time it qualifies inside props_live's window
(9-60 min before the start). Pinnacle freshness and the stricter power-devig EV are stored (fresh, ev_strict) but do not filter, so the
forward sample matches the backtest rule; the split can be read later.
CLV vs Pinnacle: in the last run inside 12 minutes of the start, one Pinnacle-only call per game for the lane markets; close_fair = Pinnacle's
closing no-vig for our side at our line; clv = 100 x (close_fair - 1 / price); beat_fair = close_fair - flagged fair; close_line/line_value.
Graded on the ESPN box score (did not play = void), 0.25u flat paper stake like props_live.
Called at the very end of sharp/props_live.main() inside try/except, after the live board is written, so a failure here cannot change it."""
import json, os, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
LOG = os.path.join(ROOT, 'data', 'state', 'props_paper_lanes.jsonl')
RULES = {
    'nhl_assists_gap': dict(sport='nhl', market='player_assists', sides=('over', 'under'), ev_min=0.04),
    'nba_points_under_gap': dict(sport='nba', market='player_points', sides=('under',), ev_min=0.02),
    'nfl_pass_td_gap': dict(sport='nfl', market='player_pass_tds', sides=('over', 'under'), ev_min=0.02),
}
BOOKS = {'fanduel': 'FD', 'williamhill_us': 'Caesars', 'draftkings': 'DK'}
STAKE = 0.25


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def is_live(r):
    """12/9 23:25 ET (Sean): a row is a real-money bet when its lane is in LIVE_LANES, it was flagged from PROPS_LIVE_FROM on, and it passed the
    same Pinnacle check the live props lanes use (fresh quote, positive edge on the strict fair; props_live's fc['ok'])."""
    from sharp.lane_tiers import live_at, PROPS_LIVE_FROM, RELIVE_1217, ASSISTS_SHIN_EV_MIN      # 12/17: live_at keeps rows of lanes moved to paper live for earlier games
    if not (live_at(r.get('lane'), r.get('start')) and (r.get('flagged') or '') >= PROPS_LIVE_FROM and r.get('fresh') is True
            and (r.get('ev_strict') or 0) > 0): return False
    # 12/17 (Sean): a re-promoted lane's rows from its re-live time also need 4%+ EV on Pinnacle's Shin no-vig fair (stricter on long shots).
    # Missing / unreadable Pinnacle prices -> not live (fail closed). Rows for earlier games keep the rule they were bet under.
    if r.get('lane') in RELIVE_1217 and (r.get('start') or '') >= RELIVE_1217[r['lane']]:
        e = shin_ev(r)
        return e is not None and e >= ASSISTS_SHIN_EV_MIN
    return True


def rule_now(r):
    """12/19 (Sean, [assists record]): (ok, why) = would this row pass its lane's CURRENT entry rule, judged on the prices recorded at flag
    time and ignoring when it was flagged (no live-from dates)? The record of a live lane counts only rows that pass (lane_tiers section 17).
    Current rule: fresh Pinnacle quote and an edge on the strict power fair (ev_strict > 0); for a re-promoted lane (RELIVE_1217:
    nhl_assists_gap) also EV >= ASSISTS_SHIN_EV_MIN on Pinnacle's Shin no-vig fair. Missing / unreadable values fail closed, as live."""
    from sharp.lane_tiers import RELIVE_1217, ASSISTS_SHIN_EV_MIN
    if r.get('fresh') is not True: return False, 'Pinnacle quote not fresh (or not checked) at flag time'
    es = r.get('ev_strict')
    if isinstance(es, bool) or not isinstance(es, (int, float)) or not es > 0: return False, 'no edge on the strict Pinnacle fair at flag time'
    if r.get('lane') in RELIVE_1217:
        e = shin_ev(r)
        if e is None: return False, 'Pinnacle prices missing: Shin EV unreadable (fails closed)'
        if not e >= ASSISTS_SHIN_EV_MIN: return False, f'Shin EV {100 * e:+.2f}% below {100 * ASSISTS_SHIN_EV_MIN:g}%'
    return True, None


def shin_ev(r):
    """EV of the row's price on Pinnacle's Shin no-vig fair for its side (pin_over / pin_under at the row's line), or None."""
    try:
        from sharp.devig import devig_pair
        po, pu, p = float(r['pin_over']), float(r['pin_under']), float(r['price'])
        if po <= 1 or pu <= 1 or p <= 1: return None
        fo = devig_pair(1 / po, 1 / pu, 'shin')
        f = fo if r.get('side') == 'over' else 1 - fo if r.get('side') == 'under' else None
        return None if f is None else f * p - 1
    except Exception:
        return None


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def markets_for(sp): return sorted({r['market'] for r in RULES.values() if r['sport'] == sp})


def quotes(d):
    """(market, player, line) -> book -> {'over': p, 'under': p, 'ts': ..} from one Odds API event-odds response"""
    Q = {}
    for b in (d or {}).get('bookmakers') or []:
        for m in b.get('markets') or []:
            for o in m.get('outcomes') or []:
                if o.get('point') is None or o.get('name') not in ('Over', 'Under'): continue
                q = Q.setdefault((m['key'], o.get('description'), o['point']), {}).setdefault(b['key'], {})
                q[o['name'].lower()] = o['price']; q['ts'] = m.get('last_update') or b.get('last_update')
    return Q


def flag(sp, d, now, seen, fair_check=None):
    """New paper rows for one event's odds response d (pure apart from the optional fair_check helper). seen = keys already logged."""
    out = []
    if not d: return out
    Q = quotes(d)
    for lane, R in RULES.items():
        if R['sport'] != sp: continue
        for (mk, player, ln), B in sorted(Q.items(), key=lambda x: (x[0][0], str(x[0][1]), x[0][2])):
            if mk != R['market']: continue
            P = B.get('pinnacle') or {}
            if 'over' not in P or 'under' not in P: continue
            fo = (1 / P['over']) / (1 / P['over'] + 1 / P['under'])
            for side in R['sides']:
                f = fo if side == 'over' else 1 - fo
                best = max(((bk, v[side]) for bk, v in B.items() if bk in BOOKS and side in v), key=lambda x: x[1], default=None)
                if not best or f * best[1] - 1 < R['ev_min']: continue
                key = f"pl:{d.get('id')}|{mk}|{player}|{ln}|{side}"
                if key in seen: continue
                bv = B[best[0]]; other = 'under' if side == 'over' else 'over'
                row = dict(key=key, lane=lane, tier='paper', live=False, sport=sp, odds_id=d.get('id'),
                           game=f"{d.get('away_team')} @ {d.get('home_team')}", start=d.get('commence_time'), market=mk, player=player,
                           line=ln, side=side, book=BOOKS[best[0]], price=best[1], fair=round(f, 4), ev=round(100 * (f * best[1] - 1), 1),
                           pin_over=P['over'], pin_under=P['under'], pin_ts=P.get('ts'), book_ts=bv.get('ts'), flagged=iso(now))
                se = shin_ev(row)
                if se is not None: row['ev_shin'] = round(100 * se, 1)      # 12/17: shown on the row (is_live recomputes it)
                if fair_check:
                    try:
                        fc = fair_check(P[side], P[other], best[1], bv.get(side), bv.get(other), P.get('ts'), bv.get('ts'), now, max_age=5)
                        row.update(fair_power=fc['pin_fair_power'], ev_strict=fc['ev_strict'], fresh=fc['fresh'], stale_why=fc['stale_why'])
                    except Exception: pass
                seen.add(key); out.append(row)
    return out


def close(rows, d, now):
    """CLV vs Pinnacle at the close for rows of one game, from a Pinnacle-only odds response d (mutates rows)."""
    nm = _nm()
    Q = {}
    for b in (d or {}).get('bookmakers') or []:
        for m in b.get('markets') or []:
            for o in m.get('outcomes') or []:
                Q.setdefault((m['key'], nm(o.get('description'))), {})[(o['name'].lower(), o.get('point'))] = o['price']
    for r in rows:
        r['close_ts'] = iso(now); q = Q.get((r['market'], nm(r['player'])))
        if not q: r['close_note'] = 'Pinnacle off the market at the close'; continue
        lines_ = sorted({pt for (_, pt) in q if ('over', pt) in q and ('under', pt) in q})
        if lines_: r['close_line'] = min(lines_, key=lambda x: abs(x - r['line']))
        ov, un = q.get(('over', r['line'])), q.get(('under', r['line']))
        if ov and un:
            fo = (1 / ov) / (1 / ov + 1 / un); r['close_fair'] = round(fo if r['side'] == 'over' else 1 - fo, 4)
            r['clv'] = round(100 * (r['close_fair'] - 1 / r['price']), 2); r['beat_fair'] = round(100 * (r['close_fair'] - r['fair']), 2)
        elif r.get('close_line') is not None:
            r['close_note'] = f"Pinnacle closed at {r['close_line']} (no price at {r['line']})"
        if r.get('close_line') is not None:
            r['line_value'] = round((r['close_line'] - r['line']) if r['side'] == 'over' else (r['line'] - r['close_line']), 1)


def grade(r, box_player, stat):
    """Grade one row from its ESPN box line (None = did not play -> void)."""
    if box_player is None: r['won'] = 'void'; r['units'] = 0.0; return
    v = stat(r['sport'], r['market'], box_player)
    if v is None: return
    won = 0.5 if v == r['line'] else 1 if (v < r['line']) == (r['side'] == 'under') else 0
    r['won'] = won; r['actual'] = v; r['units'] = round(STAKE * ((r['price'] - 1) if won == 1 else -1 if won == 0 else 0), 3)


def record(rows):
    """Per-lane paper record + CLV (what the record card / accumulation check read).
    12/17 (Sean): clv_avg keeps every closed row for display; a promotion bar reads clv_moved (moved Pinnacle closes only,
    sharp/promotion_bar.closing_value). 'bar' = the lane's own promotion bar where one exists (advice only, never a tier change)."""
    try: from sharp.promotion_bar import closing_value, BARS
    except Exception: closing_value = BARS = None
    out = {}
    for lane in RULES:
        L = [r for r in rows if r.get('lane') == lane]; g = [r for r in L if r.get('won') in (0, 0.5, 1)]
        c = [r['clv'] for r in L if r.get('clv') is not None]
        out[lane] = dict(rows=len(L), graded=len(g), won=sum(1 for r in g if r['won'] == 1), lost=sum(1 for r in g if r['won'] == 0),
                         units=round(sum(r['units'] for r in g), 2), clv_n=len(c), clv_avg=round(sum(c) / len(c), 2) if c else None,
                         clv_beat=sum(1 for x in c if x > 0), last_flag=max((r['flagged'] for r in L), default=None))
        try:     # advice only: a failure here must never stop run() (props_live adds live lane rows to the board after it)
            cv = closing_value(L)
            out[lane].update(clv_flat_n=cv['flat_n'], clv_moved_n=cv['moved_n'], clv_moved=cv['clv_moved'], clv_ok=cv['ok'])
            if lane in BARS: out[lane]['bar'] = BARS[lane](rows)
        except Exception as e: out[lane]['bar_error'] = str(e)[:200]
    return out


def _nm():
    from sharp.props_test import nm
    return nm


def load(path=LOG):
    rows = []
    if os.path.exists(path):
        for l in open(path):
            try: rows.append(json.loads(l))
            except Exception: pass
    return rows


def run(key, get, api, plan, now, espn_event, window_h=1.0, path=LOG):
    """One pass from props_live.main(): flag in the window, close-check, grade, write the log. Returns (new, record)."""
    from sharp.props_test import stat, nm
    try: from sharp.fairprice import check as fair_check
    except Exception: fair_check = None
    rows = load(path); seen = {r['key'] for r in rows}; new = 0
    if key:
        for sp in sorted({R['sport'] for R in RULES.values()}):
            sk = plan[sp][0]
            for e in get(f"{api}/sports/{sk}/events?apiKey={key}") or []:
                st = ts(e['commence_time']); h = (st - now).total_seconds() / 3600
                if not 0.15 < h <= window_h: continue
                d = get(f"{api}/sports/{sk}/events/{e['id']}/odds?apiKey={key}&regions=us,eu&markets={','.join(markets_for(sp))}"
                        f"&bookmakers=pinnacle,{','.join(BOOKS)}&oddsFormat=decimal")
                if not d: continue
                nr = flag(sp, d, now, seen, fair_check)
                for r in nr: r['espn'] = espn_event(sp, e['home_team'], e['away_team'], st)
                rows += nr; new += len(nr)
        due = {}
        for r in rows:
            if r.get('close_ts') or r.get('won') is not None: continue
            m_ = (ts(r['start']) - now).total_seconds() / 60
            if 0 < m_ <= 12: due.setdefault((r['sport'], r['odds_id']), []).append(r)
        for (sp, oid), R in due.items():
            mks = ','.join(sorted({r['market'] for r in R}))
            close(R, get(f"{api}/sports/{plan[sp][0]}/events/{oid}/odds?apiKey={key}&regions=eu&markets={mks}&bookmakers=pinnacle&oddsFormat=decimal"), now)
    box = {}
    for r in rows:
        if r.get('won') is None and not r.get('espn') and ' @ ' in (r.get('game') or '') and ts(r['start']) <= now - dt.timedelta(hours=3.5):
            a_, _, h_ = r['game'].partition(' @ ')      # 12/17: rows logged before the team-name fix (no ESPN id) retry the lookup
            try: r['espn'] = espn_event(r['sport'], h_, a_, ts(r['start']))
            except Exception: pass
        if r.get('won') is not None or not r.get('espn') or ts(r['start']) > now - dt.timedelta(hours=3.5): continue
        k = (r['sport'], r['espn'])
        if k not in box:
            d = get(f"https://site.api.espn.com/apis/site/v2/sports/{plan[r['sport']][2]}/summary?event={r['espn']}")
            done_ = ((((d or {}).get('header') or {}).get('competitions') or [{}])[0].get('status') or {}).get('type', {}).get('completed')
            if not done_: box[k] = None; continue
            from sharp.props_test import summary_same_game
            if not summary_same_game(d, r['start']): box[k] = 'WRONG'      # 12/17: another day's game or no date -> ungraded, every row noted
            else:
                from loggers.box_scores import parse
                box[k] = {nm(n): v for n, v in parse(d).items()}
        if box[k] == 'WRONG': r['grade_note'] = 'ESPN event date missing or not this game (left ungraded)'; continue
        if box[k] is None: continue
        grade(r, box[k].get(nm(r['player'])), stat)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        for r in rows: f.write(json.dumps(r) + '\n')
    rec = record(rows)
    print(f'[props_paper_lanes] {new} new paper rows; ' + '; '.join(f"{k} {v['rows']} rows {v['won']}-{v['lost']} {v['units']:+}u clv {v['clv_avg']} (n {v['clv_n']}; moved closes {v.get('clv_moved_n')}, clv {v.get('clv_moved')})" for k, v in rec.items()))
    return new, rec

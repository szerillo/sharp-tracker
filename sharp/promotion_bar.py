"""Promotion bars for prop lanes (12/17, Sean on research/process/ASSISTS_PASSTD_DIVE_2026-12-17.md in the workspace).

READ-ONLY CHECKS. Nothing here changes a lane's status, size or alert; a lane moves only when Sean edits sharp/lane_tiers.py.

1. Closing value for every prop lane counts only rows where Pinnacle actually moved between the flag and the close.
   Pinnacle's assists / passing-TD prices are static on most games (assists: close = flag-time fair on 23 of 26 live rows), so on an unmoved
   row the "closing value" (close_fair - 1/price) is just the flag-time edge read back, and "closing value > 0" passed almost by default.
   moved(r): Pinnacle's closing no-vig for our side differs from the no-vig we flagged at (|close_fair - fair| >= 0.0001, i.e. beat_fair != 0)
   or Pinnacle closed at a different line. Rows with an unchanged close are counted and shown (flat_n) but never enter the average.
   The bar needs MIN_MOVED (15) moved rows with a close price at our line; fewer = "too few moved closes", which does NOT pass.

2. nhl_assists_gap (paper from 12/17) is promoted only if all three hold on NEW one-look rows:
   a. paper ROI > 0 on 150+ graded rows flagged from ASSISTS_FROM (Dec 18 00:00 ET, i.e. after Dec 17);
   b. wins beat the stricter POWER no-vig fair (row 'fair_power'): actual wins > sum of fair_power over those rows (needs 150+ rows that
      carry fair_power);
   c. closing value > 0 counted only on moved rows (check 1).
   One-look row = flagged 50+ minutes before the start, i.e. at the first look of props_live's 60-minute window, which is what the
   one-snapshot backtest measures (later looks were x1.4 of the assists volume and are reported separately, never counted).
Run: python3 -m sharp.promotion_bar   (prints the checks from data/state/props_paper_lanes.jsonl)"""
import datetime as dt

MOVED_EPS = 0.0001          # one hundredth of a probability point (beat_fair is stored rounded to 0.01 pts)
MIN_MOVED = 15              # moved closes needed before closing value is judged at all
STAKE = 0.25                # props_paper_lanes flat paper stake
ASSISTS_LANE = 'nhl_assists_gap'
ASSISTS_FROM = '2026-12-18T05:00:00Z'   # Dec 18 00:00 ET: "new rows after Dec 17"
ASSISTS_MIN_ROWS = 150
ONE_LOOK_MIN = 50           # minutes before the start


def _ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def moved(r):
    """True when Pinnacle's close differs from the flag (price at our line, or the line itself); None when there is no close to compare."""
    if r.get('close_line') is not None and r.get('line') is not None and r['close_line'] != r['line']: return True
    if r.get('close_fair') is None or r.get('fair') is None: return None
    return round(abs(r['close_fair'] - r['fair']), 4) >= MOVED_EPS     # round: a one-tick 0.0001 move is a move


def closing_value(rows, min_moved=MIN_MOVED):
    """Closing value over moved rows only. Returns n (rows with a close price), flat_n (unchanged close, excluded), moved_n, clv_moved
    (mean clv on moved rows, points), move_moved (mean beat_fair on moved rows: how far Pinnacle moved toward our side), ok, why."""
    c = [r for r in rows if r.get('clv') is not None]
    mv = [r for r in c if moved(r)]
    flat = len(c) - len(mv)
    avg = round(sum(r['clv'] for r in mv) / len(mv), 2) if mv else None
    bf = [r['beat_fair'] for r in mv if r.get('beat_fair') is not None]
    move = round(sum(bf) / len(bf), 2) if bf else None
    if len(mv) < min_moved: ok, why = False, f'too few moved closes ({len(mv)} of {len(c)}; need {min_moved}); unchanged closes are not counted'
    elif avg > 0: ok, why = True, f'closing value {avg:+.2f} pts on {len(mv)} moved closes ({flat} unchanged, not counted)'
    else: ok, why = False, f'closing value {avg:+.2f} pts on {len(mv)} moved closes (needs > 0)'
    return dict(n=len(c), flat_n=flat, moved_n=len(mv), clv_moved=avg, move_moved=move, ok=ok, why=why)


def one_look(r, minutes=ONE_LOOK_MIN):
    try: return (_ts(r['start']) - _ts(r['flagged'])).total_seconds() / 60 >= minutes
    except Exception: return False


def after(r, since):
    """flagged at or after since (parsed, so '+00:00' or fractional seconds compare correctly); unparseable = not counted"""
    try: return _ts(r['flagged']) >= _ts(since)
    except Exception: return False


def nhl_assists_bar(rows, since=ASSISTS_FROM, min_rows=ASSISTS_MIN_ROWS):
    """The 12/17 promotion bar for nhl_assists_gap. Returns dict(a, b, c, promote, why); promote is advice only.
    Rows = graded one-look rows (pushes count toward the 150; ROI = units / stake on decided rows, so a push adds 0 and never flips the sign).
    Voids are not graded rows."""
    L = [r for r in rows if r.get('lane') == ASSISTS_LANE and after(r, since) and one_look(r)]
    later = sum(1 for r in rows if r.get('lane') == ASSISTS_LANE and after(r, since) and not one_look(r))
    g = [r for r in L if r.get('won') in (0, 0.5, 1)]; d = [r for r in g if r['won'] in (0, 1)]
    units = sum(r.get('units') or 0 for r in g); roi = round(100 * units / (STAKE * len(d)), 1) if d else None
    a = dict(n=len(g), roi=roi, ok=bool(len(g) >= min_rows and roi is not None and roi > 0))
    pw = [r for r in d if r.get('fair_power') is not None]
    wins = sum(1 for r in pw if r['won'] == 1); exp = round(sum(r['fair_power'] for r in pw), 1)
    b = dict(n=len(pw), wins=wins, expected_power=exp, ok=bool(len(pw) >= min_rows and wins > exp))
    c = closing_value(L)
    why = []
    why.append(f"a. ROI {roi if roi is not None else '-'}% on {len(g)} new one-look rows (need > 0 on {min_rows}+): {'pass' if a['ok'] else 'not yet'}")
    why.append(f"b. {wins} wins vs {exp} expected on the power no-vig fair ({len(pw)} rows): {'pass' if b['ok'] else 'not yet'}")
    why.append(f"c. {c['why']}: {'pass' if c['ok'] else 'not yet'}")
    return dict(lane=ASSISTS_LANE, since=since, later_look_rows=later, a=a, b=b, c=c, promote=bool(a['ok'] and b['ok'] and c['ok']), why=why)


BARS = {ASSISTS_LANE: nhl_assists_bar}


def main():
    from sharp.props_paper_lanes import load, RULES
    rows = load()
    for lane in RULES:
        cv = closing_value([r for r in rows if r.get('lane') == lane])
        print(f"{lane}: closing value {cv['why']}; move toward our side on moved rows {cv['move_moved']}")
    res = nhl_assists_bar(rows)
    print(f"{ASSISTS_LANE} promotion bar (advice only): {'PASSES' if res['promote'] else 'not met'}")
    for w in res['why']: print('  ' + w)


if __name__ == '__main__':
    main()

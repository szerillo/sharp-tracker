"""12/9 lane reset (Sean via Kirk, Dec 9 17:53 ET; docs/research/LANE_RESET_1209.md). One table that decides which lanes are real money.

Sean's list: only these lanes may go live, at 0.25u with the existing caps, and only if their paper record passes the gate (n >= 30
graded and the 95% CI of ROI at our price not centered below 0; sharp/research/lane_stats.py):
  NHL late Kalshi flow (kalshi_nhl_flow) ............ passes: n 623, ROI +2.2% at our price (ask + Kalshi fee), CI -4.6 to +9.0 -> LIVE
  tennis 1st-set favourite (tennis_fs_fav) ......... ATP main draws only (the one tour level that passes part 1): n 32, +18.4% -> LIVE
  tennis favourite vs bigger server (tennis_serve_fav)  ATP main n 11 -> flag to Sean (paper)
  NHL home bounce-back (nhl_bounce_home_ml) ........ n 26 with replay rows -> flag to Sean (paper)
  NBA bad teams under (nba_badteams_under) ......... n 13 with replay rows -> flag to Sean (paper)
  NBA 1H under vs over teams (nba_1h_under_hot_over)  n 6 -> flag to Sean (paper; was tier B)
  fade the home dog, exchange (xch_homedog_fade) ... paper record passes, real-money rows' CI centered below 0 -> flag to Sean (paper)
EVERY other lane is paper for games starting from LANE_RESET_FROM (earlier games keep the call they had; no history is rewritten),
except PAPER_ALWAYS (part 6: cfb_q1_under_curve and nhl_p3_under_curve were never bet by Sean, so every row of theirs is paper and leaves
the real-money P&L) and RETIRED ('stale book price': no new rows are logged; its history stays, graded, as paper).
Watch signals are untouched (never bets). Re-promotion is Sean's call: edit LIVE_LANES."""
import json, os

LANE_RESET_FROM = '2026-12-10T00:30:00Z'      # games starting from here follow this table
LIVE_SIZE = 0.25
LIVE_LANES = {
    'kalshi_nhl_flow': dict(cat='lean C'),
    'tennis_fs_fav': dict(cat='tennis', levels=('ATP main',)),
}
PAPER_ALWAYS = {'cfb_q1_under_curve': 'Sean never bet it (12/9): every row is paper', 'nhl_p3_under_curve': 'Sean never bet it (12/9): every row is paper'}
RETIRED = {'stale_book': 'retired 12/9 (Sean): sample is big enough; history kept, no new rows', 'stale_book_sb4': 'retired 12/9 with stale_book (same angle, sb4 variant)'}
LIVE_CATS = ('system A', 'system B', 'lean C', 'tennis', 'sharp A', 'sharp B', 'sharp C')


def lane_of(b):
    """The lane a bet_log row belongs to: the rule for systems / curve / props / tennis / MMA / paper rules; grade x sport for sharp flags."""
    if b.get('src') == 'watch' or b.get('cat') == 'watch': return None
    if b.get('src') == 'sharp': return f"{b.get('cat')} {b.get('sport')}"
    return b.get('rule')


def tennis_level(ev):
    """ATP main / WTA main / Challenger / ITF / Qualifying / Team event / Unknown from the tracker's event record (data/tennis/events.json),
    the same rules as sharp/research/tennis_levels.py step 2. Only an ESPN ATP main-draw match is 'ATP main'."""
    if not ev: return 'Unknown'
    tn = (ev.get('tournament') or '').lower(); rd = (ev.get('round') or '').lower(); tour = (ev.get('tour') or '').lower()
    if 'billie jean king' in tn or 'davis' in tn: return 'Team event'
    if 'qualif' in rd or '- qualifiers' in tn: return 'Qualifying'
    if 'challenger' in tn or 'wta 125' in tn: return 'Challenger'
    if tour == 'itf' or 'itf' in tn: return 'ITF'
    if ev.get('source') == 'espn' and tour == 'atp': return 'ATP main'
    if ev.get('source') == 'espn' and tour == 'wta': return 'WTA main' if 'wta finals' in tn else 'WTA (main or 125: not separable here)'
    return 'Unknown'


def load_tennis_events(root):
    try: return json.load(open(os.path.join(root, 'data', 'tennis', 'events.json')))
    except Exception: return {}


def apply(b, tennis_events=None):
    """Set the lane-reset category on one bet_log row (call after the row's own category is set and its start is reconciled).
    Marks: b['lane'], b['lane_tier'] ('live' / 'paper' / 'retired'), b['lane_why']. A paper row of a rule lane becomes 'paper P' (it keeps
    its paper size, so paper records still grade it, and the board shows it as paper, never a bet); a sharp flag keeps its grade and gets
    b['lane_paper'] = True, which sizes it 0 (how sharp flags have always been papered)."""
    lane = lane_of(b)
    if lane is None: return b
    b['lane'] = lane
    if lane in RETIRED:
        b['lane_tier'] = 'retired'; b['lane_why'] = RETIRED[lane]; b['retired'] = True; b['cat'] = 'paper P'
        return b
    if lane in PAPER_ALWAYS:
        b['lane_tier'] = 'paper'; b['lane_why'] = PAPER_ALWAYS[lane]; b['cat'] = 'paper P'
        return b
    if (b.get('start') or '') < LANE_RESET_FROM: return b          # earlier games keep the call they had
    spec = LIVE_LANES.get(lane)
    if spec:
        lv = tennis_level((tennis_events or {}).get(str(b.get('event_id')))) if spec.get('levels') else None
        if not spec.get('levels') or lv in spec['levels']:
            b['lane_tier'] = 'live'; b['lane_why'] = 'live 12/9 (Sean list, passed the n >= 30 / CI gate)' + (f'; tour level {lv}' if lv else ''); b['cat'] = spec['cat']
            return b
        b['lane_tier'] = 'paper'; b['lane_why'] = f'paper 12/9: tour level {lv} is not eligible (only {", ".join(spec["levels"])})'; b['cat'] = 'paper P'
        return b
    b['lane_tier'] = 'paper'; b['lane_why'] = 'paper 12/9: not on Sean\'s live list, or did not pass the gate'
    if b.get('src') == 'sharp': b['lane_paper'] = True
    else: b['cat'] = 'paper P'
    return b


def size(b, size_now):
    """The row's size after the reset: 0 for a papered sharp flag, the live size for a live lane row, else unchanged."""
    if b.get('lane_paper'): return 0.0
    if b.get('lane_tier') == 'live': return LIVE_SIZE
    return size_now

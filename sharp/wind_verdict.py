"""Bet Labs verdicts for wind fills (Sean, 12/17: Bet Labs is the source; a game Bet Labs does not count is not a bet).

A wind fill (wind1014, wind1014_cold, wind1014_1h, cfb_wind14) counts in the bet log and the rule cards when Bet Labs' saved screen counts
the game, and is out (lapsed) when it does not. Live, sharp/systems.py fires and lapses wind fills on the latest Bet Labs pull that covers
the game (any pull taken before the start), so data/state/lapsed_fills.json already follows Bet Labs for new
games. This module carries the verdicts for games already played, data/state/betlabs_wind_verdicts.json, written by
sharp/research/wind_verdicts_backfill.py from Bet Labs' own 2026 past-picks lists (read-only pulls 11/24 and 12/17; games to 12/16), checked
against Bet Labs' saved season records. The tracker run never writes it. From 12/18 a no-model job on Sean's Mac
(tools/betting/wind_verdicts_job.sh in Kirk's workspace) pulls the past picks read-only every week (sharp/betlabs_wind_past.js), merges
them (sharp/research/wind_picks_merge.py), re-runs the backfill and pushes; a daily check (sharp/research/wind_verdict_stale.py) runs one
extra refresh and then alerts Sean when a played wind fill still has no verdict 3 days after the game.

adjust() applies it to a lapsed set:
  counted   -> never lapsed (Cincinnati @ Washington 11/23: lapsed on MySportsWeather, Bet Labs listed it at 11 mph and counts the win)
  not counted -> lapsed. 12/17 (Sean): this covers the fills flagged before SWITCH_TS too (they fired on MySportsWeather; about 25 graded
              fills Bet Labs never counted leave the record). APPLY_PRE_SWITCH = False would keep those as they were."""
import json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
PATH = os.path.join(ROOT, 'data', 'state', 'betlabs_wind_verdicts.json')
WIND_TAGS = {'wind1014', 'wind1014_cold', 'wind1014_1h', 'cfb_wind14'}
SCREEN = {'wind1014': 1772775, 'wind1014_cold': 1772775, 'wind1014_1h': 769171, 'cfb_wind14': 1783043}
SWITCH_TS = '2026-11-24T00:00:00Z'      # 11/24 (Sean via Kirk): wind rules fire on the Bet Labs pull from here on
APPLY_PRE_SWITCH = True                  # 12/17 (Sean): yes, the Bet Labs rule covers the pre-11/24 wind fills too


def load(path=None):
    try: d = json.load(open(path or PATH))
    except Exception: return {}
    f = d.get('fills') if isinstance(d, dict) else None      # review 12/17: a malformed file means no verdicts, never a crash
    return {k: v for k, v in f.items() if isinstance(v, dict)} if isinstance(f, dict) else {}


def adjust(lapsed, verdicts=None):
    """A new set: `lapsed` (fill ids) with the Bet Labs verdicts applied."""
    V = load() if verdicts is None else verdicts
    L = set(lapsed)
    for fid, v in (V if isinstance(V, dict) else {}).items():
        if not isinstance(v, dict): continue
        if v.get('counted') is True: L.discard(fid)
        elif v.get('counted') is False and (APPLY_PRE_SWITCH or (v.get('ts') or '') >= SWITCH_TS): L.add(fid)
    return L


def why(fid, verdicts=None):
    """Row text for a fill whose verdict decides it, else None."""
    v = (load() if verdicts is None else verdicts).get(fid)
    if not v: return None
    return v.get('src')

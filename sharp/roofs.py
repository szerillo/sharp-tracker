"""12/16 (Sean via Kirk; Duet 12.3): stadium roof table for the wind rules (wind1014, wind1014_1h, wind1014_cold, cfb_wind14).

Wind under a roof is not wind. On 11/7-8 wind1014 and wind1014_1h both fired on DAL @ IND at Lucas Oil Stadium (roof closed), and
before the 11/14 roof check cfb_wind14 fired on CMU @ EMU at Ford Field and wind1014 on LAC @ LAR under SoFi's canopy. This module is the
one place that decides "is this game under a roof?" for the wind rules, used by sharp/systems.py (no wind play) and sharp/bet_log.py
(a wind fill on a roofed game is out of the record).

Roof types:
  dome         fixed roof: always skipped
  canopy       SoFi Stadium (covered, open sides): always skipped for wind (11/14, Sean)
  retractable  skipped unless the game's roof status is known to be OPEN. Per-game status is read from data/<sport>/roof_status.json
               ({event_id: "open" | "closed"}), kept by hand from team announcements. No status = unknown = skipped and logged.
A venue not on the table is roofed when ESPN's schedule says indoor (treated as a dome), or (NFL) when the home team plays under a roof
(conservative: a roofed team's "home" game at a neutral site is skipped too, as before 12/16).
Every rule here only ever skips; nothing in this file can add a wind bet on a game the 11/14 check (systems.roofed) skipped, except a
retractable roof listed "open" for that game in roof_status.json."""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

# lowercase fragment of ESPN's venue name -> roof type
ROOF_TABLE = {
    # fixed roofs (NFL, college, bowls)
    'ford field': 'dome', 'u.s. bank stadium': 'dome', 'us bank stadium': 'dome', 'superdome': 'dome', 'allegiant stadium': 'dome',
    'alamodome': 'dome', 'tropicana field': 'dome', 'fargodome': 'dome', 'jma wireless dome': 'dome', 'carrier dome': 'dome',
    'kibbie dome': 'dome', 'uni-dome': 'dome', 'dakotadome': 'dome', 'holt arena': 'dome', 'alerus center': 'dome',
    'walkup skydome': 'dome', "dome at america's center": 'dome', 'the dome at america': 'dome',
    # retractable roofs
    'state farm stadium': 'retractable', 'mercedes-benz stadium': 'retractable', 'at&t stadium': 'retractable', 'nrg stadium': 'retractable',
    'reliant stadium': 'retractable', 'lucas oil stadium': 'retractable', 'santiago bernab': 'retractable', 'rogers centre': 'retractable',
    # covered, open sides
    'sofi stadium': 'canopy',
}
# NFL home teams that play under a roof (used when the venue name is missing or not on the table)
NFL_HOME_ROOF = {'ARI': 'retractable', 'ATL': 'retractable', 'DAL': 'retractable', 'HOU': 'retractable', 'IND': 'retractable',
                 'DET': 'dome', 'LV': 'dome', 'MIN': 'dome', 'NO': 'dome', 'LAR': 'canopy', 'LAC': 'canopy'}

_STATUS = {}
ERRORS = []      # problems with roof_status.json files (unreadable, wrong shape, bad value); systems.py writes them to system_fires.json


def _err(msg):
    if msg not in ERRORS:
        ERRORS.append(msg); print(f"::error::{msg}", file=sys.stderr); print(f"[roofs] ERROR {msg}")


def venue_name(rec):
    v = (rec or {}).get('venue')
    return ((v.get('fullName') if isinstance(v, dict) else v) or '').strip()


def roof_type(sport, rec, home=None):
    """'dome' | 'retractable' | 'canopy' | None (open air) for a schedule record."""
    v = venue_name(rec).lower()
    for k, t in ROOF_TABLE.items():
        if k in v: return t
    if (rec or {}).get('indoor'): return 'dome'
    if sport == 'nfl' and home in NFL_HOME_ROOF: return NFL_HOME_ROOF[home]
    return None


def game_status(sport, event_id, root=None):
    """Per-game roof status from data/<sport>/roof_status.json: 'open', 'closed' or None (unknown)."""
    p = os.path.join(root or ROOT, 'data', sport, 'roof_status.json')
    if p not in _STATUS:
        _STATUS[p] = {}
        if os.path.exists(p):      # fail loud: a bad entry falls back to 'unknown' (skipped, safe) but must be seen
            rel = os.path.relpath(p, root or ROOT)
            try:
                dup = set()
                def pairs(kv):
                    seen = {}
                    for k, v in kv:
                        if k in seen: dup.add(k)
                        seen[k] = v
                    return seen
                with open(p) as f: raw = json.load(f, object_pairs_hook=pairs)
                if not isinstance(raw, dict): raise ValueError('not a {event_id: "open" | "closed"} object')
                for k in sorted(dup):      # a game listed twice: never trust either value
                    _err(f"{rel}: game {k} is listed more than once; it counts as status unknown (no wind play)"); raw.pop(k, None)
            except Exception as e:
                _err(f"{rel} could not be read ({e}); every retractable-roof game counts as status unknown (no wind play)"); raw = {}
            for k, v in raw.items():
                kk = str(k).strip(); vv = str(v).strip().lower() if isinstance(v, str) else None
                if vv not in ('open', 'closed') or kk != str(k) or not kk.isdigit():
                    _err(f"{rel}: entry {k!r}: {v!r} is not an ESPN event id with \"open\" or \"closed\"; that game counts as status unknown (no wind play)"); continue
                _STATUS[p][kk] = vv
    s = _STATUS[p].get(str(event_id))
    return s if s in ('open', 'closed') else None


def wind_roof(sport, event_id, rec, home=None, root=None):
    """(skip, label, roof, status) for a wind rule on this game. skip=True means no wind play (and a past wind fill is out of the record)."""
    t = roof_type(sport, rec, home)
    if t is None: return False, '', None, None
    v = venue_name(rec) or (f"{home} home stadium" if home else 'stadium')
    st = game_status(sport, event_id, root)
    if t == 'dome': return True, f"{v}: fixed roof, no wind play", t, st
    if t == 'canopy': return True, f"{v}: covered (canopy), no wind play", t, st
    if st == 'open': return False, f"{v}: retractable roof listed OPEN for this game (data/{sport}/roof_status.json)", t, st
    if st == 'closed': return True, f"{v}: retractable roof listed closed for this game, no wind play", t, st
    return True, f"{v}: retractable roof, game-day status unknown, skipped (no wind play)", t, st


# 12/16 (Sean): wind fills on roofed games are out of BOTH records: the bet log (sharp/bet_log.py) and each rule card's "On this tracker"
# record (sharp/systems.py, from the fills ledger). One function so the two can never disagree. Records never follow later edits of
# roof_status.json (review 12/16): a fill flagged before ROOF_FROM on any roof is out (no game-day status was checked then); a fill
# flagged from ROOF_FROM on a retractable roof stays in (the engine only fires one when that game was listed open); a dome or canopy is
# always out.
WIND_TAGS = {'wind1014', 'wind1014_1h', 'cfb_wind14', 'wind1014_cold'}
ROOF_FROM = '2026-12-16T00:00:00Z'   # wind fills flagged from here were already roof-checked when they fired


def record_roofed(sport, rec, flagged):
    """(out, label) for a past wind fill on the game with schedule record rec, flagged at ISO time `flagged`."""
    if not rec: return False, ''
    home = rec.get('home') if sport == 'nfl' else None
    t = roof_type(sport, rec, home)
    if t is None: return False, ''
    v = venue_name(rec) or 'stadium'
    if (flagged or '') < ROOF_FROM: return True, f"{v}: {t} roof, fired before the roof check covered it"
    if t == 'retractable': return False, ''
    return True, f"{v}: {t} roof"

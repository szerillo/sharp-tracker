#!/usr/bin/env python3
"""12/18 (Sean OK: "anything that can help sharpen the record and provide signal is a plus unless you think it creates more noise").
Give old Polymarket sharp flags their game back (research/process/SHARP_BACKFILL_2026-12-18.md).

Why rows were blank: bet_log.py matched a flag to our schedule from its market title in data/polymarket/_sharp_meta.json, but it read
only the HOT file. Since 12/9 (sharp/meta_store.py) older titles roll into _sharp_meta_parts/, so 673 of 978 sharp rows lost their
title, their game id and their side. Fix, in this order, strict at every step (a step that is not sure leaves the row blank):

  1. title   the title from the merged cache (meta_store.load: parts + hot) or data/polymarket/_sharp_meta_backfill.json (titles
             fetched once from Polymarket's gamma API for flags missing from both), matched by sharp_live.map_rows exactly as before
             (start within 15 min, both team names in the title).
  2. game id the game id the flag log itself recorded when the flag fired (sharp_paper.jsonl 'event_id'), accepted only when that game
             is on our schedule, starts within 36 h of the flag's start, and the flag's own side names one of its two teams
             (or is Over / Under, or a soccer 'Will X win' that names one of them).
  3. slug    the two team codes in the Polymarket slug ('nba-was-orl-2026-11-02') against our schedule's codes in the same sport,
             start within 36 h. Exactly one game must match; more than one = ambiguous, left blank and counted.

Only fills event_id / sport / side / teams. Never touches grade, price, result, size, lane or tier."""
import re, datetime as dt
from sharp.teammatch import hit as team_hit, side as team_side

WINDOW_H = 36
SLUG_SPORT = {'ucl': 'soccer', 'epl': 'soccer', 'mls': 'soccer', 'bun': 'soccer', 'lal': 'soccer', 'sea': 'soccer', 'fl1': 'soccer'}
# Polymarket slug codes that differ from our schedule's (ESPN) codes; both sides of the pair must still name the same game
SLUG_ALIAS = {'was': 'wsh', 'gs': 'gsw', 'ny': 'nyk', 'no': 'nop', 'sa': 'sas', 'uta': 'utah', 'la': 'lar', 'wsh': 'was', 'gsw': 'gs',
              'nyk': 'ny', 'nop': 'no', 'sas': 'sa', 'utah': 'uta', 'lar': 'la', 'tb': 'tbl', 'tbl': 'tb', 'nj': 'njd', 'njd': 'nj',
              'lv': 'vgk', 'vgk': 'lv', 'mon': 'mtl', 'mtl': 'mon', 'cal': 'cgy', 'cgy': 'cal', 'clb': 'cbj', 'cbj': 'clb', 'jac': 'jax', 'jax': 'jac'}


def _t(s):
    if not s: return None
    try: return dt.datetime.fromisoformat(str(s).replace(' ', 'T').replace('Z', '+00:00').replace('+00:00:00', '+00:00')).timestamp()
    except Exception:
        try: return dt.datetime.fromisoformat(str(s).replace(' ', 'T').replace('+00', '+00:00')).timestamp()
        except Exception: return None


def flag_side(p, A, H):
    """The flag's side on game (A = away team, H = home team): 'over' / 'under' / 'home' / 'away' / 'not_home' / 'not_away', or None."""
    s = str(p.get('side') or '').strip(); sl = s.lower(); bet = str(p.get('bet') or '')
    if p.get('mtype') == 'total':
        if sl in ('over', 'under'): return sl
        b = bet.strip().lower()
        return 'under' if b.startswith('under ') else 'over' if b.startswith('over ') else None
    if sl in ('yes', 'no'):
        mq = re.match(r'^will (.+?) win', bet.lower())
        if not mq: return None
        ts = team_side(A, H, mq.group(1))
        return (ts if sl == 'yes' else 'not_' + ts) if ts in ('home', 'away') else None
    ts = team_side(A, H, sl)
    return ts if ts in ('home', 'away') else None


def _fill(row, ev, e, side, how):
    row.update(event_id=ev, sport=e['sport'], league=e.get('league'), away=e.get('away'), home=e.get('home'),
               away_name=(e.get('away_team') or {}).get('displayName'), home_name=(e.get('home_team') or {}).get('displayName'),
               game_start=e.get('start'), side_std=side, match_how=how)
    return how


def teams_ok(p, e, title=''):
    """Both teams of game e are named by the flag: its slug codes match the game's codes, or its title names both teams."""
    c = slug_codes(p.get('slug'))
    if c and _code_eq(c[1], e.get('away')) and _code_eq(c[2], e.get('home')): return True
    t = title or ''
    return bool(t) and team_hit(e.get('away_team'), t) and team_hit(e.get('home_team'), t)


def by_game_id(row, p, S, title=''):
    """Step 2. -> 'game id' when filled, else None. A total names no team, so a total also needs teams_ok (12/18: one flag-log game id
    on a college basketball total pointed at the wrong game; its title named St. Thomas vs. Minnesota). A team bet names its own team."""
    ev = p.get('event_id')
    if ev is None: return None
    e = S.get(str(ev))
    if not e or not e.get('away_team') or not e.get('home_team'): return None
    a, b = _t(e.get('start')), _t(p.get('start'))
    if a is None or b is None or abs(a - b) > WINDOW_H * 3600: return None
    if p.get('mtype') == 'total' and not teams_ok(p, e, title): return None
    side = flag_side(p, e['away_team'], e['home_team'])
    if side is None: return None
    return _fill(row, str(ev), e, side, 'game id')


def slug_codes(slug):
    """'nba-was-orl-2026-11-02' -> ('nba', 'was', 'orl'); None when the slug is not league-away-home-date."""
    m = re.match(r'^([a-z0-9]+)-([a-z0-9]+)-([a-z0-9]+)-\d{4}-\d{2}-\d{2}', slug or '')
    return (m.group(1), m.group(2), m.group(3)) if m else None


def _code_eq(slug_code, ours):
    o = (ours or '').lower()
    return bool(o) and (slug_code == o or SLUG_ALIAS.get(slug_code) == o)


def by_slug(row, p, S, by_sport=None):
    """Step 3. -> 'slug' when filled, 'ambiguous' when 2+ games fit, else None."""
    c = slug_codes(p.get('slug'))
    if not c: return None
    lg, ac, hc = c; sp = SLUG_SPORT.get(lg, lg); b = _t(p.get('start'))
    if b is None: return None
    pool = (by_sport or {}).get(sp) if by_sport is not None else [(k, v) for k, v in S.items() if v.get('sport') == sp]
    hits = []
    for ev, e in pool or []:
        a = _t(e.get('start'))
        if a is None or abs(a - b) > WINDOW_H * 3600: continue
        if _code_eq(ac, e.get('away')) and _code_eq(hc, e.get('home')): hits.append((ev, e))
    if len(hits) > 1: return 'ambiguous'
    if not hits: return None
    ev, e = hits[0]
    if not e.get('away_team') or not e.get('home_team'): return None
    side = flag_side(p, e['away_team'], e['home_team'])
    if side is None: return None
    return _fill(row, str(ev), e, side, 'slug')


def resolve(row, p, S, by_sport=None):
    """Steps 2-3 for a flag map_rows (step 1) left without a game. Mutates row like map_rows. -> how it was filled, 'ambiguous', or None."""
    if row.get('event_id'): return row.get('match_how') or 'title'
    return by_game_id(row, p, S, row.get('title') or '') or by_slug(row, p, S, by_sport)


def index_by_sport(S):
    out = {}
    for k, v in S.items(): out.setdefault(v.get('sport'), []).append((k, v))
    return out

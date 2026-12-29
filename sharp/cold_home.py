"""NFL cold: home team against a visitor not used to it. LIVE at 0.25u from 12/28 (Sean: "would like to implement this immediately").
Sean decides each bet by reply; it is never auto-placed (the Mac-side autobet_scope only lets the rain under through).

Research: workspace research/climate_1227 (PLAN.md, REPORT.md, REVIEW.md, first_half/result.txt). Top-down: judged on return only.
NOT a passed test: 82-45-4, +24.6% on 131 since 2006 at closing prices, +15.6% on 137 with a second temperature source; it needed 150 games.
Games at 35 to 36.5F went 10-23. The true edge is probably 2 to 5% and may be zero. The study used the actual temperature; this lane fires
on a forecast, which is untested. The first half was tested and was no better, so the bet is the full-game spread.
Rule (exactly the study's):
  - NFL regular season and playoffs, outdoor stadium, no neutral site.
  - Kickoff temperature 35F or colder, at least 20F below the VISITOR's normal and within 15F of the HOME team's normal.
  - A team's normal = 10-year average at 1 PM local at its home stadium for that ISO week (nfl_cold_normals.json, the study's own
    numbers; weeks 35 to 6). Indoor or usually-shut-roof
    team = 70F. That is why skipping every roofed home (retractable too, open or not) loses nothing: |35F or colder - 70F| is always over 15F.
  - Bet: home side, full-game spread, 0.25u, one per game (last in the priority order, so a home spread already bet gets no second bet).
Forecast: the FIRST Open-Meteo reading taken from DECIDE_H (4 h) down to LATEST_H (2.5 h) before kickoff (data/nfl/weather/weather.jsonl,
about every 20 minutes). The log only grows, so once that reading is in, the call never changes. No reading in that window, a reading with no
temperature, or one for another kickoff time or place = no bet and a phone alert (systems.py).
Stop: after COLD_LIVE_MAX (25) live bets, new fires go to the paper lane nfl_cold_home_paper for Sean's review."""
import datetime as dt, json, math, os

LIVE_TAG = 'nfl_cold_home'
PAPER_TAG = 'nfl_cold_home_paper'
TAGS = (LIVE_TAG, PAPER_TAG)
LIVE_FROM = '2026-12-28T17:00:00Z'      # games starting from noon ET Mon 12/28; the lane's record starts at zero
COLD_LIVE_MAX = 25
CUT, GAP, HOME = 35.0, 20.0, 15.0
DECIDE_H, LATEST_H = 4.0, 2.5
MISSED = []                             # games whose forecast never came in; systems.py sends one phone alert
DOME_NORMAL = 70.0
ROOF = {'ARI', 'ATL', 'DAL', 'DET', 'HOU', 'IND', 'LAR', 'LAC', 'LV', 'MIN', 'NO'}      # same teams as systems.ROOF_NFL / roofs.NFL_HOME_ROOF
ALIAS = {'WAS': 'WSH', 'LA': 'LAR'}
_TABLE_KEY = {'WSH': 'WAS'}              # the study's table says WAS
_C = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nfl_cold_normals.json')))


def P(s):
    return dt.datetime.fromisoformat(str(s).replace('Z', '+00:00'))


def num(x):
    return float(x) if isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) else None


def normal(team, day):
    """A team's normal for the ISO week of `day` (a date, New York; week 53 counts as 52), exactly the study's number. ValueError when unknown (no bet)."""
    team = ALIAS.get(team, team)
    if team in ROOF: return DOME_NORMAL
    k = _C['home'].get(_TABLE_KEY.get(team, team)); w = str(min(day.isocalendar()[1], 52))
    if not k or w not in _C['weeks'].get(k, {}): raise ValueError(f'no normal for {team} in the week of {day}')
    return float(_C['weeks'][k][w])


def rule(temp, home_normal, away_normal):
    """The study's test: 35F or colder, 20F or more below the visitor's normal, within 15F of the home normal. Missing number = False."""
    t, h, a = num(temp), num(home_normal), num(away_normal)
    if t is None or h is None or a is None: return False
    return t <= CUT and round(a - t, 6) >= GAP and round(abs(t - h), 6) <= HOME


def eligible(home, neutral, season_type):
    """Outdoor home stadium, not neutral, regular season (2) or playoffs (3). An unknown season type or neutral flag = not eligible."""
    home = ALIAS.get(home, home)
    return season_type in (2, 3) and neutral is False and home not in ROOF and _TABLE_KEY.get(home, home) in _C['sites']


def game_call(temp, home, away, et_day, neutral=False, season_type=2):
    """The whole rule for one game with a known temperature. et_day = the New York date."""
    return eligible(home, neutral, season_type) and rule(temp, normal(home, et_day), normal(away, et_day))


def reading(path, event_id, ko, home, now=None):
    """The decision reading: the first usable row taken between DECIDE_H and LATEST_H before kickoff, else None."""
    site = _C['sites'].get(_TABLE_KEY.get(ALIAS.get(home, home), ALIAS.get(home, home)))
    if not site or not path or not os.path.exists(path): return None
    best = None; key = str(event_id)
    with open(path) as f:
        for l in f:
            if key not in l: continue
            try:
                r = json.loads(l)
                if str(r.get('espn_id')) != key or r.get('indoor') or P(r['kickoff_utc']) != ko: continue
                ts = P(r['ts']); t = num(r.get('temp_kick_f')); la, lo = num(r.get('lat')), num(r.get('lon'))
            except Exception: continue
            h = (ko - ts).total_seconds() / 3600
            if t is None or la is None or lo is None or not (LATEST_H <= h <= DECIDE_H) or (now is not None and ts > now): continue
            if abs(la - site[0]) > 0.1 or abs(lo - site[1]) > 0.1: continue      # a forecast for another place (neutral site)
            if best is None or ts < best['t']: best = dict(t=ts, ts=r['ts'], temp=t, lead_h=round(h, 1))
    return best


def decide(path, event_id, ko, now, home, away, neutral, season_type, et_day):
    """dict(status=...): 'out' (not this rule's kind of game), 'early' (before the decision time), 'wait' (reading not in yet), 'missing' (the
    window closed without one: no bet), 'no', 'fire'; plus temp, home_normal, away_normal, ts, lead_h."""
    if not eligible(home, neutral, season_type): return dict(status='out')
    left = (ko - now).total_seconds() / 3600
    if left > DECIDE_H: return dict(status='early')
    r = reading(path, event_id, ko, home, now)
    if not r: return dict(status='wait' if left >= LATEST_H else 'missing')
    h, a = normal(home, et_day), normal(away, et_day)
    return dict(status='fire' if rule(r['temp'], h, a) else 'no', temp=r['temp'], home_normal=h, away_normal=a, ts=r['ts'], lead_h=r['lead_h'], dome=ALIAS.get(away, away) in ROOF)


def why_text(d, away_name, home_name):
    return (f"Forecast {d['temp']:.1f}F at kickoff, read {d['lead_h']:.1f} h before. Normal this week: {away_name} {d['away_normal']:.0f}F"
            f"{' (indoor team)' if d.get('dome') else ''}, {home_name} {d['home_normal']:.0f}F")


def live_count(fills):
    """Live bets so far, from the fills ledger: a voided one (e.g. cancelled by a system on the visitor) is not a bet. The ledger, not
    system_fired.json: that file is written before the conflict check, so it can miss a cancellation."""
    return sum(1 for r in fills if r.get('rule_tag') == f'paper:{LIVE_TAG}' and r.get('result') != 'void')


def tag_for(fired, event_id, fills):
    """LIVE_TAG until COLD_LIVE_MAX live bets exist; a game keeps the tag it already has, so it never gets a second row."""
    for t in TAGS:
        if f'{event_id}:{t}' in fired: return t
    return LIVE_TAG if live_count(fills) < COLD_LIVE_MAX else PAPER_TAG


def trigger(path, event_id, ko, now, home, away, neutral, season_type, et_day, away_name, home_name, fired, load_fills):
    """(tag, why) for this game or None. A fill already made keeps its trigger whatever the log says now, so a bet never lapses.
    load_fills = sharp.fills.load (read only when the rule fires)."""
    for t in TAGS:
        f = fired.get(f'{event_id}:{t}')
        if isinstance(f, dict) and f.get('fill_id') and not f.get('void'): return t, f.get('why') or 'the forecast met the rule when it was flagged'
    d = decide(path, event_id, ko, now, home, away, neutral, season_type, et_day)
    if d['status'] == 'missing':
        if normal(home, et_day) - HOME <= min(CUT, normal(away, et_day) - GAP): MISSED.append((str(event_id), f'{away_name} @ {home_name}'))      # only a game that could qualify
        print(f"::warning::[cold] {away} @ {home}: no usable forecast {DECIDE_H:g} to {LATEST_H:g} h before kickoff; no cold bet on this game")
    return (tag_for(fired, event_id, load_fills()), why_text(d, away_name, home_name)) if d['status'] == 'fire' else None

#!/usr/bin/env python3
"""Prop news log (12/19, Sean: "lineup / minutes-restriction lookups going forward"). LOGGING ONLY.
Design: workspace research/process/INJURY_NEWS_PROPS_2026-12-19.md section 3 (no news gate on props; log what can't be backtested).

This module NEVER gates, holds, resizes or changes a bet, a board row or a record. It only reads the prop lane logs and APPENDS to its own
file, data/state/prop_news_log.jsonl. run() swallows every exception (printed), has a 30-second budget, and is called by sharp/props_loop.py
AFTER each check's push (props_loop.after_push, its own try), so the board reaches main before any news fetch starts.

Records (one JSON line each, append-only):
  kind 'nba_flag'   at an NBA prop flag (any prop lane, live or paper): the latest official NBA injury report at fetch time (label + the
                    report's own printed ET time), the player's own status, teammates listed Out / Doubtful / Questionable / Probable /
                    Available, the opponent's Out / Doubtful, and ESPN's injury note text for the player and his teammates (with ESPN's
                    note date and our fetch time). min_tag = any ESPN note mentioning a minutes restriction / limit / ramp-up / 'limited'.
  kind 'nhl_flag'   at an NHL prop flag: both teams' projected starting goalie and RotoWire's status word (Confirmed / Expected / ...),
                    with the page fetch time. (DailyFaceoff sits behind a Cloudflare bot check: not used, never bypassed.)
  kind 'nba_final'  once per NBA game after it ends: the last official report printed at least 15 minutes before tip (statuses of the
                    flagged players and their teammates), so late changes can be read against the flag-time look.
  kind 'nhl_result' once per NHL game after it ends: the goalies who actually played for each team from ESPN's box score (first listed =
                    starter, with time on ice).
Sources: ak-static.cms.nba.com injury PDFs (needs pdfplumber; skipped with a note when absent), ESPN public site API, RotoWire public
NHL lineups page (robots allows; one fetch per pass at most, cached 3 minutes). No Odds API calls.
A flag is logged once (by row key), only while its flag is at most FLAG_MAX_AGE_MIN old, so every row is a flag-time look.
Review: python3 sharp/prop_news_review.py"""
import datetime as dt, json, os, re, sys, threading, time, unicodedata, urllib.request, urllib.error

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..'))
SD = os.path.join(ROOT, 'data', 'state')
LOG = os.path.join(SD, 'prop_news_log.jsonl')
LANE_FILES = ('props_paper.jsonl', 'props_paper_lanes.jsonl', 'props_paper_1217.jsonl', 'props_threes_3h.jsonl')
FLAG_MAX_AGE_MIN = 30          # log a flag only while the news look is within 30 minutes of the flag
FINAL_AFTER_H = 3.5            # post-game records once start + 3.5 h has passed (same as props grading)
FINAL_MAX_AGE_D = 3            # and stop trying after 3 days
BUDGET_S = 30                  # whole pass; run() returns (logging nothing more) when it is used up
CACHE = os.environ.get('PROP_NEWS_CACHE', '/tmp/prop_news_cache')
UA = {'User-Agent': 'Mozilla/5.0 (compatible; sharp-tracker prop news log)'}
NBA_PDF = 'https://ak-static.cms.nba.com/referee/injury/Injury-Report_'
ESPN = 'https://site.api.espn.com/apis/site/v2/sports'
ROTO_NHL = 'https://www.rotowire.com/hockey/nhl-lineups.php'
MIN_RE = re.compile(r'minutes?[ -]restriction|minutes? (limit|cap)|limited minutes|ramp(ing|ed)? (him |it )?up|pitch count|on a minutes|\blimited\b', re.I)
STAT = ('Out', 'Doubtful', 'Questionable', 'Probable', 'Available')
# official report team names -> ESPN abbreviations (copied from workspace research/process/injury_news_1219/fetch.py)
TEAM = {'AtlantaHawks': 'ATL', 'BrooklynNets': 'BKN', 'BostonCeltics': 'BOS', 'CharlotteHornets': 'CHA', 'ChicagoBulls': 'CHI',
        'ClevelandCavaliers': 'CLE', 'DallasMavericks': 'DAL', 'DenverNuggets': 'DEN', 'DetroitPistons': 'DET', 'GoldenStateWarriors': 'GS',
        'HoustonRockets': 'HOU', 'IndianaPacers': 'IND', 'LAClippers': 'LAC', 'LosAngelesClippers': 'LAC', 'LosAngelesLakers': 'LAL',
        'MemphisGrizzlies': 'MEM', 'MiamiHeat': 'MIA', 'MilwaukeeBucks': 'MIL', 'MinnesotaTimberwolves': 'MIN', 'NewOrleansPelicans': 'NO',
        'NewYorkKnicks': 'NY', 'OklahomaCityThunder': 'OKC', 'OrlandoMagic': 'ORL', 'Philadelphia76ers': 'PHI', 'PhoenixSuns': 'PHX',
        'PortlandTrailBlazers': 'POR', 'SanAntonioSpurs': 'SA', 'SacramentoKings': 'SAC', 'TorontoRaptors': 'TOR', 'UtahJazz': 'UTAH',
        'WashingtonWizards': 'WSH'}
FULL2ABBR = {}     # 'losangelesclippers' -> 'LAC' built from TEAM keys (Odds API full names)
for _k, _v in TEAM.items(): FULL2ABBR[re.sub(r'[^a-z0-9]', '', _k.lower())] = _v
RE_ST = re.compile(r'(?:^|\s)(Out|Doubtful|Questionable|Probable|Available)(?=\s|$)')
RE_HDR = re.compile(r'Injury Report:\s*(\d\d)/(\d\d)/(\d\d)\s+(\d\d):(\d\d)\s*(AM|PM)')
RE_DATE = re.compile(r'^\d\d/\d\d/\d{4}$'); RE_TIME = re.compile(r'^\d\d:\d\d\(ET\)$'); RE_MU = re.compile(r'^[A-Z]{2,3}@[A-Z]{2,3}$')


def nm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return ''.join(c for c in s if c.isalnum())


def iso(t): return t.strftime('%Y-%m-%dT%H:%M:%SZ')


def ts(s):
    s = (s or '').replace('Z', '+00:00')
    if len(s) == 16 + 6: s = s[:16] + ':00' + s[16:]
    return dt.datetime.fromisoformat(s)


def et(t):
    from zoneinfo import ZoneInfo
    return t.astimezone(ZoneInfo('America/New_York')).replace(tzinfo=None)


def full_abbr(name):
    """Odds API / ESPN full team name ('Los Angeles Clippers', 'LA Clippers', 'Golden State Warriors') -> ESPN abbreviation or None."""
    return FULL2ABBR.get(nm(name))


# ---------- official NBA injury report (parser ported from research/process/injury_news_1219/fetch.py) ----------

def parse_report_text(tx):
    """Report text -> dict(hdr=ISO ET naive or None, rows=[[game_date, team, nm(name), status, 'Last, First']], notsub=[[date, team]])."""
    m = RE_HDR.search(tx); hdr = None
    if m:
        mo, dd, yy, hh, mi, ap = m.groups(); h = int(hh) % 12 + (12 if ap == 'PM' else 0)
        hdr = dt.datetime(2000 + int(yy), int(mo), int(dd), h, int(mi)).isoformat()
    rows, notsub = [], []; gdate = team = None
    for ln in tx.split('\n'):
        ln = ln.strip()
        if not ln or ln.startswith('Injury Report') or ln.startswith('GameDate') or ln.startswith('Page'): continue
        toks = ln.split(); i = 0
        if i < len(toks) and RE_DATE.match(toks[i]):
            mo, dd, yy = toks[i].split('/'); gdate = f'{yy}-{mo}-{dd}'; i += 1
        if i < len(toks) and RE_TIME.match(toks[i]): i += 1
        if i < len(toks) and RE_MU.match(toks[i]): i += 1
        rest = toks[i:]
        if rest and rest[0] in TEAM: team = TEAM[rest[0]]; rest = rest[1:]
        if rest and ''.join(rest).upper().startswith('NOTYETSUBMITTED'): notsub.append([gdate, team]); continue
        if len(rest) >= 2 and ',' in rest[0] and rest[1] in STAT:
            last, first = rest[0].rsplit(',', 1)
            rows.append([gdate, team, nm(first + last), rest[1], rest[0]])
    return dict(hdr=hdr, rows=rows, notsub=notsub)


def report_label(t):
    """ET naive datetime on a quarter hour -> the 15-minute file label (since 2025-12-22)."""
    h12 = t.hour % 12 or 12; ap = 'AM' if t.hour < 12 else 'PM'
    return f'{t:%Y-%m-%d}_{h12:02d}_{t.minute:02d}{ap}'


def report_slots(target_et, n=8):
    """Newest-first quarter-hour ET times <= target, same ET day, at most n."""
    hd = target_et.replace(minute=target_et.minute // 15 * 15, second=0, microsecond=0); out = []
    for i in range(n):
        x = hd - dt.timedelta(minutes=15 * i)
        if x.date() != target_et.date(): break
        out.append(x)
    return out


def _atomic_write(fp, b):
    """12/19 review: write to a temp name then rename, so a pass cut off mid-write never leaves a half file in the cache."""
    tmp = f'{fp}.{os.getpid()}.{threading.get_ident()}.tmp'
    with open(tmp, 'wb') as f: f.write(b)
    os.replace(tmp, fp)


class Ctx:
    """Per-pass fetch context: network budget, small disk cache (immutable report PDFs parsed once per job; pages for 3 minutes)."""
    def __init__(self, now, budget_s=BUDGET_S, fetch=None, cache=CACHE):
        self.now = now; self.t_end = time.monotonic() + budget_s; self.cache = cache; self.mem = {}; self.notes = []
        self._fetch = fetch or self._http
        try: os.makedirs(cache, exist_ok=True)
        except Exception: self.cache = None

    def left(self): return self.t_end - time.monotonic()

    def _http(self, url, binary=False):
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=max(3, min(15, self.left()))) as r:
            b = r.read()
            return b if binary else b.decode('utf-8', 'replace')

    def get(self, url, binary=False, ttl=180):
        """GET with a per-pass memo and a ttl'd disk cache. Returns None on any failure or when the budget is spent (never raises)."""
        if url in self.mem: return self.mem[url]
        fp = os.path.join(self.cache, re.sub(r'[^A-Za-z0-9._-]', '_', url)[-180:]) if self.cache else None
        try:
            if fp and os.path.exists(fp) and (ttl is None or time.time() - os.path.getmtime(fp) < ttl):
                v = open(fp, 'rb').read(); v = v if binary else v.decode('utf-8', 'replace'); self.mem[url] = v; return v
        except Exception: pass
        if self.left() <= 2: self.notes.append('budget spent'); return None
        try: v = self._fetch(url, binary)
        except urllib.error.HTTPError as e:
            if e.code != 404: self.notes.append(f'{url[:60]}: HTTP {e.code}')
            self.mem[url] = None; return None
        except Exception as e: self.notes.append(f'{url[:60]}: {type(e).__name__}'); return None
        self.mem[url] = v
        try:
            if fp and v is not None: _atomic_write(fp, v if binary else v.encode())
        except Exception: pass
        return v

    def get_json(self, url, ttl=180):
        v = self.get(url, ttl=ttl)
        try: return json.loads(v) if v else None
        except Exception: return None


def parse_pdf_bytes(b):
    import io, pdfplumber      # lazy: absent pdfplumber -> caller records 'no report reader'
    with pdfplumber.open(io.BytesIO(b)) as p:
        return parse_report_text('\n'.join(pg.extract_text() or '' for pg in p.pages))


def latest_report(ctx, target_et):
    """Latest official report whose printed time is <= target (ET naive). -> (label, parsed) or (None, reason)."""
    parsed_key = f'parsed:{target_et:%Y-%m-%dT%H:%M}'
    if parsed_key in ctx.mem: return ctx.mem[parsed_key]
    res = (None, 'no report found in the 2 hours before')
    for x in report_slots(target_et):
        lab = report_label(x); pk = 'rep:' + lab
        if pk not in ctx.mem:
            jp = os.path.join(ctx.cache, 'rep_' + lab + '.json') if ctx.cache else None
            rep = None
            try:
                if jp and os.path.exists(jp): rep = json.load(open(jp))
            except Exception: rep = None
            if rep is None:
                b = ctx.get(NBA_PDF + lab + '.pdf', binary=True, ttl=None)
                if b is None: ctx.mem[pk] = None; continue
                try: rep = parse_pdf_bytes(b)
                except ImportError: res = (None, 'pdfplumber not installed'); break
                except Exception as e: rep = None; ctx.notes.append(f'parse {lab}: {e!r}'[:120])
                try:
                    if jp and rep: _atomic_write(jp, json.dumps(rep).encode())
                except Exception: pass
            ctx.mem[pk] = rep
        rep = ctx.mem[pk]
        if rep and rep.get('hdr') and rep['hdr'] <= target_et.isoformat(): res = (lab, rep); break
    ctx.mem[parsed_key] = res
    return res


# ---------- ESPN ----------

def espn_injuries(ctx):
    """ESPN NBA injuries -> {team abbreviation (full_abbr of ESPN's displayName, e.g. 'LA Clippers' -> 'LAC'): [dict(name, nmname, status,
    short, long, date)]}. {} on failure."""
    d = ctx.get_json(f'{ESPN}/basketball/nba/injuries'); out = {}
    for t in (d or {}).get('injuries') or []:
        L = out.setdefault(full_abbr(t.get('displayName')) or nm(t.get('displayName')), [])
        for x in t.get('injuries') or []:
            a = x.get('athlete') or {}
            L.append(dict(name=a.get('displayName'), nmname=nm(a.get('displayName')), status=x.get('status'),
                          short=x.get('shortComment'), long=x.get('longComment'), date=x.get('date')))
    return out


def espn_roster(ctx, abbr):
    """nm(player) set for an NBA team's current ESPN roster (abbr like 'GS'); empty on failure."""
    d = ctx.get_json(f'{ESPN}/basketball/nba/teams/{abbr.lower()}/roster', ttl=6 * 3600)
    return {nm(a.get('displayName')) for a in (d or {}).get('athletes') or []}


def min_tag(*texts):
    return any(MIN_RE.search(t or '') for t in texts)


# ---------- NBA flag record ----------

def lane_of(r):
    """The row's lane; props_paper.jsonl rows carry none, so derive it the way props_live.lane_ does."""
    if r.get('lane'): return r['lane']
    if r.get('sport') == 'nba' and r.get('market') == 'player_threes': return 'nba_threes_under_gap'
    if r.get('sport') == 'nhl':
        try:
            from sharp.lane_tiers import PROPS_SPLIT
            return PROPS_SPLIT.get(r.get('market'), 'nhl_prop_under_gap')
        except Exception: return 'nhl_prop_under_gap'
    return f"{r.get('sport')}_prop_under_gap"


def nba_flag_record(ctx, r):
    away, _, home = (r.get('game') or '').partition(' @ ')
    A = {'away': full_abbr(away), 'home': full_abbr(home)}
    p = nm(r.get('player')); start = ts(r['start']); gday = f'{et(start):%Y-%m-%d}'
    rec = dict(kind='nba_flag', key=r['key'], lane=lane_of(r), live_at_flag=r.get('live'), sport='nba', market=r.get('market'), player=r.get('player'),
               line=r.get('line'), side=r.get('side'), game=r.get('game'), espn=r.get('espn'), start=r.get('start'),
               flagged=r.get('flagged'), fetched=iso(ctx.now))
    lab, rep = latest_report(ctx, et(ctx.now))
    team = None
    if lab:
        rec['report'] = lab; rec['report_time_et'] = rep.get('hdr')
        game_rows = [x for x in rep['rows'] if x[0] == gday and x[1] in A.values()]
        own = [x for x in game_rows if x[2] == p]
        if own: team = own[0][1]; rec['own_status'] = own[0][3]
        rec['team_report_submitted'] = not any(n[0] == gday and n[1] in A.values() for n in rep.get('notsub') or [])
    else:
        rec['report_error'] = rep
    inj = espn_injuries(ctx)
    if team is None:
        for ab in A.values():
            if ab and (any(x['nmname'] == p for x in inj.get(ab, [])) or p in espn_roster(ctx, ab)): team = ab; break
    rec['team'] = team
    if team is None: rec['team_note'] = 'player team not found (report, ESPN injuries, ESPN roster)'
    if lab:
        rec.setdefault('own_status', 'not listed' if team else None)
        if team:
            opp = [v for v in A.values() if v and v != team]
            rec['teammates'] = [dict(name=x[4], status=x[3]) for x in game_rows if x[1] == team and x[2] != p]
            rec['teammates_out'] = sum(1 for x in game_rows if x[1] == team and x[2] != p and x[3] in ('Out', 'Doubtful'))
            rec['teammates_q'] = sum(1 for x in game_rows if x[1] == team and x[2] != p and x[3] == 'Questionable')
            rec['opp_out'] = [x[4] for x in game_rows if opp and x[1] == opp[0] and x[3] in ('Out', 'Doubtful')]
    # ESPN notes (player + his team), with ESPN's own note date and our fetch time
    notes = inj.get(team, []) if team else []
    me = [x for x in notes if x['nmname'] == p] or [x for L in inj.values() for x in L if x['nmname'] == p]
    if me: rec['espn_own'] = dict(status=me[0]['status'], short=me[0]['short'], long=me[0]['long'], date=me[0]['date'])
    rec['espn_team'] = [dict(name=x['name'], status=x['status'], short=x['short'], date=x['date']) for x in notes if x['nmname'] != p]
    rec['espn_ok'] = bool(inj)
    rec['min_tag'] = bool(me and min_tag(me[0]['short'], me[0]['long']))
    rec['min_tag_teammates'] = [x['name'] for x in notes if x['nmname'] != p and min_tag(x['short'], x['long'])]
    return rec


# ---------- NHL goalies (RotoWire lineups page) ----------

def parse_roto_goalies(html):
    """RotoWire NHL lineups page -> [dict(away=nick, home=nick, away_g=(name, status), home_g=(name, status), time=..)]."""
    out = []
    for blk in re.split(r'<div class="lineup is-nhl', html or '')[1:]:
        nick = [re.sub(r'\s+', ' ', x).strip() for x in re.findall(r'class="lineup__mteam is-(?:visit|home)[^"]*">\s*([^<]+?)\s*<', blk)]
        tm = re.search(r'lineup__time">([^<]+)<', blk)
        g = []
        for side in ('visit', 'home'):
            m = re.search(r'<ul class="lineup__list is-' + side + r'">(.*?)</ul>', blk, re.S)
            body = m.group(1) if m else ''
            n = re.search(r'lineup__player-highlight-name">\s*<a[^>]*>([^<]+)</a>', body)
            s = re.search(r'lineup__player-highlight-name">.*?<div class="flex-row[^"]*?(?:is-([a-z-]+))?"[^>]*>.*?</div>\s*([A-Za-z][A-Za-z ]+?)\s*<', body, re.S)
            g.append((n.group(1).strip() if n else None, (s.group(2).strip() if s else None)))   # names as shown (may be 'U. Luukkonen')
        if len(nick) >= 2: out.append(dict(away=nick[0], home=nick[1], away_g=g[0], home_g=g[1], time=tm.group(1).strip() if tm else None))
    return out


def nhl_flag_record(ctx, r):
    away, _, home = (r.get('game') or '').partition(' @ ')
    rec = dict(kind='nhl_flag', key=r['key'], lane=lane_of(r), live_at_flag=r.get('live'), sport='nhl', market=r.get('market'), player=r.get('player'),
               line=r.get('line'), side=r.get('side'), game=r.get('game'), espn=r.get('espn'), start=r.get('start'),
               flagged=r.get('flagged'), fetched=iso(ctx.now), source='rotowire nhl-lineups')
    html = ctx.get(ROTO_NHL, ttl=180)
    if not html: rec['error'] = 'page not fetched'; return rec
    games = parse_roto_goalies(html)
    hit = [g for g in games if nm(away).endswith(nm(g['away'])) and nm(home).endswith(nm(g['home']))]
    if not hit: rec['error'] = f'game not on the page ({len(games)} games)'; return rec
    g = hit[0]
    rec['away_goalie'], rec['away_goalie_status'] = g['away_g']
    rec['home_goalie'], rec['home_goalie_status'] = g['home_g']
    return rec


def nhl_result_record(ctx, espn_id, game, now):
    d = ctx.get_json(f'{ESPN}/hockey/nhl/summary?event={espn_id}', ttl=600)
    comp = (((d or {}).get('header') or {}).get('competitions') or [{}])[0]
    if not ((comp.get('status') or {}).get('type') or {}).get('completed'): return None
    rec = dict(kind='nhl_result', espn=espn_id, game=game, fetched=iso(now), source='espn box', teams={})
    for t in ((d.get('boxscore') or {}).get('players')) or []:
        for s in t.get('statistics') or []:
            if s.get('name') != 'goalies': continue
            lab = s.get('labels') or []; ti = lab.index('TOI') if 'TOI' in lab else None
            gs = [dict(name=a['athlete']['displayName'], toi=(a.get('stats') or [None] * 20)[ti] if ti is not None and len(a.get('stats') or []) > ti else None)
                  for a in s.get('athletes') or []]
            rec['teams'][(t.get('team') or {}).get('displayName')] = dict(starter=gs[0]['name'] if gs else None, goalies=gs)
    return rec


def nba_final_record(ctx, espn_id, game, start, players):
    """Last official report printed >= 15 minutes before tip: statuses for the flagged players' teams."""
    lab, rep = latest_report(ctx, et(ts(start)) - dt.timedelta(minutes=15))
    rec = dict(kind='nba_final', espn=espn_id, game=game, start=start, fetched=iso(ctx.now))
    if not lab: rec['report_error'] = rep; return rec
    away, _, home = (game or '').partition(' @ ')
    A = {full_abbr(away), full_abbr(home)}; gday = f'{et(ts(start)):%Y-%m-%d}'
    rows = [x for x in rep['rows'] if x[0] == gday and x[1] in A]
    rec.update(report=lab, report_time_et=rep.get('hdr'), listed=[dict(name=x[4], team=x[1], status=x[3]) for x in rows],
               flagged_players={p: next((x[3] for x in rows if x[2] == nm(p)), 'not listed') for p in sorted(players)})
    return rec


# ---------- driver ----------

def load(path):
    out = []
    try:
        with open(path) as f:
            for l in f:
                try: out.append(json.loads(l))
                except Exception: pass
    except FileNotFoundError: pass
    return out


def flags(root=ROOT):
    rows = []
    for fn in LANE_FILES:
        for r in load(os.path.join(root, 'data', 'state', fn)):
            if r.get('sport') in ('nba', 'nhl') and r.get('key') and r.get('flagged') and r.get('start'): rows.append(r)
    return rows


def _pass(now, root, ctx, out):
    log = os.path.join(root, 'data', 'state', 'prop_news_log.jsonl')
    have = load(log)
    done_keys = {x.get('key') for x in have if x.get('kind') in ('nba_flag', 'nhl_flag')}
    done_games = {(x.get('kind'), x.get('espn')) for x in have if x.get('kind') in ('nba_final', 'nhl_result')}
    R = flags(root)
    for r in R:
        if ctx.left() <= 3: break
        if r['key'] in done_keys: continue
        try: age = (now - ts(r['flagged'])).total_seconds() / 60; started = ts(r['start']) <= now
        except Exception: continue      # one bad row never ends the pass
        if not (-5 <= age <= FLAG_MAX_AGE_MIN): continue
        if started: continue
        rec = nba_flag_record(ctx, r) if r['sport'] == 'nba' else nhl_flag_record(ctx, r)
        rec['lag_min'] = round(age, 1); done_keys.add(r['key']); out.append(rec)
    # post-game, once per game that has a flag record in this log
    G = {}
    for x in have + out:
        if x.get('kind') in ('nba_flag', 'nhl_flag') and x.get('espn'):
            G.setdefault((x['sport'], x['espn']), dict(game=x.get('game'), start=x.get('start'), players=set()))['players'].add(x.get('player'))
    for (sp, eid), g in G.items():
        if ctx.left() <= 3: break
        kind = 'nba_final' if sp == 'nba' else 'nhl_result'
        if (kind, eid) in done_games: continue
        try: st = ts(g['start'])
        except Exception: continue
        if not (st + dt.timedelta(hours=FINAL_AFTER_H) <= now <= st + dt.timedelta(days=FINAL_MAX_AGE_D)): continue
        rec = nba_final_record(ctx, eid, g['game'], g['start'], g['players']) if sp == 'nba' else nhl_result_record(ctx, eid, g['game'], now)
        # 12/19 review: a final look that found no report (reader missing, file not reachable) is retried for 2 days, then logged as is
        if rec and rec.get('report_error') and now < st + dt.timedelta(days=2): continue
        if rec: done_games.add((kind, eid)); out.append(rec)


def run(now=None, root=ROOT, budget_s=BUDGET_S, fetch=None, cache=CACHE):
    """One logging pass. Appends new records to data/state/prop_news_log.jsonl. NEVER raises; returns the number of records written."""
    out = []
    try:
        now = now or dt.datetime.now(dt.timezone.utc)
        ctx = Ctx(now, budget_s, fetch, cache)
        err = []
        def body():
            try: _pass(now, root, ctx, out)
            except Exception as e: err.append(e)
        th = threading.Thread(target=body, daemon=True); th.start(); th.join(budget_s + 5)
        if th.is_alive(): print('[prop_news_log] pass over budget; writing what it has')
        if err: print(f'[prop_news_log] pass error (logged what it had): {err[0]!r}')
        if ctx.notes: print(f'[prop_news_log] notes: {ctx.notes[:5]}')
        recs = list(out)
        if recs:
            with open(os.path.join(root, 'data', 'state', 'prop_news_log.jsonl'), 'a') as f:
                for x in recs: f.write(json.dumps(x, sort_keys=False, default=str) + '\n')
        print(f'[prop_news_log] {len(recs)} records ({", ".join(sorted({x["kind"] for x in recs})) or "none"})')
        return len(recs)
    except Exception as e:
        print(f'[prop_news_log] failed (nothing else affected): {e!r}')
        return 0


if __name__ == '__main__':
    run()

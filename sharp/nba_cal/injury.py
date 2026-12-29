"""Official NBA injury report as of T-60 for the calibration paper lane (Dec 23). Parser copied unchanged from the study's
workspace research/process/injury_news_1219/fetch.py (parse, TEAM, regexes, nm). The cache uses the same format as the study's
reports_parsed.json.gz ({label: parsed dict or None}), so sharp/nba_cal/common.py load_reports reads both.
Rule: for a tip, the report used is the newest 15-minute file (Injury-Report_<date>_<hh>_<mm><AM|PM>.pdf) whose header time is at or
before tip - 60 min, same ET day. Looks back up to 2 hours. A fetch error (not a 404) marks the day 'err' so the paper lane waits."""
import os, re, json, gzip, time, tempfile, unicodedata, urllib.request, urllib.error, datetime as dt

BASE = 'https://ak-static.cms.nba.com/referee/injury/Injury-Report_'
TEAM = {'AtlantaHawks': 'ATL', 'BrooklynNets': 'BKN', 'BostonCeltics': 'BOS', 'CharlotteHornets': 'CHA', 'ChicagoBulls': 'CHI',
        'ClevelandCavaliers': 'CLE', 'DallasMavericks': 'DAL', 'DenverNuggets': 'DEN', 'DetroitPistons': 'DET', 'GoldenStateWarriors': 'GS',
        'HoustonRockets': 'HOU', 'IndianaPacers': 'IND', 'LAClippers': 'LAC', 'LosAngelesClippers': 'LAC', 'LosAngelesLakers': 'LAL',
        'MemphisGrizzlies': 'MEM', 'MiamiHeat': 'MIA', 'MilwaukeeBucks': 'MIL', 'MinnesotaTimberwolves': 'MIN', 'NewOrleansPelicans': 'NO',
        'NewYorkKnicks': 'NY', 'OklahomaCityThunder': 'OKC', 'OrlandoMagic': 'ORL', 'Philadelphia76ers': 'PHI', 'PhoenixSuns': 'PHX',
        'PortlandTrailBlazers': 'POR', 'SanAntonioSpurs': 'SA', 'SacramentoKings': 'SAC', 'TorontoRaptors': 'TOR', 'UtahJazz': 'UTAH',
        'WashingtonWizards': 'WSH'}
STAT = ('Out', 'Doubtful', 'Questionable', 'Probable', 'Available')
RE_HDR = re.compile(r'Injury Report:\s*(\d\d)/(\d\d)/(\d\d)\s+(\d\d):(\d\d)\s*(AM|PM)')
RE_DATE = re.compile(r'^\d\d/\d\d/\d{4}$'); RE_TIME = re.compile(r'^\d\d:\d\d\(ET\)$'); RE_MU = re.compile(r'^[A-Z]{2,3}@[A-Z]{2,3}$')


def nm(s): s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower(); return ''.join(c for c in s if c.isalnum())


def et(t):
    """UTC -> naive US/Eastern (same DST rule as the study)"""
    y = t.year
    m3 = dt.datetime(y, 3, 8); s = m3 + dt.timedelta(days=(6 - m3.weekday()) % 7)
    n1 = dt.datetime(y, 11, 1); e = n1 + dt.timedelta(days=(6 - n1.weekday()) % 7)
    u = t.replace(tzinfo=None)
    dst = s + dt.timedelta(hours=7) <= u < e + dt.timedelta(hours=6)
    return u - dt.timedelta(hours=4 if dst else 5)


def label(day, t):
    h12 = t.hour % 12 or 12; ap = 'AM' if t.hour < 12 else 'PM'
    return f'{day}_{h12:02d}_{t.minute:02d}{ap}'


def slots(day, target, back=8):
    hd = target.replace(minute=target.minute // 15 * 15, second=0, microsecond=0); out = []
    for i in range(back + 1):
        x = hd - dt.timedelta(minutes=15 * i)
        if x.date().isoformat() != day: break
        out.append(label(day, x))
    return out


def parse(path):
    import pdfplumber
    with pdfplumber.open(path) as p:
        tx = '\n'.join(pg.extract_text() or '' for pg in p.pages)
    m = RE_HDR.search(tx)
    hdr = None
    if m:
        mo, dd, yy, hh, mi, ap = m.groups(); h = int(hh) % 12 + (12 if ap == 'PM' else 0)
        hdr = dt.datetime(2000 + int(yy), int(mo), int(dd), h, int(mi)).isoformat()
    rows, notsub = [], []
    gdate = team = None
    for ln in tx.split('\n'):
        ln = ln.strip()
        if not ln or ln.startswith('Injury Report') or ln.startswith('GameDate') or ln.startswith('Page'): continue
        toks = ln.split()
        i = 0
        if i < len(toks) and RE_DATE.match(toks[i]):
            mo, dd, yy = toks[i].split('/'); gdate = f'{yy}-{mo}-{dd}'; i += 1
        if i < len(toks) and RE_TIME.match(toks[i]): i += 1
        if i < len(toks) and RE_MU.match(toks[i]): i += 1
        rest = toks[i:]
        if rest and rest[0] in TEAM:
            team = TEAM[rest[0]]; rest = rest[1:]
        elif rest and rest[0].replace(' ', '') in TEAM: team = TEAM[rest[0]]; rest = rest[1:]
        if rest and ''.join(rest).upper().startswith('NOTYETSUBMITTED'):
            notsub.append([gdate, team]); continue
        if len(rest) >= 2 and ',' in rest[0] and rest[1] in STAT:
            last, first = rest[0].rsplit(',', 1)
            rows.append([gdate, team, nm(first + last), rest[1], rest[0]])
    return dict(hdr=hdr, rows=rows, notsub=notsub)


def get(lab, tries=3):
    """parsed dict, None (404/403 = no such file), or 'ERR'"""
    url = BASE + lab + '.pdf'
    for a in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'}), timeout=30) as r:
                data = r.read()
            fd, fp = tempfile.mkstemp(suffix='.pdf'); os.write(fd, data); os.close(fd)
            try: return parse(fp)
            finally: os.remove(fp)
        except urllib.error.HTTPError as e:
            if e.code in (403, 404): return None
            time.sleep(2 + 3 * a)
        except Exception:
            time.sleep(2 + 3 * a)
    return 'ERR'


def load_cache(path):
    return json.load(gzip.open(path, 'rt')) if os.path.exists(path) else {}


def save_cache(path, rep):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with gzip.open(path, 'wt') as f: json.dump({k: v for k, v in rep.items() if v != 'ERR'}, f, separators=(',', ':'))


def resolve(rep, day, tip_utc, getter=get):
    """make sure the cache holds the T-60 report for this tip. Returns 'ok' | 'none' | 'err'."""
    target = et(tip_utc) - dt.timedelta(minutes=60); err = False
    for lab in slots(day, target):
        if lab not in rep or rep[lab] in ('ERR', None): rep[lab] = getter(lab)        # a 404 is re-tried (the slot may not have been posted yet)
        r = rep[lab]
        if r == 'ERR': err = True; continue
        if isinstance(r, dict) and r.get('hdr') and r['hdr'] <= target.isoformat(): return 'err' if err else 'ok'   # a newer slot failed: wait, never score a stale report
    return 'err' if err else 'none'

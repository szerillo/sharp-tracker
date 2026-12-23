"""Shared pieces for the NBA props calibration layer (Dec 23). Spec: research/process/FABLE_TRACKER_REVIEW_1223.md follow-up section;
pre-registration: research/process/NBA_CALIBRATION_PREREG_1223.md.
Row source: rows2_nba.jsonl.gz from research/process/prop_seg_1217/extract2.py (the threes/segment studies' builder):
  [gid, start_utc, season, et_day, stat, player, line, value, home(1/0), b2b, pin_home_spread(T-50+), pin_total, Q60, Qlate, box_home, team]
  Q60 = {book: [over_dec, under_dec, alt, age_min]} at the T-60 snapshot."""
import gzip, json, math, unicodedata, datetime as dt, collections

STATS = ('player_points', 'player_rebounds', 'player_assists', 'player_threes')
US3 = ('draftkings', 'fanduel', 'williamhill_us')          # US books for ref_minus_us (the existing pin_minus_dom definition)
BET = ('fanduel', 'williamhill_us')                       # where Sean bets: best FanDuel / Caesars price
GAP = 0.0116                                              # our measured fill gap, added to implied probability (same as the blend lane)
THR = 0.02                                                # flag rule: edge >= 2 points after the fill gap
PMIN, PMAX = 1 + 100 / 300, 4.0                           # -300 .. +300


def split(se):
    if se in (2022, 2023, 2024): return 'train'
    if se == 2025: return 'hold'
    if se == 2026: return 'cur'
    return None


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if len(s) > 17 else dt.datetime.fromisoformat(s.replace('Z', ':00+00:00'))


def nm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower(); return ''.join(c for c in s if c.isalnum())


def mult_fair(o, u):
    io, iu = 1 / o, 1 / u; return io / (io + iu)          # over


def power_fair(o, u):
    """power no-vig: find k with qo^k + qu^k = 1 (bisection); returns over fair"""
    qo, qu = 1 / o, 1 / u
    if qo + qu <= 1: return qo / (qo + qu)
    lo, hi = 1.0, 10.0
    for _ in range(80):
        k = (lo + hi) / 2
        if qo ** k + qu ** k > 1: lo = k
        else: hi = k
    k = (lo + hi) / 2; a, b = qo ** k, qu ** k; return a / (a + b)


def pin_q(q):
    p = q.get('pinnacle')
    if not p or not p[0] or not p[1] or p[3] is None or p[3] > 10: return None
    return p


def main_rows(path, stats=STATS):
    """one row per gid x player x stat: the Pinnacle-fresh two-way line whose (multiplicative) no-vig over is closest to 50%,
    the same main-line rule as threes_spread_1217 / segments.py. value None (not in box) dropped here; splits outside fit/hold/cur dropped."""
    best = {}
    for l in gzip.open(path, 'rt'):
        r = json.loads(l)
        if r[4] not in stats or split(r[2]) is None or r[7] is None: continue
        p = pin_q(r[12])
        if p is None: continue
        f = mult_fair(p[0], p[1]); k = (r[0], r[5], r[4]); d = abs(f - 0.5)
        if k not in best or d < best[k][0]: best[k] = (d, r)
    for _, r in best.values():
        start = ts(r[1])
        yield dict(gid=r[0], start=start, snap=start - dt.timedelta(minutes=60), season=r[2], day=r[3], stat=r[4], player=r[5],
                   line=r[6], v=r[7], home=r[8], b2b=r[9], hsp=r[10], tot=r[11], q=r[12], team=r[15])


# ---------- official injury reports (parsed by injury_news_1219/fetch.py; header times are US/Eastern) ----------
def et_to_utc(d):
    y = d.year
    m3 = dt.datetime(y, 3, 8); s = m3 + dt.timedelta(days=(6 - m3.weekday()) % 7)
    n1 = dt.datetime(y, 11, 1); e = n1 + dt.timedelta(days=(6 - n1.weekday()) % 7)
    dst = s + dt.timedelta(hours=2) <= d < e + dt.timedelta(hours=1)
    return (d + dt.timedelta(hours=4 if dst else 5)).replace(tzinfo=dt.timezone.utc)


def load_reports(path):
    """-> {et_day_of_report_file: sorted [(hdr_utc, {(game_day, team, nm): status}, notsub {(game_day, team)})]}"""
    raw = json.load(gzip.open(path, 'rt')); R = collections.defaultdict(list)
    for lab, v in raw.items():
        if not v or not v.get('hdr'): continue          # 404 / unparsable files
        h = et_to_utc(dt.datetime.fromisoformat(v['hdr']))
        st = {(g, t, n): s for g, t, n, s, *_ in v['rows']}
        R[lab[:10]].append((h, st, {tuple(x) for x in v.get('notsub', [])}))
    for k in R: R[k].sort(key=lambda x: x[0])
    return R


def report_asof(R, day, snap):
    """newest report filed on the game's ET day with header <= snapshot (UTC compare). None if none."""
    best = None
    for rep in R.get(day, []):
        if rep[0] <= snap: best = rep
        else: break
    return best


# ---------- grading helpers ----------
def cost(price): return 1 / price + GAP
def ret(c, win): return (1 - c) / c if win else -1.0


def pick(p_over, bo, bu, thr=THR):
    """flag rule shared by the reference fair and the calibrated fair: larger edge side, edge >= thr, prices -300..+300"""
    opts = []
    for side, pr, p in (('over', bo, p_over), ('under', bu, 1 - p_over)):
        if not pr or pr < PMIN or pr > PMAX: continue
        c = cost(pr); opts.append((p - c, side, c, pr))
    if not opts: return None
    e, side, c, pr = max(opts)
    return (side, c, pr, e) if e >= thr else None

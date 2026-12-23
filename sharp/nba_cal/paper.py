#!/usr/bin/env python3
"""NBA props calibration layer PAPER lane (Sean, Dec 23). Paper only: never placed, never in the official record, changes no bet or size.

What it is: Fable's B1 calibration layer (workspace research/process/NBA_CALIBRATION_1223.md, pre-reg NBA_CALIBRATION_PREREG_1223.md):
one pooled logistic model that starts from Pinnacle's power no-vig over and adjusts it for back-to-back, overtime last night, spread,
total, injury status, rotation teammates out and the Pinnacle-vs-US gap. Fit on 2022-23 playoffs through 2024-25, frozen
(coef_frozen.json, MODEL_HASH on every row), passed its one-look 2025-26 gate (480 bets, +6.4% at FD/Caesars + 1.16c).
Every NBA main-line points / rebounds / assists / threes prop at T-60 from 2026-12-23 on gets a row:
  * p_ref (Pinnacle power no-vig over) and p_cal (calibrated over),
  * stamp: 'both' / 'ref_only' (model veto) / 'cal_only' (model add) / 'split' (opposite sides) / '' under the shared flag rule
    (edge >= 2 pts vs the best FanDuel/Caesars price + our 1.16c fill gap, prices -300..+300),
  * the graded result from the box score.
Inputs (all as of ~60 min before tip):
  * T-60 prop prices + Pinnacle spread/total: staged exactly as the blend lane does (sharp/nba_blend/paper.py stage(); this job does
    not call the Odds API, it reuses the blend lane's Pinnacle cache, so it runs after that job),
  * rows: sharp/nba_cal/extract_rows.py (the threes/segment studies' builder; reconciles to 21,336 / 7,698 / 2,715 threes rows)
    then sharp/nba_cal/build.py (features; asserts no injury report after the snapshot),
  * official injury report: newest 15-minute PDF with header <= tip - 60 (sharp/nba_cal/injury.py), cached in data/nba_cal/reports.json.gz.
Rows wait (not written) while the box score, the Pinnacle game line or the injury report fetch is missing; the next run retries.

Bars (fixed Dec 23 before any forward row; ROI at our prices only, NO closing-line value):
  VERDICT once, on the first prefix (by day) with 10,000+ rows AND 300+ calibrated flags, then kept: PASS if calibrated-flag ROI > 0 with the 95% date-clustered
    range low end > -5%, the top decile by calibrated edge has ROI > 0 on 300+ bets, and the log-loss gain over p_ref has a 95% range
    above 0. Otherwise NOT PASSED.
  KILL, checked only on the first 2,500 and first 5,000 rows: calibrated-flag ROI < -5% on 150+ flags; mean p_cal minus the actual
    over rate beyond +/-2.0 pts; encompassing weight g with 95% upper bound below 0.5. (A leakage assert fails the job.)
  A PASS makes it a gate on gap-lane rows (bet only when both fairs pass), on paper for 100 rows first. Never a live lane by itself.
Writes data/state/nba_cal_paper.jsonl (one row per priced line) and data/state/nba_cal_paper.json (summary for the board).
Usage: python3 sharp/nba_cal/paper.py [--since YYYY-MM-DD] [--dry [--dump rows.jsonl]]"""
import os, sys, json, gzip, math, random, shutil, tempfile, subprocess, collections, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, '..', '..')); sys.path.insert(0, ROOT); sys.path.insert(0, HERE)
from sharp.nba_cal import score as S, injury as INJ
import common as C
from sharp.nba_blend import paper as BP

START = '2026-12-23'
DATA = os.environ.get('NBA_BLEND_DATA') or os.path.join(ROOT, 'data')
BOX = os.path.join(DATA, 'boxscores', 'nba.jsonl.gz')
REPORTS = os.path.join(DATA, 'nba_cal', 'reports.json.gz')
ROWS = os.path.join(DATA, 'state', 'nba_cal_paper.jsonl')
SUMMARY = os.path.join(DATA, 'state', 'nba_cal_paper.json')
FINAL_ROWS, FINAL_FLAGS, KILL_MARKS, KILL_FLAGS = 10000, 300, (2500, 5000), 150
GL_WAIT_DAYS = 7          # a line with no Pinnacle game line waits this long, then is scored with spread/total 0 (the pre-reg's missing rule)


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')) if len(s) > 17 else dt.datetime.fromisoformat(s.replace('Z', ':00+00:00'))


def run(args, timeout):
    r = subprocess.run([sys.executable, '-I'] + args, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0: raise RuntimeError(f'{os.path.basename(args[0])} failed: ' + r.stderr[-800:])
    return r.stdout.strip().splitlines()


def forward_inputs(rows2, since):
    """(day, tip) pairs and game ids with no Pinnacle game line, for forward rows"""
    tips, nogl = set(), set()
    for l in gzip.open(rows2, 'rt'):
        r = json.loads(l)
        if r[2] is not None and r[2] >= 2027: raise SystemExit('season 2027-28 reached: common.split() drops these rows; extend it deliberately')
        if r[3] < since or r[4] not in C.STATS: continue
        tips.add((r[3], r[1]))
        if r[10] is None and r[11] is None: nogl.add(r[0])
    return tips, nogl


# ---------- stats ----------
def boot_mean(rows, key, draws=2000, seed=20261223):
    byd = collections.defaultdict(list)
    for r in rows: byd[r['day']].append(r[key])
    days = sorted(byd); rnd = random.Random(seed); sims = []
    for _ in range(draws):
        s = c = 0
        for d in rnd.choices(days, k=len(days)): s += sum(byd[d]); c += len(byd[d])
        sims.append(s / c)
    sims.sort(); n = sum(len(v) for v in byd.values())
    return sum(sum(v) for v in byd.values()) / n, sims[int(0.025 * draws)], sims[int(0.975 * draws) - 1]


def lgt(p): return math.log(p / (1 - p))


def encompass(rows):
    g = 0.0
    lr = [lgt(r['p_ref']) for r in rows]; d = [lgt(r['p_cal']) - a for r, a in zip(rows, lr)]; y = [r['y'] for r in rows]
    for _ in range(50):
        s = h = 0.0
        for a, b, yy in zip(lr, d, y):
            p = 1 / (1 + math.exp(-(a + g * b))); s += b * (yy - p); h += b * b * p * (1 - p)
        if h <= 0: return None
        st = s / h; g += st
        if abs(st) < 1e-10: break
    cl = collections.defaultdict(float); h = 0.0
    for r, a, b, yy in zip(rows, lr, d, y):
        p = 1 / (1 + math.exp(-(a + g * b))); cl[r['day']] += b * (yy - p); h += b * b * p * (1 - p)
    se = math.sqrt(sum(v * v for v in cl.values())) / h
    return dict(g=round(g, 3), lo=round(g - 1.96 * se, 3), hi=round(g + 1.96 * se, 3))


def ll(p, y): p = min(1 - 1e-9, max(1e-9, p)); return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def flag_stats(rows, key):
    g = [dict(day=r['day'], ret=r[key]) for r in rows if r.get(key) is not None]
    if not g: return dict(n=0)
    m, lo, hi = boot_mean(g, 'ret') if len(g) > 1 else (g[0]['ret'],) * 3
    return dict(n=len(g), w=sum(x['ret'] > 0 for x in g), l=sum(x['ret'] < 0 for x in g), roi=m, lo=lo, hi=hi)


def metrics(rows):
    n = len(rows)
    if not n: return dict(n=0)
    for r in rows: r['_gain'] = ll(r['p_ref'], r['y']) - ll(r['p_cal'], r['y'])
    gm, glo, ghi = boot_mean(rows, '_gain') if n > 1 else (rows[0]['_gain'],) * 3
    top = sorted((r for r in rows if r.get('ret_best') is not None), key=lambda r: -r['edge_best'])
    top = top[:max(1, len(top) // 10)]
    return dict(n=n, drift_pts=100 * (sum(r['p_cal'] for r in rows) / n - sum(r['y'] for r in rows) / n),
                gain=dict(mean=gm, lo=glo, hi=ghi), enc=encompass(rows) if n > 50 else None,
                cal=flag_stats(rows, 'ret_cal'), ref=flag_stats(rows, 'ret_ref'), top=flag_stats(top, 'ret_best'))


def kill_check(m):
    why = []
    c = m['cal']
    if c.get('n', 0) >= KILL_FLAGS and c['roi'] < -0.05: why.append(f"calibrated flags ROI {100 * c['roi']:.1f}% on {c['n']}")
    if abs(m['drift_pts']) > 2.0: why.append(f"calibration drift {m['drift_pts']:+.2f} pts")
    if m['enc'] and m['enc']['hi'] < 0.5: why.append(f"g upper bound {m['enc']['hi']}")
    return why


def pct(x): return None if x is None else round(100 * x, 2)


def summarize(rows, prev=None):
    """verdicts are taken once on a fixed prefix of rows (sorted by day) and then kept (prev = last summary)"""
    rows = sorted(rows, key=lambda r: (r['day'], r['key']))
    m = metrics(rows); verdict, why = 'COLLECTING', []
    if prev and prev.get('verdict') in ('KILL', 'PASS', 'NOT PASSED'):
        verdict, why = prev['verdict'], prev.get('kill_reason') or []
    else:
        for mark in KILL_MARKS:
            if len(rows) >= mark:
                w = kill_check(metrics(rows[:mark]))
                if w: verdict, why = 'KILL', [f'at {mark} rows: ' + '; '.join(w)]; break
        if verdict != 'KILL' and len(rows) >= FINAL_ROWS:
            nf = 0; cut = None
            for i, r in enumerate(rows):          # the first prefix with 10,000+ rows and 300+ model flags
                nf += r.get('ret_cal') is not None
                if i + 1 >= FINAL_ROWS and nf >= FINAL_FLAGS: cut = i + 1; break
            if cut:
                f = metrics(rows[:cut]); c, t, g = f['cal'], f['top'], f['gain']
                ok = c['roi'] > 0 and c['lo'] > -0.05 and t.get('n', 0) >= 300 and t['roi'] > 0 and g['lo'] > 0
                verdict = 'PASS' if ok else 'NOT PASSED'; why = [f'verdict taken on the first {cut} rows']
    c = m.get('cal', {}); r_ = m.get('ref', {}); t = m.get('top', {})
    stamps = collections.Counter(r['stamp'] for r in rows if r['stamp'])
    return dict(updated=dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%MZ'), model_hash=S.MODEL_HASH[:12], start=START,
                rows=m['n'], verdict=verdict, kill_reason=why,
                cal=dict(n=c.get('n', 0), wl=f"{c.get('w', 0)}-{c.get('l', 0)}", roi=pct(c.get('roi')), lo95=pct(c.get('lo')), hi95=pct(c.get('hi'))),
                ref=dict(n=r_.get('n', 0), wl=f"{r_.get('w', 0)}-{r_.get('l', 0)}", roi=pct(r_.get('roi'))),
                top_decile=dict(n=t.get('n', 0), roi=pct(t.get('roi'))),
                logloss_gain=None if not m['n'] else {k: round(v, 5) for k, v in m['gain'].items()},
                g=m.get('enc'), drift_pts=None if not m['n'] else round(m['drift_pts'], 2), stamps=dict(stamps),
                last_day=rows[-1]['day'] if rows else None,
                coverage=None if not rows else dict(injury_report=round(sum(r.get('inj_report', 0) for r in rows) / len(rows), 3),
                                                    us_missing=round(sum(r.get('us_missing', 0) for r in rows) / len(rows), 3),
                                                    game_line_missing=round(sum(r.get('gl_missing', 0) for r in rows) / len(rows), 3)),
                pass_bar=f'Verdict once at {FINAL_ROWS:,}+ lines and {FINAL_FLAGS}+ model flags: flags ROI > 0 at FD/Caesars + 1.16c with the 95% '
                         f'range low end above -5%, top tenth by model edge ROI > 0 on 300+, and better accuracy than Pinnacle alone. '
                         f'Stop checks at 2,500 and 5,000 lines. No closing-line value.')


def main():
    args = sys.argv[1:]
    since = args[args.index('--since') + 1] if '--since' in args else START
    if '--dry' not in args: since = max(START, since)          # real runs never log rows from before the freeze
    have, old = set(), []
    if os.path.exists(ROWS):
        for l in open(ROWS):
            try: r = json.loads(l)
            except Exception: continue
            if r.get('key') in have: continue
            old.append(r); have.add(r['key'])
    rep = INJ.load_cache(REPORTS)
    tmp = tempfile.mkdtemp(prefix='nbacal_')
    try:
        print('core60 games staged', BP.stage(tmp))
        print('rows:', run([os.path.join(HERE, 'extract_rows.py'), ROOT, tmp, 'nba'], 1500)[-1])
        rows2 = os.path.join(tmp, 'rows2_nba.jsonl.gz')
        tips, nogl = forward_inputs(rows2, since)
        bad_days = set(); st = collections.Counter()
        for day, tip in sorted(tips):
            s = INJ.resolve(rep, day, ts(tip)); st[s] += 1
            if s == 'err': bad_days.add(day)
        if '--dry' not in args: INJ.save_cache(REPORTS, rep)
        print('injury report lookups', dict(st), 'days waiting on a fetch error', sorted(bad_days))
        rp = os.path.join(tmp, 'reports.json.gz'); INJ.save_cache(rp, rep)
        table = os.path.join(tmp, 'table.jsonl.gz')
        print('build:', ' | '.join(run([os.path.join(HERE, 'build.py'), rows2, BOX, rp, table], 900)))
        new = []; wait = collections.Counter(); scored = 0
        for l in gzip.open(table, 'rt'):
            r = json.loads(l)
            if r['day'] < since: continue
            k = f"{r['gid']}|{r['stat']}|{r['player']}"
            if k in have: continue
            glm = int(r['gid'] in nogl)
            if glm and r['day'] > (dt.date.today() - dt.timedelta(days=GL_WAIT_DAYS)).isoformat(): wait['no Pinnacle game line yet'] += 1; continue
            if r['day'] in bad_days: wait['injury report fetch error'] += 1; continue
            scored += 1
            pc = S.p_cal(r); pr = r['pf']
            fr, fc = C.pick(pr, r['bo'], r['bu']), C.pick(pc, r['bo'], r['bu']); fb = C.pick(pc, r['bo'], r['bu'], thr=-1.0)
            win = lambda f: (r['y'] == 1) == (f[0] == 'over')
            stamp = 'both' if fr and fc and fr[0] == fc[0] else 'ref_only' if fr and not fc else 'cal_only' if fc and not fr else ('split' if fr and fc else '')
            new.append(dict(key=k, day=r['day'], gid=r['gid'], player=r['player'], team=r['team'], stat=r['stat'][7:], line=r['line'], y=r['y'], v=r['v'],
                            p_ref=round(pr, 5), p_cal=round(pc, 5), bo=r['bo'], bu=r['bu'], inj_report=r['inj_report'], us_missing=r['us_missing'], gl_missing=glm, stamp=stamp,
                            side_cal=fc[0] if fc else None, ret_cal=round(C.ret(fc[1], win(fc)), 4) if fc else None,
                            side_ref=fr[0] if fr else None, ret_ref=round(C.ret(fr[1], win(fr)), 4) if fr else None,
                            edge_best=round(fb[3], 4) if fb else None, ret_best=round(C.ret(fb[1], win(fb)), 4) if fb else None,
                            model_hash=S.MODEL_HASH[:12], paper=True, never_placed=True))
            have.add(k)
    finally: shutil.rmtree(tmp, ignore_errors=True)
    new.sort(key=lambda x: (x['day'], x['key']))
    print('waiting rows', dict(wait))
    if '--dry' in args:
        for x in new[:3]: print(json.dumps(x))
        if '--dump' in args:
            with open(args[args.index('--dump') + 1], 'w') as f:
                for x in new: f.write(json.dumps(x) + '\n')
        print(f'DRY: {scored} new rows since {since}; nothing written'); return
    if new:
        os.makedirs(os.path.dirname(ROWS), exist_ok=True)
        with open(ROWS, 'a') as f:
            for x in new: f.write(json.dumps(x, separators=(',', ':')) + '\n')
    prev = json.load(open(SUMMARY)) if os.path.exists(SUMMARY) else None
    s = summarize(old + new, prev); s['waiting'] = dict(wait)
    os.makedirs(os.path.dirname(SUMMARY), exist_ok=True); json.dump(s, open(SUMMARY, 'w'), indent=1)
    print(f"NBA-CAL {len(new)} new rows; {s['rows']} total; model flags {s['cal']['wl']} roi {s['cal']['roi']} verdict {s['verdict']}")


if __name__ == '__main__':
    main()

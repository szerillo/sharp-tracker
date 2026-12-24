"""12/23 (Sean 7:21-7:25 PM): edge recheck of open prop rows on every scan in the final hour (sharp/props_recheck.py).
No network. Run: python3 -m unittest tests.test_props_recheck_1223"""
import datetime as dt, json, os, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import props_recheck as RC

NOW = dt.datetime(2026, 12, 24, 0, 30, tzinfo=dt.timezone.utc)       # 7:30 PM ET
START = '2026-12-24T01:10:00Z'                                         # 40 min later
ISO = lambda t: t.strftime('%Y-%m-%dT%H:%M:%SZ')
TS = ISO(NOW - dt.timedelta(minutes=1))


def main_row(market='player_total_saves', sport='nhl', **k):
    r = dict(key=f'ev1|{market}|P One|25.5', sport=sport, odds_id='ev1', game='A @ B', start=START, market=market, player='P One', line=25.5,
             side='under', book='FD', price=2.0, fair=0.53, ev=6.0, flagged='2026-12-24T00:12:00Z')
    r.update(k); RC.stamp_flag(r, dt.datetime(2026, 12, 24, 0, 12, tzinfo=dt.timezone.utc)); return r


def mainQ(pin_over, pin_under, fd_under, ts=TS, line=25.5, player='P One', market='player_total_saves'):
    Q = {(market, player, line): {'pinnacle': {'over': pin_over, 'under': pin_under, 'ts': ts}, 'fanduel': {'under': fd_under, 'over': 1.8, 'ts': ts}}}
    return Q


class Rules(unittest.TestCase):
    def setUp(self): RC.PENDING.clear()

    def test_main_pass_gone_and_threes_strict(self):
        r = main_row()
        e = RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, 2.10), NOW))      # fair 0.5 * 2.10 = +5%
        self.assertEqual((e['state'], e['ok']), ('pass', True)); self.assertEqual(RC.verdict(r)[0], True)
        t15 = NOW + dt.timedelta(minutes=15)
        e = RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, 2.02, ts=ISO(t15)), t15))   # +1% < 2%
        self.assertEqual((e['state'], e['ok']), ('gone', False)); self.assertIn('below 2%', e['why'])
        ok, why = RC.verdict(r); self.assertFalse(ok); self.assertIn('edge gone (recheck 7:45)', why)
        t = main_row(market='player_threes', sport='nba', key='ev1|player_threes|P One|25.5')
        e = RC.eval_main(t, mainQ(1.95, 1.95, 2.07, market='player_threes'), NOW)     # +3.5% proportional, strict ~3.5 < 4
        self.assertEqual(e['state'], 'gone'); self.assertIn('threes', e['why'])

    def test_pinnacle_pulled_and_stale_keep_last_verdict(self):
        r = main_row()
        e = RC.apply(r, RC.eval_main(r, {}, NOW))
        self.assertEqual((e['state'], e['ok']), ('pin_off', True)); self.assertIn('kept pass', e['kept'])
        RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, 2.0), NOW + dt.timedelta(minutes=3)))          # gone
        old = ISO(NOW - dt.timedelta(minutes=20))
        e = RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, 2.3, ts=old), NOW + dt.timedelta(minutes=6)))
        self.assertEqual((e['state'], e['ok']), ('stale', False))      # stale never turns a 'gone' back on
        r2 = dict(main_row()); r2.pop('recheck')                        # no earlier verdict -> fail closed
        self.assertFalse(RC.apply(r2, RC.eval_main(r2, {}, NOW))['ok'])

    def test_unreadable_verdict(self):
        for v in (None, {}, {'ok': 'yes'}, 'pass'):
            self.assertFalse(RC.verdict({'recheck': v})[0])
        self.assertFalse(RC.verdict({})[0])

    def test_history_text_and_checkpoints(self):
        r = main_row()
        for m, fd in ((15, 2.12), (30, 2.08), (45, 2.01)):      # 7:15 / 7:30 / 7:45 -> 6.0% / 4.0% / gone
            t = dt.datetime(2026, 12, 24, 0, m, tzinfo=dt.timezone.utc)
            RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, fd, ts=ISO(t)), t))
        self.assertTrue(r['recheck_text'].startswith('Edge rechecked 7:15 / 7:30 / 7:45: still 6.0% / 4.0% / gone'), r['recheck_text'])
        self.assertEqual([h['kind'] for h in r['rechecks']][0], 'flag')
        n = len(r['rechecks'])
        t = dt.datetime(2026, 12, 24, 0, 47, tzinfo=dt.timezone.utc)      # same state, 2 min later, same bucket -> not kept in the history
        RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, 2.01, ts=ISO(t)), t))
        self.assertEqual(len(r['rechecks']), n); self.assertEqual(r['recheck']['at'], '7:47')
        self.assertEqual(len(RC.PENDING), 4)                                # but every recheck is in the research log

    def test_due_stops_ten_minutes_before(self):
        r = main_row()
        self.assertTrue(RC.due(r, NOW))
        self.assertFalse(RC.due(r, dt.datetime(2026, 12, 24, 1, 0, 30, tzinfo=dt.timezone.utc)))     # 9.5 min before
        self.assertFalse(RC.due(dict(r, won=1), NOW))
        self.assertFalse(RC.due(r, NOW, flagged_now=r['flagged']))

    def test_recheck_main_only_fetched_games_and_not_outlier_rows(self):
        a, b, c = main_row(), main_row(odds_id='ev2', key='ev2|x'), main_row(rule='outlier book', key='ev1|o')
        n = RC.recheck_main([a, b, c], {'ev1': mainQ(1.95, 1.95, 2.10)}, NOW, ISO(NOW))
        self.assertEqual(n, 1); self.assertEqual(a['recheck']['kind'], 'recheck'); self.assertEqual(b['recheck']['kind'], 'flag')

    def test_assists_shin_rule(self):
        from sharp.lane_tiers import RELIVE_1217
        r = dict(key='pl:ev1|player_assists|F One|0.5|over', lane='nhl_assists_gap', sport='nhl', odds_id='ev1', start=START, market='player_assists',
                 player='F One', line=0.5, side='over', price=2.3, flagged='2026-12-24T00:12:00Z')
        RC.stamp_flag(r, NOW)
        self.assertLessEqual(RELIVE_1217['nhl_assists_gap'], START)
        Q = {('player_assists', 'F One', 0.5): {'pinnacle': {'over': 2.1, 'under': 1.74, 'ts': TS}, 'draftkings': {'over': 2.35, 'under': 1.6, 'ts': TS}}}
        e = RC.eval_lanes(r, Q, NOW)
        self.assertEqual(e['state'], 'pass', e)
        Q[('player_assists', 'F One', 0.5)]['draftkings']['over'] = 2.2      # EV ~ +2.5% < 4%
        self.assertEqual(RC.eval_lanes(r, Q, NOW)['state'], 'gone')

    def test_pilot_main_line_and_gap(self):
        from sharp import props_paper_1217 as P17
        r = dict(key='p17:nba_threes_under_dog_b2b:ev1|player_threes|D One|under', lane='nba_threes_under_dog_b2b', sport='nba', odds_id='ev1', start=START,
                 market='player_threes', player='D One', line=2.5, side='under', price=1.9, flagged='2026-12-24T00:12:00Z', pin_age_min=0.5)
        RC.stamp_flag(r, NOW)
        BB = {'pinnacle': {('over', 2.5): 1.95, ('under', 2.5): 1.87, 'ts': TS},
              'draftkings': {('over', 2.5): 1.9, ('under', 2.5): 1.9, 'ts': TS}, 'fanduel': {('over', 2.5): 1.9, ('under', 2.5): 1.88, 'ts': TS}}
        Q = {('player_threes', 'D One'): BB}
        self.assertEqual(RC.eval_1217(r, Q, NOW)['state'], 'pass')          # no EV bar in this lane: the rule is the main line + floor + trim
        BB['pinnacle'].update({('over', 1.5): 1.55, ('under', 1.5): 2.4, ('over', 2.5): 2.6, ('under', 2.5): 1.5})   # main line moved to 1.5
        e = RC.eval_1217(r, Q, NOW); self.assertEqual(e['state'], 'gone'); self.assertIn('main line', e['why'])
        g = dict(r, key='p17:nba_reb_under_star_home_or_dog:ev1|player_rebounds|R One|under', lane='nba_reb_under_star_home_or_dog', market='player_rebounds',
                 player='R One', line=8.5)
        BB = {'pinnacle': {('over', 8.5): 1.8, ('under', 8.5): 2.05, 'ts': TS},
              **{b: {('over', 8.5): 1.7, ('under', 8.5): 2.2, 'ts': TS} for b in ('draftkings', 'fanduel', 'williamhill_us')}}
        self.assertEqual(RC.eval_1217(g, {('player_rebounds', 'R One'): BB}, NOW)['state'], 'pass')
        for b in ('draftkings', 'fanduel', 'williamhill_us'): BB[b][('under', 8.5)] = 2.0      # EV < 2%
        self.assertEqual(RC.eval_1217(g, {('player_rebounds', 'R One'): BB}, NOW)['state'], 'gone')
        BB['williamhill_us'] = {'ts': TS}; BB['draftkings'][('under', 8.5)] = 2.3            # 2 of 3 books post it -> rule_now fails
        e = RC.eval_1217(g, {('player_rebounds', 'R One'): BB}, NOW); self.assertEqual(e['state'], 'gone'); self.assertIn('3', e['why'])

    def test_flush_appends(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, 'rc.jsonl')
        r = main_row(); RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, 2.1), NOW))
        self.assertEqual(RC.flush(p), 1); self.assertEqual(RC.flush(p), 0)
        L = [json.loads(l) for l in open(p)]
        self.assertEqual((L[0]['key'], L[0]['state'], L[0]['flag_price']), (r['key'], 'pass', 2.0))
        shutil.rmtree(d)


class Loop(unittest.TestCase):
    def test_verdict_flip_pushes(self):
        from sharp import props_loop as PLp
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data', 'state'))
        p = os.path.join(d, 'data', 'state', 'props_live.json')
        json.dump(dict(rows=[dict(key='k', recheck=dict(ok=True))]), open(p, 'w'))
        before = PLp.verdicts(d)
        json.dump(dict(rows=[dict(key='k', recheck=dict(ok=False))]), open(p, 'w'))
        self.assertNotEqual(before, PLp.verdicts(d))
        self.assertIn('data/state/props_recheck.jsonl', PLp.FILES)
        shutil.rmtree(d)

    def test_every_recheck_pushes(self):
        # review r2: a row rechecked with no flip must still reach main this pass (placers refuse a verdict > 12 min old)
        from sharp import props_loop as PLp
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data', 'state')); p = os.path.join(d, 'data', 'state', 'props_live.json')
        for sp in ('nba', 'nhl', 'nfl'):
            os.makedirs(os.path.join(d, 'data', sp)); json.dump({'g': {'start': '2026-12-24T01:10:00Z'}}, open(os.path.join(d, 'data', sp, 'schedule.json'), 'w'))
        clock = [dt.datetime(2026, 12, 24, 0, 20, tzinfo=dt.timezone.utc)]; pushes = []
        def run():
            clock[0] += dt.timedelta(minutes=1)
            json.dump(dict(rows=[dict(key='k', recheck=dict(ok=True, state='pass', t=ISO(clock[0])))]), open(p, 'w')); return True
        def sleep(s_): clock[0] += dt.timedelta(seconds=s_)
        PLp.loop(run, lambda m: pushes.append(clock[0]) or True, now_fn=lambda: clock[0], sleep_fn=sleep, every=240, minutes=40, lookahead=65,
                 root=d, heartbeat=600)
        gaps = [(b_ - a_).total_seconds() / 60 for a_, b_ in zip(pushes, pushes[1:])]
        self.assertTrue(gaps and max(gaps) <= 5, gaps)
        shutil.rmtree(d)

    def test_workflow_checks_out_the_log(self):
        self.assertIn('/data/state/props_recheck.jsonl', open(os.path.join(ROOT, '.github', 'workflows', 'props.yml')).read())


NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)


@unittest.skipUnless(NODE, 'node not installed')
class Board(unittest.TestCase):
    """portal/act_now.js: a live prop row whose latest recheck says gone (or is unreadable) leaves ACT NOW for NOT BETTING with the reason;
    passing again puts it back. The history text rides on the row."""
    def run_js(self, rows):
        js = r"""
const AN = require(process.argv[2]); const I = JSON.parse(require('fs').readFileSync(0, 'utf8')); I.now = Date.parse(I.now); I.skipped = new Set();
const M = AN.build(I); const nb = {}; for (const o of Object.values(M.notbet)) for (const g of Object.values(o)) for (const x of g.rows) nb[x.id] = [x.reason, x.edge];
console.log(JSON.stringify({act: M.act.props.map(x => [x.id, x.edge]), nb}));"""
        f = os.path.join(ROOT, 'tests', '_rc_runner.js'); open(f, 'w').write(js)
        try:
            PL = dict(lanes=dict(live=['nhl_saves_under_gap']), rows=rows)
            p = subprocess.run([NODE, f, os.path.join(ROOT, 'portal', 'act_now.js')], input=json.dumps(dict(BL=dict(rows=[]), PL=PL, now='2026-12-24T00:30:00Z')),
                               capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr); return json.loads(p.stdout)
        finally: os.remove(f)

    def test_gone_moves_to_not_betting(self):
        r = main_row(lane='nhl_saves_under_gap', live=True, size_u=0.25)
        t = dt.datetime(2026, 12, 24, 0, 15, tzinfo=dt.timezone.utc)
        RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, 2.12, ts=ISO(t)), t))
        o = self.run_js([r]); self.assertEqual(len(o['act']), 1); self.assertIn('still 6.0%', o['act'][0][1])
        t = dt.datetime(2026, 12, 24, 0, 30, tzinfo=dt.timezone.utc)
        RC.apply(r, RC.eval_main(r, mainQ(1.95, 1.95, 2.0, ts=ISO(t)), t))
        o = self.run_js([r]); self.assertEqual(o['act'], [])
        reason, edge = o['nb']['pr:' + r['key']]; self.assertEqual(reason, 'edge gone (recheck 7:30)'); self.assertIn('/ gone', edge)
        o = self.run_js([dict(r, recheck=None)]); self.assertIn('unreadable', o['nb']['pr:' + r['key']][0])


if __name__ == '__main__':
    unittest.main()

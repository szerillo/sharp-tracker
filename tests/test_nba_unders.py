#!/usr/bin/env python3
"""12/29: NBA unders v BetOnline (sharp/nba_unders.py): the frozen rule, the two readings on the job's own clock, grading, board rows. No network.
Run: python3 tests/test_nba_unders.py"""
import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
from sharp import nba_unders as U, probe_lanes as PB, private_guard as PV
T0 = dt.datetime(2026, 12, 30, 0, 0, tzinfo=dt.timezone.utc); START = '2026-12-30T01:10:00Z'      # 70 minutes later


def odds(under=2.10, bol=(1.80, 2.0), book='fanduel', line=5.5, start=START, extra=(), mk='player_rebounds', player='Trey Lyles', over=1.70):
    b = lambda k, o, u, ln=line: dict(key=k, markets=[dict(key=mk, last_update='x', outcomes=[dict(name='Over', description=player, price=o, point=ln), dict(name='Under', description=player, price=u, point=ln)])])
    return dict(commence_time=start, bookmakers=([b('betonlineag', *bol)] if bol else []) + ([b(book, over, under)] if under else []) + list(extra))


class Net:
    def __init__(self, answers, events=None): self.a = list(answers); self.pushed = []; self.asked = []; self.ev = events if events is not None else [dict(id='g1', commence_time=START, home_team='Denver Nuggets', away_team='Minnesota Timberwolves')]
    def events(self): return self.ev
    def odds(self, eid): self.asked.append(CLOCK[0]); return self.a.pop(0) if self.a else None
    def espn(self, e): return '401'
    def favdog(self, e, player): return 'dog', None
    def push(self, m): self.pushed.append((CLOCK[0], m)); return True


CLOCK = [T0]
def now(): return CLOCK[0]
def sleep(s): CLOCK[0] += dt.timedelta(seconds=s)


class Rule(unittest.TestCase):
    def test_fair_and_edge(self):
        f = U.flags(U.quotes(odds()))                                            # fair under = .5 / (.5556 + .5) = 47.37%; x 2.10 = -0.5%
        self.assertEqual(f, []); f = U.flags(U.quotes(odds(under=2.16)))         # +2.3%
        self.assertEqual((len(f), f[0]['book'], f[0]['price1']), (1, 'FanDuel', 2.16)); self.assertAlmostEqual(f[0]['edge1'], 0.4736842 * 2.16 - 1, places=4)

    def test_what_is_not_a_flag(self):
        for q in (odds(under=2.16, bol=None), odds(under=2.16, bol=(1.80, None)), odds(under=2.16, bol=(1.2, 1.2)), odds(under=2.7), odds(under=2.16, book='draftkings'), odds(under=2.16, over=2.10),
                  odds(under=2.16, mk='player_blocks'), odds(under=2.16, mk='player_rebounds_alternate'), {}, None):
            self.assertEqual(U.flags(U.quotes(q)), [], q)                        # no reference, hold out of range, over 25%, DraftKings, the over is the bigger edge, other markets

    def test_better_of_the_two_books_and_one_a_player_and_stat(self):
        cz = dict(key='williamhill_us', markets=[dict(key='player_rebounds', outcomes=[dict(name='Under', description='Trey Lyles', price=2.20, point=5.5)])])
        self.assertEqual(U.flags(U.quotes(odds(under=2.16, extra=[cz])))[0]['book'], 'Caesars')
        a, b = odds(under=2.16), odds(under=2.25, line=6.5); a['bookmakers'] += b['bookmakers']; f = U.flags(U.quotes(a)); self.assertEqual([(x['line'], x['price1']) for x in f], [(6.5, 2.25)])


class Two(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.old = U.LOG, U.LIVE; U.LOG, U.LIVE = (os.path.join(self.d.name, x) for x in ('log.jsonl', 'live.json')); CLOCK[0] = T0
        self.args = U.save.__defaults__; U.save.__defaults__ = (U.LOG, U.LIVE); self.la = U.load.__defaults__, U.bet_rows.__defaults__; U.load.__defaults__ = U.bet_rows.__defaults__ = (U.LOG,)
    def tearDown(self): U.LOG, U.LIVE = self.old; U.save.__defaults__ = self.args; U.load.__defaults__, U.bet_rows.__defaults__ = self.la; self.d.cleanup()

    def run_(self, answers, **k):
        n = Net(answers, **k); S = U.loop(n, now, sleep); return n, S, list(S['rows'].values())

    def test_confirmed_five_minutes_later(self):
        n, S, R = self.run_([odds(under=2.16), odds(under=2.18)])
        self.assertEqual([(r['state'], r['price2'], r['gap_s']) for r in R], [('confirmed', 2.18, 300)]); self.assertEqual(R[0]['key'], 'pbu:401:trey-lyles.rebounds')
        m = [(U.ts(START) - t).total_seconds() / 60 for t in n.asked]; self.assertTrue(64 <= m[0] <= 65.5 and 59 <= m[1] <= 60.5, m)
        self.assertEqual(len(n.pushed), 2); self.assertEqual(json.load(open(U.LIVE))['rows'][0]['state'], 'confirmed')
        b = U.bet_rows(); self.assertEqual((b[0]['id'], b[0]['price'], b[0]['probe'], b[0]['cat']), ('pbu:401:trey-lyles.rebounds', round(1 / 2.18, 4), True, 'paper P'))
        PV.check_board(dict(rows=b)); self.assertNotIn('$', json.dumps(b)); b[0]['board_status'] = 'paper'; PB.stamp_status(b); self.assertEqual(b[0]['board_status'], 'probe')

    def test_failed_is_logged_and_not_on_the_board(self):
        for second, why in ((odds(under=2.12), 'edge'), (odds(under=None), 'gone'), (odds(under=2.16, bol=(1.9, None)), 'both sides'), (odds(under=2.16, line=6.5), 'gone')):
            self.tearDown(); self.setUp(); n, S, R = self.run_([odds(under=2.16), second]); self.assertEqual(R[0]['state'], 'failed'); self.assertIn(why, R[0]['why']); self.assertEqual(U.bet_rows(), []); self.assertEqual(len(U.load()), 1)

    def test_no_flag_costs_one_reading(self):
        n, S, R = self.run_([odds()]); self.assertEqual((len(n.asked), R, S['games']['g1']['flags']), (1, [], 0))

    def test_a_late_job(self):
        CLOCK[0] = T0 + dt.timedelta(minutes=12); n, S, R = self.run_([odds(under=2.16), odds(under=2.16)]); self.assertEqual(R[0]['state'], 'confirmed')      # 58 minutes out: still in the window
        self.tearDown(); self.setUp(); CLOCK[0] = T0 + dt.timedelta(minutes=16); n, S, R = self.run_([odds(under=2.16)]); self.assertEqual((n.asked, R), ([], [])); self.assertIn('missed', S['games']['g1'])

    def test_a_job_that_died_between_the_readings(self):
        n, S, R = self.run_([odds(under=2.16), odds(under=2.16)]); R[0].update(state='pending', t1=U.iso(CLOCK[0] - dt.timedelta(minutes=8))); U.save(S['rows'], S['games'], CLOCK[0])
        n, S, R = self.run_([odds(under=2.16)]); self.assertEqual(R[0]['state'], 'failed'); self.assertIn('not 4 to 6', R[0]['why'])

    def test_the_owed_reading_is_taken_after_the_time_is_up_and_games_are_kept(self):
        n = Net([odds(under=2.16), odds(under=2.16)]); S = U.loop(n, now, sleep, minutes=6); self.assertEqual([r['state'] for r in S['rows'].values()], ['confirmed'])
        n2, S2, R2 = self.run_([]); self.assertEqual(n2.asked, [])                # the next job does not read the same game again

    def test_nothing_near_ends_at_once_and_a_dead_list_is_loud(self):
        n, S, R = self.run_([], events=[]); self.assertEqual((n.asked, CLOCK[0]), ([], T0))
        x = Net([]); x.ev = None
        with self.assertRaises(RuntimeError): U.loop(x, now, sleep)

    def test_a_moved_start_and_tags(self):
        n, S, R = self.run_([odds(under=2.16, start='2026-12-30T02:10:00Z')]); self.assertEqual(R, []); self.assertIn('moved', S['games']['g1']['missed'])
        self.tearDown(); self.setUp(); n, S, R = self.run_([odds(under=2.16, mk='player_threes', line=3.5)] * 2); self.assertEqual(R[0]['tags'], ['high line', 'underdog threes'])

    def test_grading(self):
        import sharp.player_match as PM, sharp.props_test as PT
        n, S, R = self.run_([odds(under=2.16), odds(under=2.16)]); real = PM.GameBox, PT.summary_same_game, PT.stat; later = CLOCK[0] + dt.timedelta(hours=6)
        class Box:
            def __init__(self, *a): pass
            def look(self, r): return 'ok', ANS[0]
        PM.GameBox, PT.summary_same_game, PT.stat = Box, lambda d, s: True, lambda sp, mk, p: p; done = lambda u: dict(header=dict(competitions=[dict(status=dict(type=dict(completed=True)))]))
        try:
            for ans, won in ((5, 1), (6, 0), (None, 'void')):
                ANS[0] = ans; S['rows'][R[0]['key']]['won'] = None; self.assertEqual(U.grade(S['rows'], later, done), 1); self.assertEqual(R[0]['won'], won)
            U.save(S['rows'], S['games'], later); self.assertEqual((U.bet_rows()[0]['won'], bool(U.bet_rows()[0]['excluded'])), (None, True))
            R[0]['won'] = None; self.assertEqual(U.grade(S['rows'], later, lambda u: None), 0)
        finally: PM.GameBox, PT.summary_same_game, PT.stat = real


class Hours(unittest.TestCase):
    def test_the_workflow_says_the_hours_pulse_really_runs_it(self):
        import re
        W = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.github', 'workflows')
        with open(os.path.join(W, 'pulse.yml')) as f: lo, hi = map(int, re.search(r'\$hh -ge (\d+) \] && \[ \$hh -le (\d+) \]; then fire nba_unders', f.read()).groups())
        with open(os.path.join(W, 'nba_unders.yml')) as f: self.assertIn(f'every 5 minutes, {lo} AM to {hi - 12}:59 PM ET', f.read())


ANS = [None]
if __name__ == '__main__': unittest.main()

"""Odds API pulls 15-20 (Jan 1 2027) against a fake API: no network, no credits, temp folder only."""
import contextlib, datetime as dt, glob, gzip, io, json, os, re, shutil, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path[:0] = [ROOT, os.path.join(ROOT, 'loggers')]
import oddsapi_pulls as P

ATP, WTA = 'tennis_atp_us_open', 'tennis_wta_us_open'
S0 = {'epl': {'e_new': ['2026-10-03T14:00:00Z', 'Arsenal', 'Spurs'], 'e_old': ['2025-10-04T14:00:00Z', 'Arsenal', 'Spurs']}}
X0 = {'wnba': {'w1': ['2026-07-01T23:00:00Z', 'Aces', 'Liberty'], 'w0': ['2024-07-01T23:00:00Z', 'Aces', 'Liberty']},
      ATP: {'a1': ['2026-09-01T16:05:00Z', 'Jannik Sinner', 'Ben Shelton'], 'a0': ['2023-09-01T16:00:00Z', 'Jannik Sinner', 'Ben Shelton']},
      WTA: {'b1': ['2026-09-01T16:05:00Z', 'Iga Swiatek', 'Coco Gauff']}}


class Api:
    """answers like the historical API; bills 10 x markets (event calls: only the markets that came back)."""
    def __init__(self, left, empty=()): self.left = left; self.urls = []; self.empty = empty
    def get(self, url):
        self.urls.append(url)
        if '/sports/?' in url: return [], 0, self.left, 'ok'
        key = re.search(r'/sports/([^/]+)/', url)[1]; mk = re.search(r'markets=([^&]+)', url)[1].split(','); at = re.search(r'date=(.+)$', url)[1]
        bk = re.search(r'bookmakers=([^&]+)', url)[1].split(','); assert len(bk) <= 10
        G = {**S0, **X0}; sp = {'basketball_wnba': 'wnba', 'soccer_epl': 'epl'}.get(key, key)
        ev = re.search(r'/events/([^/]+)/odds', url)
        def game(i):
            s, h, a = G[sp][i]
            return dict(id=i, commence_time=s, home_team=h, away_team=a, bookmakers=[dict(key=bk[0], markets=[dict(key=m, outcomes=[dict(name=h, price=1.9), dict(name=a, price=2.0)]) for m in mk if m not in self.empty])])
        if ev: d = game(ev[1]); c = 10 * len([m for m in mk if m not in self.empty])        # KeyError here = wrong tournament key
        else: d = [game(i) for i in G[sp]]; c = 10 * len(mk)
        self.left -= c
        return dict(timestamp=at, data=d), c, self.left, 'ok'


class Extra(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d)
        pp = lambda n: os.path.join(self.d, n)
        for f, v in (('_schedule.json.gz', S0), ('_schedule_extra.json.gz', X0)):
            with gzip.open(pp(f), 'wt') as h: json.dump(v, h)
        for k, v in dict(ARC=self.d, SCHED=pp('_schedule.json.gz'), XSCHED=pp('_schedule_extra.json.gz'), TRIM=pp('_trim.json'), KEY='fake').items():
            m = mock.patch.object(P, k, v); m.start(); self.addCleanup(m.stop)
        m = mock.patch.object(P.time, 'sleep', lambda s: None); m.start(); self.addCleanup(m.stop)

    def run_pull(self, pull, sh, api, floor=1500000):
        with mock.patch.object(P, 'get', api.get), mock.patch.object(sys, 'argv', ['x', 'run', '--pull', str(pull), '--shard', sh, '--floor', str(floor)]), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as e: P.cmd_run()
        R = [json.loads(l) for f in glob.glob(f'{self.d}/*/p{pull}_*{sh}*.gz') for l in gzip.open(f, 'rt')]
        return e.exception.code, R, json.load(open(f'{self.d}/_status/p{pull}_{sh}.json'))

    def test_shards_cover_only_the_missing_seasons(self):
        S = P.load_sched(); now = dt.datetime(2027, 1, 1, tzinfo=P.UTC)
        self.assertEqual([P.shards(p, S, now) for p in range(15, 21)], [['epl_2026'], ['wnba_2026'], ['wnba_2026'], ['tennis_2026', 'tennis_2023'], ['tennis_2026'], ['epl_2025']])

    def test_tennis_board_asks_each_tournament(self):
        api = Api(2000000); rc, R, st = self.run_pull(18, 'tennis_2026', api)
        self.assertEqual((rc, st['state'], st['calls'], st['spent']), (0, 'done', 6, 60))
        self.assertEqual({(r['key'], r['id']) for r in R}, {(ATP, 'a1'), (WTA, 'b1')})
        self.assertEqual({r['asked'] for r in R}, {'2026-09-01T13:00:00Z', '2026-09-01T15:00:00Z', '2026-09-01T16:00:00Z'})
        self.assertTrue(all(r['asked'] < r['start'] for r in R))
        n = len(api.urls); self.run_pull(18, 'tennis_2026', api); self.assertEqual(len(api.urls), n + 1)     # resumed: only the free balance call

    def test_tennis_keeps_the_last_listing_only(self):
        S = P.load_sched(); S[ATP]['a1_placeholder'] = ['2026-08-31T00:00:00Z', 'Ben Shelton', 'Jannik Sinner']
        G = P.games(S, 'tennis', dt.datetime(2027, 1, 1, tzinfo=P.UTC)); self.assertEqual({g[0] for g in G}, {'a1', 'a0', 'b1'})
        self.assertEqual(len(P.board_asks(18, 'tennis', [g for g in G if g[0] == 'a0'])), 2)       # before 2026: T-60 and close

    def test_first_set_uses_the_right_tournament_key(self):
        rc, R, st = self.run_pull(19, 'tennis_2026', Api(2000000))
        self.assertEqual((rc, st['calls'], st['spent']), (0, 2, 20)); self.assertEqual({r['game_id'] for r in R}, {'a1', 'b1'})

    def test_events_bill_what_came_back(self):
        _, R, st = self.run_pull(17, 'wnba_2026', Api(2000000, empty=('team_totals',)))
        self.assertEqual((st['calls'], st['spent'], sorted(r['snap'] for r in R)), (2, 80 + 30, ['t180', 't60']))
        self.assertEqual(self.run_pull(15, 'epl_2026', Api(2000000))[2]['spent'], 100)
        self.assertEqual(self.run_pull(20, 'epl_2025', Api(2000000))[2]['spent'], 20)

    def test_wnba_board(self):
        _, R, st = self.run_pull(16, 'wnba_2026', Api(2000000))
        self.assertEqual((st['calls'], st['spent'], {r['id'] for r in R}), (6, 180, {'w1'}))

    def test_never_below_the_floor(self):
        api = Api(1505025); _, R, _ = self.run_pull(18, 'tennis_2026', api); self.assertEqual({r['asked'] for r in R}, {'2026-09-01T16:00:00Z'})      # newest first
        for left in (1500000, 1504999, 1505020, 1505035):
            shutil.rmtree(self.d + '/_done', True); api = Api(left); rc, _, st = self.run_pull(18, 'tennis_2026', api)
            self.assertEqual((rc, st['state']), (3, 'floor')); self.assertGreaterEqual(api.left, min(left, 1505000))
        with self.assertRaises(SystemExit): self.run_pull_low()

    def run_pull_low(self):
        with mock.patch.object(sys, 'argv', ['x', 'run', '--pull', '18', '--shard', 'tennis_2026', '--floor', '1400000']): P.cmd_run()

    def test_old_pulls_ask_the_same_times(self):
        S = P.load_sched(); G = P.games(S, 'epl', dt.datetime(2027, 1, 1, tzinfo=P.UTC))
        self.assertEqual([k for k, _, _ in P.board_asks(4, 'epl', G)], [P.iso(w) for w in sorted(P.board_times(4, 'epl', G))])
        self.assertEqual({k for _, _, k in P.board_asks(4, 'epl', G)}, {'soccer_epl'})

    def test_extra_schedule(self):
        seen = []
        def get(url):
            if '/sports/?' in url: return [dict(key=ATP), dict(key='tennis_atp_new'), dict(key='golf_x')], 0, 2000000, 'ok'
            k = re.search(r'/sports/([^/]+)/events', url)[1]; seen.append(k)
            return dict(data=[dict(id='n_' + k, commence_time='2026-08-30T15:00:00Z', home_team='A', away_team='B')]), 1, 1999999, 'ok'
        with mock.patch.object(P, 'get', get), mock.patch.object(sys, 'argv', ['x', 'extra-schedule']), contextlib.redirect_stdout(io.StringIO()): P.cmd_extra_schedule()
        S = P.load_sched()
        self.assertIn('n_tennis_atp_new', S['tennis_atp_new']); self.assertIn('n_basketball_wnba', S['wnba']); self.assertIn('a1', S[ATP]); self.assertIn('e_new', S['epl'])
        self.assertLess(len(seen), 12000)

    def test_order(self):
        self.assertEqual(P.ORDER[P.ORDER.index(1) + 1:], [16, 15, 17, 18, 19, 20]); self.assertEqual(sorted(P.ORDER), sorted(P.PULLS))


if __name__ == '__main__': unittest.main()

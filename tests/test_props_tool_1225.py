"""12/25 props tool (workspace research/process/PROPS_TOOL_1225.md): the two stat names that kept Novig threes and Kalshi saves out of the
stored quotes, and the Kalshi reference stamp (sharp/props_kalshi_ref.py, paper recording only).
No network. Run: python3 -m unittest tests.test_props_tool_1225"""
import datetime as dt, hashlib, json, os, shutil, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import sports as S, props_kalshi_ref as KR, props_loop as PL

NOW = dt.datetime(2026, 12, 24, 0, 13, 0, tzinfo=dt.timezone.utc)      # 7:13 PM New York, Dec 23
START = '2026-12-24T01:10:00Z'                                          # Dec 23 in New York
FLAG = '2026-12-24T00:12:00Z'


def mkt(player, n, bid, ask, ev='26DEC23TORBKN', series='KXNBA3PT', code='X'):
    return dict(ticker=f'{series}-{ev}-{code}-{n}', event_ticker=f'{series}-{ev}', yes_sub_title=f'{player}: {n}+', floor_strike=n - 0.5,
                yes_bid_dollars=f'{bid:.4f}', yes_ask_dollars=f'{ask:.4f}', status='active')


def row(player='R.J. Barrett', line=1.5, price=2.10, fair=0.5, market='player_threes', sport='nba', side='under', flagged=FLAG, **k):
    r = dict(key=f'ev1|{market}|{player}|{line}', sport=sport, game='Toronto Raptors @ Brooklyn Nets', start=START, market=market, player=player,
             line=line, side=side, book='FD', price=price, fair=fair, pin_ts='2026-12-24T00:11:30Z', book_ts='2026-12-24T00:11:40Z', flagged=flagged)
    r.update(k); return r


class StatNames(unittest.TestCase):
    def test_novig_threes_type_is_read(self):
        # Novig's market type is THREE_POINTERS_MADE (the placer reads that type and fills threes there). The old table only had
        # THREE_POINTERS, so the tracker never stored one Novig threes price.
        self.assertEqual(S.NOVIG_PROPS['nba'].get('THREE_POINTERS_MADE'), '3PM')

    def test_kalshi_saves_series_is_read(self):
        # Kalshi's saves series is KXNHLSAVE: prefix KXNHL + 'SAVE'. 'SAVES' gave KXNHLSAVES, which has never held a market.
        self.assertEqual(S.KALSHI_PROPS['nhl'].get('SAVE'), 'SAVES')
        self.assertEqual(S.SPORTS['nhl']['kalshi'] + 'SAVE', KR.SERIES[('nhl', 'player_total_saves')])

    def test_novig_threes_fill_gets_a_stat(self):
        # sharp/exchange_fills.py maps our own Novig fills through the same table: a threes fill used to come back with no stat
        self.assertIn('THREE_POINTERS_MADE', S.NOVIG_PROPS['nba'])
        self.assertEqual({S.NOVIG_PROPS['nba'][k] for k in ('THREE_POINTERS_MADE', 'THREE_POINTERS')}, {'3PM'})


class Record(unittest.TestCase):
    def test_under_mid_both_times_and_rule(self):
        m = [mkt('RJ Barrett', 2, 0.46, 0.48), mkt('RJ Barrett', 3, 0.20, 0.23), mkt('Cam Thomas', 2, 0.60, 0.62)]
        rec = KR.record(row(), m, NOW)                       # under 1.5 = NO on 2+: YES mid 0.47 -> our side 0.53
        self.assertEqual(rec['status'], 'ok'); self.assertEqual(rec['ticker'], 'KXNBA3PT-26DEC23TORBKN-X-2')
        self.assertAlmostEqual(rec['mid_yes'], 0.47); self.assertAlmostEqual(rec['kalshi_fair'], 0.53); self.assertTrue(rec['tight'])
        self.assertEqual((rec['pin_ts'], rec['kalshi_read_ts']), ('2026-12-24T00:11:30Z', '2026-12-24T00:13:00Z'))      # both quote times
        self.assertEqual((rec['pin_age_s'], rec['flag_to_read_s']), (90, 60))
        self.assertAlmostEqual(rec['ev_pin'], 5.0); self.assertAlmostEqual(rec['fair_avg'], 0.515); self.assertAlmostEqual(rec['ev_avg'], 8.15)
        self.assertEqual(rec['paper_rule'], 'keep')

    def test_rule_skips_under_two_percent_on_the_average(self):
        m = [mkt('RJ Barrett', 2, 0.54, 0.56)]               # our side 0.45; average with Pinnacle 0.50 = 0.475; x 2.10 = -0.25%
        rec = KR.record(row(), m, NOW)
        self.assertAlmostEqual(rec['ev_avg'], -0.25); self.assertEqual(rec['paper_rule'], 'skip')
        self.assertEqual(KR.record(row(price=2.148), [mkt('RJ Barrett', 2, 0.54, 0.56)], NOW)['paper_rule'], 'keep')    # 0.475 x 2.148 = +2.03%
        self.assertEqual(KR.record(row(price=2.146), [mkt('RJ Barrett', 2, 0.54, 0.56)], NOW)['paper_rule'], 'skip')    # +1.94%

    def test_over_side_uses_the_yes_mid(self):
        rec = KR.record(row(player='Auston Matthews', market='player_assists', sport='nhl', side='over', line=0.5, price=2.5, fair=0.42),
                        [mkt('Auston Matthews', 1, 0.36, 0.38, series='KXNHLAST')], NOW)
        self.assertAlmostEqual(rec['kalshi_fair'], 0.37); self.assertAlmostEqual(rec['fair_avg'], 0.395); self.assertEqual(rec['paper_rule'], 'skip')

    def test_wide_or_one_sided_price_gives_no_rule(self):
        wide = KR.record(row(), [mkt('RJ Barrett', 2, 0.40, 0.50)], NOW)
        self.assertEqual((wide['status'], wide['tight'], wide['paper_rule']), ('ok', False, None)); self.assertAlmostEqual(wide['mid_yes'], 0.45)
        empty = KR.record(row(), [mkt('RJ Barrett', 2, 0.0, 0.50)], NOW)
        self.assertEqual((empty['status'], empty['paper_rule'], empty.get('mid_yes')), ('no_quote', None, None))

    def test_names_lines_and_dates(self):
        m = [mkt('RJ Barrett', 2, 0.46, 0.48), mkt('Alexandre Sarr', 2, 0.30, 0.32), mkt('Luka Dončić', 4, 0.50, 0.52),
             mkt('Wendell Carter Jr.', 1, 0.40, 0.42), mkt('RJ Barrett', 2, 0.10, 0.12, ev='26DEC24TORNYK')]
        self.assertEqual(KR.record(row('R.J. Barrett'), m, NOW)['status'], 'ok')                      # dotted initials; tomorrow's game ignored
        self.assertAlmostEqual(KR.record(row('R.J. Barrett'), m, NOW)['mid_yes'], 0.47)
        self.assertEqual(KR.record(row('Luka Doncic', line=3.5), m, NOW)['status'], 'ok')              # accent
        self.assertEqual(KR.record(row('Wendell Carter Jr', line=0.5), m, NOW)['status'], 'ok')        # suffix
        sarr = KR.record(row('Alex Sarr'), m, NOW)
        self.assertEqual((sarr['status'], sarr.get('name_loose')), ('ok', True))                       # short first name, the only such player
        two = m + [mkt('Alexander Sarr', 2, 0.30, 0.32)]
        self.assertEqual(KR.record(row('Alex Sarr'), two, NOW)['status'], 'ambiguous')                 # two fit: no guess
        self.assertEqual(KR.record(row('R.J. Barrett', line=4.5), m, NOW)['status'], 'no_line')
        self.assertEqual(KR.record(row('Nobody Here'), m, NOW)['status'], 'no_player')
        self.assertEqual(KR.record(row('R.J. Barrett', start='2026-12-26T00:10:00Z'), m, NOW)['status'], 'no_event')
        self.assertEqual(KR.record(row(market='player_shots_on_goal', sport='nhl'), None, NOW)['status'], 'no_series')

    def test_namesakes_are_never_swapped(self):
        m = [mkt('Gary Payton', 2, 0.30, 0.32, code='A'), mkt('Gary Payton Jr.', 2, 0.46, 0.48, code='B'),
             mkt('Elias Pettersson (#40)', 2, 0.50, 0.52, code='C'), mkt('Elias Pettersson (#25)', 3, 0.20, 0.22, code='D')]
        jr = KR.record(row('Gary Payton Jr'), m, NOW); self.assertEqual((jr['status'], jr['kalshi_name']), ('ok', 'Gary Payton Jr.'))
        sr = KR.record(row('Gary Payton'), m, NOW); self.assertEqual((sr['status'], sr['kalshi_name']), ('ok', 'Gary Payton'))
        self.assertEqual(KR.record(row('Elias Pettersson'), m, NOW)['status'], 'ambiguous')            # two men, even when only one has the line
        self.assertEqual(KR.record(row('Wendell Carter Jr'), [mkt('Wendell Carter', 2, 0.4, 0.42)], NOW)['status'], 'ok')
        self.assertEqual(jr['event_ticker'], 'KXNBA3PT-26DEC23TORBKN')
        js = [mkt('Jalen Smith', 2, 0.30, 0.32, code='E'), mkt('JR Smith', 2, 0.46, 0.48, code='F')]      # review r2: 'JR' as a first name
        self.assertEqual(KR.record(row('J.R. Smith'), js, NOW)['kalshi_name'], 'JR Smith')
        self.assertEqual(KR.record(row('JR Smith'), js[:1], NOW)['status'], 'no_player')

    def test_flag_with_no_pinnacle_fair_still_records_kalshi(self):
        rec = KR.record(row(fair=None), [mkt('RJ Barrett', 2, 0.46, 0.48)], NOW)
        self.assertEqual((rec['status'], rec['paper_rule'], rec.get('ev_avg')), ('ok', None, None)); self.assertAlmostEqual(rec['kalshi_fair'], 0.53)


class Run(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(); self.sd = os.path.join(self.root, 'data', 'state'); os.makedirs(self.sd)
        self.addCleanup(shutil.rmtree, self.root, True); self.calls = []

    def write(self, name, rows):
        with open(os.path.join(self.sd, name), 'w') as f:
            for r in rows: f.write(json.dumps(r) + '\n')

    def http(self, markets):
        def f(url, timeout):
            self.calls.append(url); return {'markets': markets, 'cursor': ''}
        return f

    def digest(self):
        out = {}
        for n in sorted(os.listdir(self.sd)):
            if n == KR.LOG_NAME: continue
            with open(os.path.join(self.sd, n), 'rb') as f: out[n] = hashlib.sha256(f.read()).hexdigest()
        return out

    def log(self):
        p = os.path.join(self.sd, KR.LOG_NAME)
        if not os.path.exists(p): return []
        with open(p) as f: return [json.loads(l) for l in f]

    def test_writes_only_its_own_log_one_record_per_flag(self):
        self.write('props_paper.jsonl', [row(), row('Old Flag', flagged='2026-12-23T20:00:00Z'), row('Done Game', won=1)])
        self.write('props_paper_1217.jsonl', [row('Cam Thomas', key='p17:nba_threes_under_dog_b2b:ev1|player_threes|Cam Thomas|under', lane='nba_threes_under_dog_b2b'),
                                              row('Shot Guy', market='player_shots_on_goal', sport='nhl')])
        self.write('props_live.json', [{'rows': 'board'}])
        before = self.digest()
        http = self.http([mkt('RJ Barrett', 2, 0.46, 0.48), mkt('Cam Thomas', 2, 0.50, 0.52)])
        n = KR.run(now=NOW, root=self.root, http=http, now_fn=lambda: NOW)
        self.assertEqual(n, 3); self.assertEqual(self.digest(), before)                # no prop log and no board file changed by a byte
        L = {r['player']: r for r in self.log()}
        self.assertEqual(sorted(L), ['Cam Thomas', 'R.J. Barrett', 'Shot Guy'])         # a 4-hour-old flag and a graded row are left alone
        self.assertEqual((L['R.J. Barrett']['status'], L['Shot Guy']['status'], L['Cam Thomas']['lane']), ('ok', 'no_series', 'nba_threes_under_dog_b2b'))
        self.assertEqual(len(self.calls), 1)                                           # one Kalshi read for the series, shared by both flags
        self.assertEqual(KR.run(now=NOW, root=self.root, http=http, now_fn=lambda: NOW), 0)      # second pass: nothing new, no read
        self.assertEqual(len(self.calls), 1); self.assertEqual(len(self.log()), 3)

    def test_kalshi_down_is_retried_then_written_as_missed(self):
        self.write('props_paper.jsonl', [row()])
        def boom(url, timeout): raise OSError('down')
        self.assertEqual(KR.run(now=NOW, root=self.root, http=boom, now_fn=lambda: NOW), 0); self.assertEqual(self.log(), [])
        late = NOW + dt.timedelta(minutes=20)                                          # 21 minutes after the flag: too late for a flag-time quote
        self.assertEqual(KR.run(now=late, root=self.root, http=boom, now_fn=lambda: late), 1)
        rec = self.log()[0]; self.assertEqual((rec['status'], rec['paper_rule'], rec['kalshi_read_ts']), ('missed', None, None))
        self.assertEqual(KR.run(now=late, root=self.root, http=boom, now_fn=lambda: late), 0)

    def test_started_game_is_never_stamped(self):
        self.write('props_paper.jsonl', [row(start='2026-12-24T00:12:30Z')])
        self.assertEqual(KR.run(now=NOW, root=self.root, http=self.http([mkt('RJ Barrett', 2, 0.46, 0.48)]), now_fn=lambda: NOW), 0)

    def test_bad_reply_never_raises(self):
        self.write('props_paper.jsonl', [row()])
        self.assertEqual(KR.run(now=NOW, root=self.root, http=lambda u, t: {'markets': [{'nonsense': 1}, None]}, now_fn=lambda: NOW), 0)


class Loop(unittest.TestCase):
    def test_log_rides_the_push_and_the_job_checks_it_out(self):
        self.assertIn('data/state/props_kalshi_ref.jsonl', PL.FILES)
        with open(os.path.join(ROOT, '.github', 'workflows', 'props.yml')) as f: wf = f.read()
        self.assertIn('/data/state/props_kalshi_ref.jsonl\n', wf)                      # on its own line (a trailing comment breaks the pattern)

    def test_started_the_way_the_job_starts_it_the_stamp_imports(self):
        # review r1: `python3 sharp/props_loop.py` puts only sharp/ on the path; `from sharp import props_kalshi_ref` failed (caught, exit 0)
        import subprocess
        code = ("import runpy, sys, os; sys.argv = ['props_loop.py']; g = runpy.run_path(os.path.join('sharp', 'props_loop.py'), run_name='loaded');"
                "from sharp import props_kalshi_ref, prop_news_log; print('IMPORT_OK', g['ROOT'] in sys.path)")
        env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}; env['PYTHONPATH'] = os.path.join(ROOT, 'tools', 'fetch_health')
        boot = "import sys; sys.path[0] = %r; exec(%r)" % (os.path.join(ROOT, 'sharp'), code)      # sys.path[0] = the script's folder, as when the job runs it
        p = subprocess.run([sys.executable, '-c', boot], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
        self.assertIn('IMPORT_OK True', p.stdout, p.stderr[-600:])

    def test_after_push_runs_the_stamp_then_news_and_never_raises(self):
        seen = []; old = (KR.run, PL.run_news_log, dict(os.environ))
        try:
            KR.run = lambda budget_s=8, **k: seen.append(('kalshi', budget_s)) or 2
            PL.run_news_log = lambda budget_s=30: seen.append(('news', round(budget_s))) or 3
            os.environ.pop('PROP_KALSHI_REF_OFF', None); os.environ.pop('PROP_NEWS_OFF', None)
            self.assertEqual(PL.run_after_push(30), 5); self.assertEqual(seen, [('kalshi', 8), ('news', 30)])
            seen.clear(); os.environ['PROP_KALSHI_REF_OFF'] = '1'
            self.assertEqual(PL.run_after_push(30), 3); self.assertEqual(seen, [('news', 30)])
            os.environ.pop('PROP_KALSHI_REF_OFF')
            def boom(**k): raise RuntimeError('x')
            KR.run = boom; seen.clear()
            self.assertEqual(PL.run_after_push(30), 3)                                 # a crash in the stamp does not stop the news log
        finally:
            KR.run, PL.run_news_log = old[0], old[1]; os.environ.clear(); os.environ.update(old[2])

if __name__ == '__main__':
    unittest.main()

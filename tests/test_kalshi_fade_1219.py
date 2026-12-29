"""12/19 Kalshi fade PAPER lane (sharp/kalshi_fade.py, lane_tiers section 19, bet_log wiring).
Run: python3 -m unittest tests.test_kalshi_fade_1219"""
import os, sys, re, json, tempfile, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import kalshi_fade as KF
from sharp import lane_tiers as LT

NOW = dt.datetime(2026, 12, 19, 22, 0, tzinfo=dt.timezone.utc)
ISO = lambda t: t.strftime('%Y-%m-%dT%H:%M:%SZ')


def row(**k):
    b = dict(id='s:abc', src='system', cat='lean C', rule='r1', sport='nba', event_id='401', game='A @ B', start=ISO(NOW + dt.timedelta(hours=3)),
             market='ml', side='home', line=None, flagged=ISO(NOW - dt.timedelta(minutes=10)), price=0.55, won=None, ctx={'kalshi_move': 'against'})
    b.update(k); return b


def move(**k):
    m = dict(sport='nba', event_id='401', away='A', home='B', start=ISO(NOW + dt.timedelta(hours=3)), market='ml', side='away', line=None,
             ticker='KXNBAGAME-26DEC19AB-A', open=40.0, now=46.0, ask=47.0, move=6.0, now_ts=ISO(NOW - dt.timedelta(minutes=5)))
    m.update(k); return m


class Candidates(unittest.TestCase):
    def test_logs_the_side_kalshi_moved_toward_at_its_ask(self):
        out = KF.candidates([row()], [move()], NOW)
        self.assertEqual(len(out), 1); r = out[0]
        self.assertEqual((r['side'], r['market'], r['ask']), ('away', 'ml', 0.47))
        self.assertAlmostEqual(r['price'], round(0.47 + 0.07 * 0.47 * 0.53, 4))          # review fix: price includes the Kalshi taker fee
        self.assertEqual(r['logged'], ISO(NOW)); self.assertEqual(r['move'], 6.0); self.assertEqual(r['opp_id'], 's:abc')
        self.assertEqual(r['key'], 'kfd:401:ml:away'); self.assertTrue(r['paper']); self.assertEqual(r['quote_age_min'], 5.0)
        b = KF.bet_rows([r])[0]
        self.assertEqual((b['id'], b['src'], b['cat'], b['rule'], b['venue'], b['price']), ('kfd:401:ml:away', 'paper', 'paper P', 'kalshi_fade', 'Kalshi', r['price']))
        self.assertTrue(b['paper_only']); self.assertIsNone(b['won']); self.assertEqual(b['fade_of'], 's:abc'); self.assertEqual(b['flagged'], ISO(NOW))
        self.assertEqual(r['start'], ISO(NOW + dt.timedelta(hours=3)))
        self.assertEqual(KF.candidates([row(start='2026-12-20T01:00Z')], [move()], NOW)[0]['start'], '2026-12-20T01:00:00Z')

    def test_dedupe_one_row_per_game_market_side(self):
        rows = [row(id='s:1'), row(id='h:2', src='sharp', cat='sharp A', flagged=ISO(NOW - dt.timedelta(minutes=20)))]
        out = KF.candidates(rows, [move()], NOW)
        self.assertEqual(len(out), 1); self.assertEqual(out[0]['opp_id'], 'h:2')            # the first flag wins
        self.assertEqual(KF.candidates(rows, [move()], NOW, logged={'kfd:401:ml:away'}), [])  # already held

    def test_no_row_when_not_against_or_prop_or_late_or_started(self):
        self.assertEqual(KF.candidates([row(ctx={'kalshi_move': 'with'})], [move()], NOW), [])
        self.assertEqual(KF.candidates([row(ctx=None)], [move()], NOW), [])
        self.assertEqual(KF.candidates([row(id='pr:x|player_points|P|20.5', market='prop_points', side='over')], [move()], NOW), [])
        self.assertEqual(KF.candidates([row(flagged=ISO(NOW - dt.timedelta(minutes=61)))], [move()], NOW), [])   # past the ctx snap window
        self.assertEqual(KF.candidates([row(start=ISO(NOW - dt.timedelta(minutes=1)))], [move()], NOW), [])
        self.assertEqual(KF.candidates([row()], [move(event_id='999')], NOW), [])                                 # no live move to price it

    def test_no_row_on_stale_or_silly_price(self):
        self.assertEqual(KF.candidates([row()], [move(now_ts=ISO(NOW - dt.timedelta(minutes=21)))], NOW), [])   # review fix: 20 min cap
        self.assertEqual(len(KF.candidates([row()], [move(now_ts=ISO(NOW - dt.timedelta(minutes=19)))], NOW)), 1)
        self.assertEqual(KF.candidates([row()], [move(ask=99.0)], NOW), [])
        self.assertEqual(KF.candidates([row()], [move(ask=None)], NOW), [])

    def test_move_on_our_side_is_not_faded(self):
        self.assertEqual(KF.candidates([row()], [move(side='home')], NOW), [])

    def test_spread_move_wins_like_bet_log_ctx(self):
        """bet_log.ctx(): for ml/spread rows the LAST market in ['ml', 'spread'] with a move sets kalshi_move."""
        mv = [move(market='ml', side='home'), move(market='spread', side='away', line=3.5, ask=52.0, ticker='KXNBASPREAD-26DEC19AB-B3')]
        out = KF.candidates([row()], mv, NOW)
        self.assertEqual(len(out), 1); self.assertEqual((out[0]['market'], out[0]['side'], out[0]['line'], out[0]['ask']), ('spread', 'away', 3.5, 0.52))

    def test_totals_only_against_total_moves(self):
        r = row(market='1h_total', side='under')
        self.assertEqual(KF.candidates([r], [move(market='ml', side='away')], NOW), [])
        out = KF.candidates([r], [move(market='total', side='over', line=221.5)], NOW)
        self.assertEqual((out[0]['market'], out[0]['side'], KF.bet_rows(out)[0]['bet'][:10]), ('total', 'over', 'Over 221.5'))

    def test_team_totals_and_third_periods_never_fade(self):
        """review fix: ctx() reads every tt_* / 3p_ row as 'against' a moneyline/spread move (false flag); the lane skips them."""
        for mk, sd in (('tt_home', 'over'), ('tt_away', 'under'), ('3p_total', 'over')):
            self.assertEqual(KF.candidates([row(market=mk, side=sd)], [move(), move(market='total', side='under', line=6.5)], NOW), [], mk)
        self.assertEqual(KF.families('1q_total'), ['total']); self.assertEqual(KF.families('1p_spread'), ['ml', 'spread'])

    def test_fade_rows_never_fade_themselves(self):
        own = row(id='kfd:401:ml:home', src='paper', cat='paper P', rule='kalshi_fade')
        self.assertEqual(KF.candidates([own], [move()], NOW), [])


class Log(unittest.TestCase):
    def test_append_once_and_read_back_first_per_key(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'state', 'k.jsonl')
            n1 = KF.log_new([row()], [move()], NOW, p); n2 = KF.log_new([row()], [move()], NOW, p)
            self.assertEqual(len(n1), 1); self.assertEqual(n2, [])
            with open(p, 'a') as f: f.write(json.dumps(dict(n1[0], price=0.9)) + '\n' + 'not json\n')   # a rebase duplicate + junk
            L = KF.load(p); self.assertEqual(len(L), 1); self.assertEqual(L[0]['price'], n1[0]['price'])

    def test_write_off_switch(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'k.jsonl'); os.environ['KALSHI_FADE_WRITE'] = '0'
            try: n = KF.log_new([row()], [move()], NOW, p)
            finally: os.environ.pop('KALSHI_FADE_WRITE', None)
            self.assertEqual(len(n), 1); self.assertFalse(os.path.exists(p))

    def test_bet_rows_drop_bad_entries(self):
        good = KF.candidates([row()], [move()], NOW)[0]
        self.assertEqual(len(KF.bet_rows([good, dict(good, market='tt_home'), dict(good, side='over'), dict(good, price=None), dict(good, key=None)])), 1)

    def test_never_raises(self):
        self.assertEqual(KF.log_new([row()], [move()], NOW, '/dev/null/x/y.jsonl'), [])


class PaperOnly(unittest.TestCase):
    def test_never_live_never_in_record_never_tracked(self):
        self.assertNotIn('kalshi_fade', LT.LIVE_LANES)
        self.assertEqual(LT.lane_status('kalshi_fade'), 'paper')
        self.assertFalse(LT.is_tracked('kalshi_fade')); self.assertFalse(LT.counts_in_record('kalshi_fade'))
        r = KF.bet_rows(KF.candidates([row()], [move()], NOW))[0]
        self.assertEqual(LT.lane_of(r), 'kalshi_fade')
        ok, why = LT.in_record(r); self.assertFalse(ok); self.assertIn('Kalshi fade', why)

    def test_module_has_no_network_order_or_alert_code(self):
        src = open(os.path.join(ROOT, 'sharp', 'kalshi_fade.py')).read()
        code = re.sub(r'"""[\s\S]*?"""', '', src)
        for bad in ('urllib', 'requests', 'subprocess', 'socket', 'http', 'https', 'ntfy', 'telegram', 'action', 'place', 'order', 'system', 'popen', 'exec'):
            self.assertIsNone(re.search(r'\b' + bad + r'\b', code.lower()), bad)
        self.assertEqual(re.findall(r'^\s*(?:import|from)\s+(.+)$', code, re.M), ['os, re, json, datetime as dt', 'sharp import constants as C'])
        self.assertEqual(re.findall(r"open\(([^)]*)\)", code), ['path', "path, 'a'"])     # reads / appends its own log only

    def test_bet_log_sizes_lane_at_zero(self):
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn("if b.get('rule') == KF.LANE: b['size'] = 0.0", src)
        from sharp.bet_log import units
        self.assertEqual(units(0.47, 1, 0.0), 0.0); self.assertEqual(abs(units(0.6, 0, 0.0)), 0.0)


if __name__ == '__main__':
    unittest.main()

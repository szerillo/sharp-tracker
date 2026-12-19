"""12/19 Kalshi fade PAPER lane (sharp/kalshi_fade.py, lane_tiers section 19, bet_log wiring).
Run: python3 -m unittest tests.test_kalshi_fade_1219"""
import os, sys, re, unittest, datetime as dt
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
        self.assertEqual((r['side'], r['market'], r['price'], r['venue']), ('away', 'ml', 0.47, 'Kalshi'))
        self.assertEqual((r['src'], r['cat'], r['rule']), ('paper', 'paper P', 'kalshi_fade'))
        self.assertTrue(r['paper_only']); self.assertIsNone(r['won'])
        self.assertEqual(r['flagged'], ISO(NOW)); self.assertEqual(r['fade_move'], 6.0); self.assertEqual(r['fade_of'], 's:abc')
        self.assertEqual(r['id'], 'kfd:401:ml:away')
        self.assertEqual(r['start'], ISO(NOW + dt.timedelta(hours=3)))
        self.assertEqual(KF.candidates([row(start='2026-12-20T01:00Z')], [move()], NOW)[0]['start'], '2026-12-20T01:00:00Z')

    def test_dedupe_one_row_per_game_market_side(self):
        rows = [row(id='s:1'), row(id='h:2', src='sharp', cat='sharp A', flagged=ISO(NOW - dt.timedelta(minutes=20)))]
        out = KF.candidates(rows, [move()], NOW)
        self.assertEqual(len(out), 1); self.assertEqual(out[0]['fade_of'], 'h:2')            # the first flag wins
        self.assertEqual(KF.candidates(rows, [move()], NOW, logged={'kfd:401:ml:away'}), [])  # already held

    def test_no_row_when_not_against_or_prop_or_late_or_started(self):
        self.assertEqual(KF.candidates([row(ctx={'kalshi_move': 'with'})], [move()], NOW), [])
        self.assertEqual(KF.candidates([row(ctx=None)], [move()], NOW), [])
        self.assertEqual(KF.candidates([row(id='pr:x|player_points|P|20.5', market='prop_points', side='over')], [move()], NOW), [])
        self.assertEqual(KF.candidates([row(flagged=ISO(NOW - dt.timedelta(minutes=61)))], [move()], NOW), [])   # past the ctx snap window
        self.assertEqual(KF.candidates([row(start=ISO(NOW - dt.timedelta(minutes=1)))], [move()], NOW), [])
        self.assertEqual(KF.candidates([row()], [move(event_id='999')], NOW), [])                                 # no live move to price it

    def test_no_row_on_stale_or_silly_price(self):
        self.assertEqual(KF.candidates([row()], [move(now_ts=ISO(NOW - dt.timedelta(hours=2, minutes=1)))], NOW), [])
        self.assertEqual(KF.candidates([row()], [move(ask=99.0)], NOW), [])
        self.assertEqual(KF.candidates([row()], [move(ask=None)], NOW), [])

    def test_move_on_our_side_is_not_faded(self):
        self.assertEqual(KF.candidates([row()], [move(side='home')], NOW), [])

    def test_spread_move_wins_like_bet_log_ctx(self):
        """bet_log.ctx(): for ml/spread rows the LAST market in ['ml', 'spread'] with a move sets kalshi_move."""
        mv = [move(market='ml', side='home'), move(market='spread', side='away', line=3.5, ask=52.0, ticker='KXNBASPREAD-26DEC19AB-B3')]
        out = KF.candidates([row()], mv, NOW)
        self.assertEqual(len(out), 1); self.assertEqual((out[0]['market'], out[0]['side'], out[0]['line'], out[0]['price']), ('spread', 'away', 3.5, 0.52))

    def test_totals_only_against_total_moves(self):
        r = row(market='1h_total', side='under')
        self.assertEqual(KF.candidates([r], [move(market='ml', side='away')], NOW), [])
        out = KF.candidates([r], [move(market='total', side='over', line=221.5)], NOW)
        self.assertEqual((out[0]['market'], out[0]['side'], out[0]['bet'][:10]), ('total', 'over', 'Over 221.5'))

    def test_fade_rows_never_fade_themselves(self):
        own = row(id='kfd:401:ml:home', src='paper', cat='paper P', rule='kalshi_fade')
        self.assertEqual(KF.candidates([own], [move()], NOW), [])


class CarryForward(unittest.TestCase):
    def test_from_old_keeps_only_lane_rows_and_forces_paper(self):
        r = KF.candidates([row()], [move()], NOW)[0]
        old = [dict(r, won=1, cat='system A', src='system', units=5.0, size=1.0, in_record=True), row(), dict(r, id='x:1')]
        out = KF.from_old(old)
        self.assertEqual(len(out), 1); o = out[0]
        self.assertEqual((o['src'], o['cat'], o['rule'], o['venue'], o['won']), ('paper', 'paper P', 'kalshi_fade', 'Kalshi', 1))
        for k in ('units', 'size', 'in_record'): self.assertNotIn(k, o)
        self.assertIsNone(KF.from_old([dict(r, won='?')])[0]['won'])


class PaperOnly(unittest.TestCase):
    def test_never_live_never_in_record_never_tracked(self):
        self.assertNotIn('kalshi_fade', LT.LIVE_LANES)
        self.assertEqual(LT.lane_status('kalshi_fade'), 'paper')
        self.assertFalse(LT.is_tracked('kalshi_fade')); self.assertFalse(LT.counts_in_record('kalshi_fade'))
        r = KF.candidates([row()], [move()], NOW)[0]
        self.assertEqual(LT.lane_of(r), 'kalshi_fade')
        ok, why = LT.in_record(r); self.assertFalse(ok); self.assertIn('Kalshi fade', why)

    def test_module_has_no_network_order_or_alert_code(self):
        src = open(os.path.join(ROOT, 'sharp', 'kalshi_fade.py')).read()
        code = re.sub(r'"""[\s\S]*?"""', '', src)
        for bad in ('urllib', 'requests', 'subprocess', 'socket', 'http', 'https', 'ntfy', 'telegram', 'action', 'place', 'order', 'os'):
            self.assertIsNone(re.search(r'\b' + bad + r'\b', code.lower()), bad)
        self.assertNotIn('open(', code)                                   # writes nothing: no file I/O at all
        self.assertEqual(re.findall(r'^\s*(?:import|from)\s+(\S+)', code, re.M), ['datetime'])

    def test_bet_log_sizes_lane_at_zero(self):
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn("if b.get('rule') == KF.LANE: b['size'] = 0.0", src)
        from sharp.bet_log import units
        self.assertEqual(units(0.47, 1, 0.0), 0.0); self.assertEqual(abs(units(0.6, 0, 0.0)), 0.0)


if __name__ == '__main__':
    unittest.main()

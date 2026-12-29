#!/usr/bin/env python3
"""12/29: the small NBA test lanes (sharp/probe_lanes.py). Pure checks: what the other side is, the price and the price limit,
one frozen row per game + market, the Kalshi-follow lane staying paper, and nothing private on a row.
Run: python3 tests/test_probe_lanes.py"""
import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')))
from sharp import probe_lanes as PB, private_guard as PV, kalshi_fade as KF, lane_tiers as LT

NOW = dt.datetime(2026, 12, 29, 23, 30, tzinfo=dt.timezone.utc)


def mom(market='spread', side='home', line=-6.5, price=0.5175, venue='Novig', flagged='2026-12-29T23:20:00Z', ev='401', **k):
    return dict(id=f's:{ev}{market}', src='system', cat='paper P', rule='nba_momentum', sport='nba', event_id=ev, game='MIN @ DEN',
                start='2026-12-30T00:30:00Z', market=market, side=side, line=line, flagged=flagged, venue=venue, price=price, won=None, **k)


def move(market='total', side='over', line=228.5, ask=57.0, start='2026-12-30T00:30Z', now_ts='2026-12-29T23:25:00Z', ev='401'):
    return dict(sport='nba', event_id=ev, away='MIN', home='DEN', start=start, market=market, side=side, line=line, ticker='KXNBA-T',
                open=50.0, now=56.5, ask=ask, move=6.5, now_ts=now_ts)


def watch(market='total', side='over', flagged='2026-12-29T23:10:00Z', ev='401'):
    return dict(id=f'w:{ev}|{market}|kmove', src='watch', cat='watch', rule='Kalshi move', sport='nba', event_id=ev, market=market, side=side, flagged=flagged)


class OtherSide(unittest.TestCase):
    def test_each_market(self):
        self.assertEqual(PB.other_side('ml', 'home', None), ('away', None))
        self.assertEqual(PB.other_side('spread', 'home', -6.5), ('away', 6.5))
        self.assertEqual(PB.other_side('spread', 'away', 3), ('home', -3))
        self.assertEqual(PB.other_side('total', 'over', 228.5), ('under', 228.5))
        self.assertIsNone(PB.other_side('spread', 'home', None))
        self.assertIsNone(PB.other_side('1h_total', 'over', 110.5))
        self.assertIsNone(PB.other_side('total', 'home', 228.5))


class Fade(unittest.TestCase):
    def test_price_and_limit(self):
        e = PB.fade_candidates([mom()], NOW)
        self.assertEqual(len(e), 1); e = e[0]
        self.assertEqual((e['key'], e['side'], e['line'], e['venue']), ('pbf:401:spread', 'away', 6.5, 'Novig'))
        self.assertAlmostEqual(e['ref_price'], 1 - 0.5175 + 0.01, places=4)
        self.assertAlmostEqual(e['cap_raw'], e['ref_price'] + 0.03, places=4)
        self.assertGreater(e['price'], e['ref_price'])            # the fee is in the row price
        self.assertLess(e['price'], e['ref_price'] + 0.025)

    def test_one_per_game_and_market_first_kept(self):
        rows = [mom(), mom(flagged='2026-12-29T23:25:00Z', price=0.60), mom(market='ml', line=None, price=0.70, venue='Kalshi')]
        e = PB.fade_candidates(rows, NOW)
        self.assertEqual(sorted(x['key'] for x in e), ['pbf:401:ml', 'pbf:401:spread'])
        self.assertEqual([x['of_price'] for x in e if x['market'] == 'spread'], [0.5175])
        self.assertEqual(PB.fade_candidates(rows, NOW, {'pbf:401:spread', 'pbf:401:ml'}), [])

    def test_skips(self):
        for bad in (mom(flagged='2026-12-29T22:00:00Z'), mom(won=1) if False else dict(mom(), won=1), dict(mom(), start='2026-12-29T23:00:00Z'),
                    mom(venue='FD'), mom(market='total', side='home'), dict(mom(), sport='nhl'), dict(mom(), rule='nba_bigfav_over'),
                    dict(mom(), excluded='x'), mom(price=0.995)):
            self.assertEqual(PB.fade_candidates([bad], NOW), [], bad)


class Follow(unittest.TestCase):
    def test_late_is_the_rule_and_none_logs_nothing(self):
        self.assertEqual(PB.KMOVE_ENTRY, 'late'); self.assertEqual(len(PB.kmove_candidates([], [move()], NOW)), 1)
        k, PB.KMOVE_ENTRY = PB.KMOVE_ENTRY, None
        try: self.assertEqual(PB.kmove_candidates([watch()], [move()], NOW), [])
        finally: PB.KMOVE_ENTRY = k

    def test_first(self):
        e = PB.kmove_candidates([watch()], [move()], NOW, entry='first')
        self.assertEqual(len(e), 1); e = e[0]
        self.assertEqual((e['key'], e['side'], e['line'], e['ref_price']), ('pbk:401:total', 'over', 228.5, 0.57))
        self.assertEqual(e['cap_fee_incl'], e['price']); self.assertGreater(e['price'], 0.57)
        self.assertEqual(PB.kmove_candidates([watch(flagged='2026-12-29T20:00:00Z')], [move()], NOW, entry='first'), [])     # first seen hours ago
        self.assertEqual(PB.kmove_candidates([watch(side='under')], [move()], NOW, entry='first'), [])                      # the move flipped
        self.assertEqual(PB.kmove_candidates([watch()], [move(now_ts='2026-12-29T22:30:00Z')], NOW, entry='first'), [])     # old quote

    def test_late(self):
        self.assertEqual(len(PB.kmove_candidates([], [move()], NOW, entry='late')), 1)                                      # 60 minutes out
        self.assertEqual(PB.kmove_candidates([], [move(start='2026-12-30T03:00Z')], NOW, entry='late'), [])                 # 3.5 hours out
        self.assertEqual(PB.kmove_candidates([], [move(start='2026-12-29T23:40Z')], NOW, entry='late'), [])                 # 10 minutes out
        self.assertEqual(PB.kmove_candidates([], [move()], NOW, {'pbk:401:total'}, entry='late'), [])


class Board(unittest.TestCase):
    def rows(self):
        return PB.bet_rows(PB.fade_candidates([mom()], NOW) + PB.kmove_candidates([watch()], [move()], NOW, entry='late'))

    def test_rows_are_paper_with_their_own_call(self):
        R = self.rows()
        self.assertEqual([(r['cat'], r['src'], r['won']) for r in R], [('paper P', 'paper', None)] * 2)
        for r in R: r['board_status'], r['board_why'] = 'paper', 'paper or watch only: not a bet'
        other = dict(id='s:x', cat='paper P', rule='nba_momentum', board_status='paper'); dropped = dict(R[0], id='pbf:9:ml', board_status='dropped')
        self.assertEqual(PB.stamp_status(R + [other, dropped]), 1)
        self.assertEqual([(r['rule'], r['board_status'], r['probe']) for r in R], [(PB.FADE, 'probe', True), (PB.KMOVE, 'paper', False)]); self.assertEqual(other['board_status'], 'paper'); self.assertEqual(dropped['board_status'], 'dropped')

    def test_nothing_private_on_a_row(self):
        R = self.rows()
        PV.check_board(dict(rows=R))
        for r in R:
            self.assertFalse(set(r) & set(PV.ROW_KEYS)); self.assertNotIn('we hold', json.dumps(r)); self.assertNotIn('$', json.dumps(r))
        self.assertNotIn('$', json.dumps(PB.summary(R, lambda p, w, s: 0.0))); self.assertNotIn('$', json.dumps(LT.PROBE_LANES_1229))

    def test_log_is_frozen_and_never_starts_a_kalshi_fade(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'probe_lanes.jsonl')
            a = PB.log_new([mom()], [], NOW, p); b = PB.log_new([mom(price=0.70)], [], NOW + dt.timedelta(minutes=5), p)
            self.assertEqual((len(a), b), (1, [])); self.assertEqual(PB.load(p)[0]['of_price'], 0.5175)
            os.environ['PROBE_LANES_WRITE'] = '0'
            try: c = PB.log_new([mom(ev='402')], [], NOW, p)
            finally: del os.environ['PROBE_LANES_WRITE']
            self.assertEqual(len(c), 1); self.assertEqual(len(PB.load(p)), 1)
        r = dict(self.rows()[0], ctx=dict(kalshi_move='against'), flagged='2026-12-29T23:25:00Z')
        self.assertEqual(KF.candidates([r], [move(market='spread', side='home', line=-6.5)], NOW), [])

    def test_record_counts_only_the_lane_rows(self):
        R = self.rows(); R[0]['won'] = 1; R[1]['won'] = 0
        S = PB.summary(R + [dict(id='s:x', rule='nba_momentum', won=1, price=0.5)], lambda p, w, s: round(s * (1 - p) / p if w else -s, 3))
        self.assertEqual((S[PB.FADE]['n'], S[PB.FADE]['w'], S[PB.KMOVE]['l']), (1, 1, 1)); self.assertGreater(S[PB.FADE]['units_1u'], 0); self.assertEqual(S[PB.KMOVE]['units_1u'], -1.0)


if __name__ == '__main__':
    unittest.main()

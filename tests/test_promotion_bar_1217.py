"""12/17 (Sean, research/process/ASSISTS_PASSTD_DIVE_2026-12-17.md): prop-lane closing value counts only moved Pinnacle closes, and the
nhl_assists_gap promotion bar (150+ new one-look rows ROI > 0, wins above the power fair, moved-close CLV > 0). No tier may change.
Run: python3 -m unittest tests.test_promotion_bar_1217"""
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import promotion_bar as PB, props_paper_lanes as PPL, lane_tiers as LT


def row(fair=0.30, close_fair=None, price=3.6, won=None, flagged='2026-12-19T00:00:00Z', start='2026-12-19T01:00:00Z', fp=0.28,
        line=0.5, close_line=None, lane='nhl_assists_gap'):
    r = dict(lane=lane, fair=fair, price=price, flagged=flagged, start=start, fair_power=fp, line=line, key=f'{flagged}{fair}{close_fair}{won}')
    if close_fair is not None:
        r['close_fair'] = close_fair; r['clv'] = round(100 * (close_fair - 1 / price), 2); r['beat_fair'] = round(100 * (close_fair - fair), 2)
    if close_line is not None: r['close_line'] = close_line
    if won is not None:
        r['won'] = won; r['units'] = round(0.25 * ((price - 1) if won == 1 else -1 if won == 0 else 0), 3)
    return r


class Moved(unittest.TestCase):
    def test_unchanged_close_is_not_counted(self):
        rows = [row(close_fair=0.30) for _ in range(40)]           # +2.2 pts "closing value" each, Pinnacle never moved
        cv = PB.closing_value(rows)
        self.assertEqual((cv['n'], cv['flat_n'], cv['moved_n']), (40, 40, 0))
        self.assertIsNone(cv['clv_moved']); self.assertFalse(cv['ok'])

    def test_moved_rows_decide(self):
        rows = [row(close_fair=0.30) for _ in range(30)] + [row(close_fair=0.25) for _ in range(15)]   # moved against us past the edge
        cv = PB.closing_value(rows)
        self.assertEqual(cv['moved_n'], 15); self.assertLess(cv['clv_moved'], 0); self.assertFalse(cv['ok'])
        rows += [row(close_fair=0.33) for _ in range(30)]
        cv = PB.closing_value(rows)
        self.assertEqual(cv['moved_n'], 45); self.assertGreater(cv['clv_moved'], 0); self.assertTrue(cv['ok'])

    def test_too_few_moved(self):
        cv = PB.closing_value([row(close_fair=0.33) for _ in range(PB.MIN_MOVED - 1)])
        self.assertFalse(cv['ok']); self.assertIn('too few moved', cv['why'])

    def test_line_move_counts_as_moved(self):
        self.assertTrue(PB.moved(row(close_fair=0.30, close_line=1.5)))
        self.assertFalse(PB.moved(row(close_fair=0.30, close_line=0.5)))
        self.assertIsNone(PB.moved(row()))

    def test_one_tick_is_a_move(self):
        self.assertTrue(PB.moved(row(fair=0.4093, close_fair=0.4094)))
        self.assertIsNone(PB.moved(dict(close_fair=0.3)))

    def test_record_survives_a_broken_bar(self):
        old = PB.BARS[PB.ASSISTS_LANE]
        PB.BARS[PB.ASSISTS_LANE] = lambda rows: 1 / 0
        try: rec = PPL.record([row(close_fair=0.30, won=1)])['nhl_assists_gap']
        finally: PB.BARS[PB.ASSISTS_LANE] = old
        self.assertIn('bar_error', rec); self.assertEqual(rec['won'], 1)

    def test_record_carries_moved_fields(self):
        rows = [row(close_fair=0.30, won=1), row(close_fair=0.32, won=0)]
        rec = PPL.record(rows)['nhl_assists_gap']
        self.assertEqual((rec['clv_n'], rec['clv_flat_n'], rec['clv_moved_n']), (2, 1, 1))
        self.assertIn('bar', rec); self.assertFalse(rec['bar']['promote'])
        self.assertNotIn('bar', PPL.record(rows)['nfl_pass_td_gap'])


class AssistsBar(unittest.TestCase):
    def batch(self, n, won_every, fp=0.28, close_fair=0.32, **k):
        return [row(won=1 if i % won_every == 0 else 0, fp=fp, close_fair=close_fair, **k) for i in range(n)]

    def test_passes_when_all_three_hold(self):
        rows = self.batch(150, 3)                                  # 50 wins at +260: ROI > 0; 50 > 150 x 0.28 = 42; moved CLV > 0
        res = PB.nhl_assists_bar(rows)
        self.assertTrue(res['a']['ok']); self.assertTrue(res['b']['ok']); self.assertTrue(res['c']['ok']); self.assertTrue(res['promote'])

    def test_149_rows_not_enough(self):
        self.assertFalse(PB.nhl_assists_bar(self.batch(149, 3))['a']['ok'])

    def test_old_rows_do_not_count(self):
        rows = self.batch(150, 3, flagged='2026-12-17T23:00:00Z', start='2026-12-18T00:00:00Z')   # 6 PM ET 12/17: before the bar
        res = PB.nhl_assists_bar(rows)
        self.assertEqual(res['a']['n'], 0); self.assertFalse(res['promote'])

    def test_cutoff_parsed_not_string(self):
        rows = self.batch(150, 3, flagged='2026-12-18T05:00:00+00:00', start='2026-12-18T06:00:00+00:00')
        self.assertEqual(PB.nhl_assists_bar(rows)['a']['n'], 150)
        rows = self.batch(150, 3, flagged='2026-12-18T04:59:59.5Z', start='2026-12-18T06:00:00Z')
        self.assertEqual(PB.nhl_assists_bar(rows)['a']['n'], 0)

    def test_pushes_and_voids(self):
        rows = self.batch(150, 3) + [row(won=0.5, close_fair=0.32) for _ in range(5)] + [dict(row(close_fair=0.32), won='void', units=0.0)]
        res = PB.nhl_assists_bar(rows)
        self.assertEqual(res['a']['n'], 155); self.assertEqual(res['b']['n'], 150); self.assertTrue(res['promote'])

    def test_later_looks_do_not_count(self):
        rows = self.batch(150, 3, flagged='2026-12-19T00:30:00Z')                                  # 30 min before the start
        res = PB.nhl_assists_bar(rows)
        self.assertEqual(res['a']['n'], 0); self.assertEqual(res['later_look_rows'], 150); self.assertFalse(res['promote'])

    def test_power_fair_must_be_beaten(self):
        res = PB.nhl_assists_bar(self.batch(150, 3, fp=0.34))     # 50 wins vs 51 expected on the power fair
        self.assertTrue(res['a']['ok']); self.assertFalse(res['b']['ok']); self.assertFalse(res['promote'])

    def test_unmoved_close_fails_c(self):
        res = PB.nhl_assists_bar(self.batch(150, 3, close_fair=0.30))
        self.assertTrue(res['a']['ok']); self.assertTrue(res['b']['ok']); self.assertFalse(res['c']['ok']); self.assertFalse(res['promote'])

    def test_no_tier_change(self):
        # 12/17 later (Sean): re-promoted by lane_tiers.RELIVE_1217 (not by the bar); the bar itself still changes nothing
        self.assertIn('nhl_assists_gap', LT.LIVE_LANES); self.assertIn('nhl_assists_gap', LT.RELIVE_1217); self.assertIn('nhl_assists_gap', LT.MOVED_TO_PAPER_1217)


class CloseArchive(unittest.TestCase):
    """The true-close check needs Pinnacle's main-market assists / passing TDs at the close. The daily props archive's t15 pull (T-10,
    data/oddsapi/derivs/<sport>_props.jsonl.gz) already carries them; pin them so nobody drops them from the market or book lists."""
    def test_t10_pull_keeps_pinnacle_assists_and_pass_tds(self):
        import importlib.util
        argv = sys.argv; sys.argv = ['oddsapi_derivs.py']
        try:
            spec = importlib.util.spec_from_file_location('oddsapi_derivs_pb', os.path.join(ROOT, 'loggers', 'oddsapi_derivs.py'))
            m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        finally: sys.argv = argv
        self.assertIn('pinnacle', m.BOOKS.split(','))
        self.assertIn('player_assists', m.PROPS['nhl'].split(','))
        self.assertIn('player_pass_tds', m.PROPS['nfl'].split(','))
        with open(os.path.join(ROOT, '.github', 'workflows', 'props_archive.yml')) as f: wf = f.read()
        self.assertIn('pull t15 ||', wf)          # the t15 pass (all PROPS markets, no --markets filter) runs first every morning


if __name__ == '__main__':
    unittest.main()

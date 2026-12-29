"""12/9 23:40 ET (Sean): live props at 0.5u, records at 1u flat, hard cap on the props sizer. Run: python3 -m unittest tests.test_sizing_1210"""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT


def prop(**k):
    b = dict(id='pr:abc|player_total_saves|Y|27.5', src='props', rule='nhl_prop_under_gap', cat='lean C', sport='nhl', flagged='2026-12-11T00:00:00Z',
             start='2026-12-11T00:30:00Z'); b.update(k); return b


class Sizing(unittest.TestCase):
    def test_live_props_half_unit_from_the_switch(self):
        self.assertEqual(LT.size(LT.apply(prop()), 0.25), 0.5)
        self.assertEqual(LT.size(LT.apply(prop(id='pl:e|player_points|X|25.5|under', rule='nba_points_under_gap', sport='nba')), 0.25), 0.25)   # 12/10: paper lane, not live

    def test_earlier_paper_and_non_props_rows_unchanged(self):
        self.assertEqual(LT.size(LT.apply(prop(flagged='2026-12-09T00:00:00Z')), 0.25), 0.25)
        self.assertEqual(LT.size(LT.apply(prop(cat='paper P')), 0.0), 0.0)
        self.assertEqual(LT.size(prop(src='system', rule='wind1014', cat='system A'), 0.25), 0.25)
        self.assertEqual(LT.size(prop(rule='nfl_prop_under_gap', id='pr:x|player_rush_yds|Y|40.5', sport='nfl'), 0.25), 0.25)   # not a live lane

    def test_records_at_one_unit_flat(self):
        from sharp import bet_log as BL
        self.assertEqual(BL.units(0.6, 1, 1.0), 1.0); self.assertEqual(BL.units(0.6, 0, 1.0), -1.5); self.assertEqual(BL.units(0.4, 1, 1.0), 1.5)
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn("b['units_1u'] = units(b.get('price'), b.get('won'), 1.0) if b.get('units') is not None else None", src)
        page = open(os.path.join(ROOT, 'index.html')).read()
        self.assertIn('b.units_1u != null ? b.units_1u', page); self.assertIn('blRisk1(b)', page)

    def test_sizer_hard_cap(self):
        src = open(os.path.join(ROOT, 'sharp', 'research', 'props_sizing.py')).read()   # read, not imported (numpy-free)
        self.assertIn('FLAT_CAP_U = 0.5', src)
        self.assertIn("min(FLAT_CAP_U, r05(k * kelly_u.get(s, 0.0)))", src)


if __name__ == '__main__':
    unittest.main()

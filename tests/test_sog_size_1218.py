"""12/18 (Sean: "SOG 0.25u"; memory [sog size]): NHL shots-on-goal unders size 0.25u for rows flagged from SOG_QUARTER_FROM.
Earlier rows keep 0.5u; other prop lanes unchanged; records stay 1u flat (size only)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import sharp.lane_tiers as LT


class SogSize(unittest.TestCase):
    def test_new_rows_quarter(self):
        self.assertEqual(LT.prop_size_u('nhl_sog_under_gap'), 0.25)
        self.assertEqual(LT.prop_size_u('nhl_sog_under_gap', '2026-12-18T23:00:00Z'), 0.25)

    def test_earlier_rows_keep_half(self):
        self.assertEqual(LT.prop_size_u('nhl_sog_under_gap', '2026-12-17T23:00:00Z'), 0.5)
        b = dict(src='props', rule='nhl_sog_under_gap', cat='props', start='2026-12-18T00:00:00Z', flagged='2026-12-17T23:00:00Z')
        self.assertEqual(LT.size(b, 1.0), 0.5)

    def test_size_on_new_row(self):
        b = dict(src='props', rule='nhl_sog_under_gap', cat='props', start='2026-12-19T00:00:00Z', flagged='2026-12-18T23:00:00Z')
        self.assertEqual(LT.size(b, 1.0), 0.25)

    def test_other_lanes_unchanged(self):
        self.assertNotIn('nhl_sog_under_gap', LT.LIVE_LANES)      # 12/19 (Sean): SOG unders moved to paper (tests/test_lanes_split_1219.py)
        for lane, want in (('nhl_saves_under_gap', 0.5), ('nba_threes_under_gap', 0.5), ('nba_threes_under_dog_b2b', 0.5),
                           ('nhl_assists_gap', 0.25), ('nba_reb_under_star_home_or_dog', 0.25)):
            self.assertEqual(LT.prop_size_u(lane), want, lane)
            self.assertEqual(LT.prop_size_u(lane, '2026-12-17T23:00:00Z'), want, lane)


if __name__ == '__main__':
    unittest.main()

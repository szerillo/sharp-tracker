"""12/20 ~2:30 AM ET (Sean, [records tennis nhl]): (1) every tennis lane counts in the record ONLY at ATP / WTA tour level, whole history;
Challenger / ITF / qualifying / exhibitions / team events / unknown are out (kept on paper, reason 'not ATP/WTA tour'). (2) NHL sharp lanes
(and every other sport's sharp lanes that are not live) are TRACKED: counted, size 0, never bet. Soccer A/B and NBA B stay live."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sharp import lane_tiers as LT

OLD = '2026-11-03T12:00:00Z'      # before TENNIS_RESUME_FROM: the old rule left this history alone
NEW = '2026-12-15T12:00:00Z'


def t(**k):
    return dict(dict(id='t:1', src='tennis', cat='tennis', rule='tennis_fs_fav', sport='tennis', event_id='1', start=OLD, won=1, price=0.6), **k)


def stamp(b, ev=None, lv=None):
    LT.apply(b, ev or {}, lv or {}); LT.stamp_record(b); return b


NAMED = {'1': dict(source='espn', tour='atp', tournament='Rolex Paris Masters')}


class TennisTourOnly(unittest.TestCase):
    def test_atp_and_wta_tour_in(self):
        for lv in ('ATP main', 'WTA main'):
            for start in (OLD, NEW):
                b = stamp(t(start=start), NAMED, dict(kalshi={'1': lv}))
                self.assertTrue(b['in_record'], (lv, start, b.get('record_why')))

    def test_lower_levels_out_whole_history(self):
        for lv in ('Challenger', 'ITF', 'Qualifying', 'Team event', 'Exhibition', 'Unknown'):
            for rule in ('tennis_fs_fav', 'tennis_serve_fav'):
                for start in (OLD, NEW):
                    b = stamp(t(rule=rule, start=start, id=f'x{lv}{rule}{start}'), {}, dict(kalshi={'1': lv}))
                    self.assertFalse(b['in_record'], (lv, rule, start))
                    self.assertEqual(b['cat'], 'paper P'); self.assertEqual(b['lane_tier'], 'paper')
                    self.assertIn('not ATP/WTA tour', b['lane_why'])

    def test_unverified_main_history_out(self):
        # an old Kalshi 'ATP main' row with no tournament name anywhere (the 12/9 Kouame - Basile row): Unknown, out of the record
        b = stamp(t(start='2026-12-09T10:00:00Z'), {}, dict(kalshi={'1': 'ATP main'}))
        self.assertEqual(b['tour_level'], 'Unknown'); self.assertFalse(b['in_record'])
        self.assertIn('not ATP/WTA tour', b['record_why'])

    def test_research_tournament_name_verifies_history(self):
        b = stamp(t(id='t:187529'), {}, dict(kalshi={}, hist={'t:187529': 'ATP main'}, hist_tn={'t:187529': '2026 ATP World Tour Finals Men Singles Final'}))
        self.assertEqual(b['tour_level'], 'ATP main'); self.assertTrue(b['in_record'])

    def test_challenger_named_in_tournament_beats_main_series(self):
        b = stamp(t(), {'1': dict(source='espn', tour='atp', tournament='ATP Challenger Lima')}, dict(kalshi={'1': 'ATP main'}))
        self.assertEqual(b['tour_level'], 'Challenger'); self.assertFalse(b['in_record'])

    def test_sharp_tennis_rows_follow_the_level_too(self):
        s = dict(src='sharp', cat='sharp B', sport='tennis', event_id='1', start=NEW, id='p:t1', size=0.0)
        self.assertEqual(LT.lane_status('sharp B tennis'), 'tracked')
        out = stamp(dict(s), {}, dict(kalshi={'1': 'Challenger'}))
        self.assertFalse(out['in_record']); self.assertEqual(out['lane_tier'], 'tracked'); self.assertEqual(out['cat'], 'sharp B')
        ok = stamp(dict(s), NAMED, dict(kalshi={'1': 'ATP main'}))
        self.assertTrue(ok['in_record'])

    def test_expert_tails_not_a_tennis_lane(self):
        self.assertFalse(LT.is_tennis_row(dict(src='expert', sport='tennis', rule='expert_koerner')))


class NhlSharpTracked(unittest.TestCase):
    def test_nhl_tracked_not_live(self):
        for g in ('A', 'B', 'C'):
            lane = f'sharp {g} nhl'
            self.assertEqual(LT.lane_status(lane), 'tracked'); self.assertNotIn(lane, LT.LIVE_LANES); self.assertIn(lane, LT.TRACKED_LANES)
            self.assertFalse(LT.live_at(lane, '2026-12-21T00:00:00Z'))

    def test_nhl_rows_in_record_size_zero(self):
        from sharp import bet_log as B
        for g in ('A', 'B', 'C'):
            b = stamp(dict(src='sharp', cat=f'sharp {g}', sport='nhl', start='2026-11-05T00:00:00Z', id=f'p:n{g}', size=0.0))
            self.assertTrue(b['in_record']); self.assertEqual(b['lane_tier'], 'tracked')
            self.assertEqual(B.size_units(f'sharp {g}', sport='nhl', flagged='2026-12-20T08:00:00Z', start='2026-12-21T00:00:00Z'), 0.0)
            self.assertEqual(LT.size(b, 0.0), 0.0)

    def test_sharp_a_nhl_alerts_stay_off(self):
        self.assertIn('sharp A nhl', LT.NO_ALERT_LANES)
        b = LT.apply(dict(src='sharp', cat='sharp A', sport='nhl', start='2026-12-21T00:00:00Z', id='p:na'))
        self.assertTrue(b['alert_off'])

    def test_every_sharp_sport_counts_live_unchanged(self):
        for sp in ('nfl', 'cfb', 'cbb', 'nhl', 'mlb', 'wnba', 'wncaab', 'mma', 'tennis'):
            for g in ('A', 'B', 'C'):
                self.assertIn(LT.lane_status(f'sharp {g} {sp}'), ('tracked', 'live'), (g, sp))
        for lane in ('sharp A soccer', 'sharp B soccer', 'sharp B nba'):
            self.assertEqual(LT.lane_status(lane), 'live')
        self.assertEqual(LT.lane_status('sharp A nba'), 'tracked'); self.assertEqual(LT.lane_status('sharp C soccer'), 'tracked')
        self.assertFalse(LT.is_tracked('sharp watch nhl'))


if __name__ == '__main__':
    unittest.main()


class LiveNoteNotAnExclusion(unittest.TestCase):
    def test_promoted_live_row_from_resume_counts(self):
        # 12/20: lane_why 'live 12/9 ...; tour level ATP main' used to trip the old 'tour level' string test
        b = stamp(t(start=NEW, cat='paper P'), NAMED, dict(kalshi={'1': 'ATP main'}))
        self.assertEqual(b['lane_tier'], 'live'); self.assertIn('tour level ATP main', b['lane_why']); self.assertTrue(b['in_record'])

"""12/17 (Sean, research/process/TRACKER_REEVAL_2026-12-16.md): nhl_pl_dog_bigml, nfl_pass_td_gap and nhl_assists_gap -> PAPER for games
from lane_tiers.PAPER_1217_FROM. Earlier games keep their live call and size (live record intact); logging continues. nhl_sog_under_gap,
nba_threes_under_gap and cbb_under_good_over_drop stay live.
Run: python3 -m unittest tests.test_paper_1217"""
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT, props_paper_lanes as PPL

AFTER, BEFORE = '2026-12-18T00:00:00Z', '2026-12-16T00:10:00Z'
GAP = '2026-12-17T12:00:00Z'      # 12/17 later (Sean): assists games between PAPER_1217_FROM and its re-live time stay paper
MOVED = ('nhl_pl_dog_bigml', 'nfl_pass_td_gap', 'nhl_assists_gap')


def sysrow(**k):
    b = dict(id='s:x', src='system', cat='system A', rule='nhl_pl_dog_bigml', sport='nhl', start=AFTER, flagged=AFTER, size=0.5); b.update(k); return b


def proprow(**k):
    b = dict(id='pr:pl:e|player_assists|Y|0.5|over', src='props', cat='lean C', rule='nhl_assists_gap', sport='nhl', start=AFTER,
             flagged=AFTER, size=0.25); b.update(k); return b


PROW = dict(key='pl:e|player_assists|Y|0.5|over', lane='nhl_assists_gap', sport='nhl', start=AFTER, flagged=AFTER, fresh=True, ev_strict=0.05)


class Paper1217(unittest.TestCase):
    def test_sets(self):
        self.assertEqual(set(LT.MOVED_TO_PAPER_1217), set(MOVED))
        for lane in MOVED: self.assertEqual(lane in LT.LIVE_LANES, lane in LT.RELIVE_1217, lane)     # 12/17 later: assists re-promoted
        self.assertEqual(set(LT.RELIVE_1217), {'nhl_assists_gap'})
        for lane in ('nba_threes_under_gap', 'cbb_under_good_over_drop'): self.assertIn(lane, LT.LIVE_LANES, lane)
        self.assertNotIn('nhl_sog_under_gap', LT.LIVE_LANES)      # 12/19 (Sean): SOG unders to paper

    def test_new_games_paper(self):
        for b in (sysrow(), proprow(start=GAP), proprow(rule='nfl_pass_td_gap', sport='nfl', id='pr:pl:e|player_pass_tds|Q|1.5|over')):
            out = LT.apply(dict(b))
            self.assertEqual((out['cat'], out['lane_tier']), ('paper P', 'paper'), b['rule'])
        self.assertFalse(PPL.is_live(dict(PROW, start=GAP, flagged=GAP)))
        self.assertFalse(LT.live_at('nhl_assists_gap', LT.PAPER_1217_FROM))      # the cutoff itself is paper

    def test_earlier_games_keep_call_and_size(self):
        out = LT.apply(sysrow(start=BEFORE))
        self.assertEqual(out['cat'], 'system A'); self.assertNotEqual(out.get('lane_tier'), 'paper')
        p = LT.apply(proprow(start=BEFORE))
        self.assertEqual(p['cat'], 'lean C')
        self.assertTrue(PPL.is_live(dict(PROW, start=BEFORE)))                       # history stays live (record intact)
        self.assertEqual(LT.size(p, 0.5), 0.25)                                       # and keeps its 0.25u lane size


if __name__ == '__main__':
    unittest.main()

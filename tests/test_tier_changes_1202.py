"""12/2 (Sean via Kirk): tier changes from docs/WEEKLY_RERANK_2026-12-02.md. Run: python3 -m unittest tests.test_tier_changes_1202"""
import os, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_log as B, curve_live as CV, systems as S


class TierChanges1202(unittest.TestCase):
    def test_cfb_q1_curve_is_paper(self):
        self.assertEqual(CV.RULES['cfb_q1_under_curve']['tier'], 'P')

    def test_nhl_p3_curve_stays_paper(self):
        self.assertEqual(CV.RULES['nhl_p3_under_curve']['tier'], 'P')

    def test_nba_momentum_on_paper(self):
        # 12/2 evening (Sean): never kill; nba_momentum fires again, on paper, and stays on the board's paper list
        self.assertIn('nba_momentum', S.RULES)
        self.assertEqual(S.EVIDENCE['nba_momentum']['tier'], 'P')
        self.assertFalse(hasattr(B, 'RETIRED'))
        html = open(os.path.join(ROOT, 'index.html')).read()
        self.assertIn("paper: ['Paper / retired (not counted)', b => blGroup(b) === 'paper']", html)   # 12/19: renamed (Sean, [records paper fix])
        self.assertNotIn('!b.retired', html)

    def test_tennis_paused(self):
        self.assertEqual(B.tennis_cat('tennis_serve_dog', '2026-12-02T18:00Z', 'tennis'), 'paper P')
        self.assertEqual(B.tennis_cat('tennis_serve_dog', '2026-12-01T18:00Z', 'tennis'), 'tennis')    # before the pause: unchanged
        self.assertEqual(B.tennis_cat('tennis_serve_dog', '2026-11-10T18:00Z', 'paper P'), 'paper P')  # before the 11/17 policy: as logged
        self.assertEqual(B.tennis_cat('tennis_fs_fav', '2026-12-03T18:00Z', 'tennis'), 'paper P')
        html = open(os.path.join(ROOT, 'index.html')).read()
        # 12/29: the Detailed view no longer keeps its own pause switch. A tennis row is paper or a bet by its own bet-log row (index.html
        # tennisCall), which is where the pause above lands (tennis_cat -> 'paper P'). The Action view still passes tennisPaused to act_now.js.
        self.assertNotIn('const TENNIS_PAUSED', html); self.assertIn('function tennisCall(r, rule, b, lanes)', html); self.assertIn('tennisPaused: true', html)


if __name__ == '__main__':
    unittest.main()

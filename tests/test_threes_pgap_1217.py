"""12/17 ~21:30 ET (Sean): (1) the threes pilot's stop is -12.5u on the 1u-flat tracker record (was -5u); (2) price-gap PAPER log on every
underdog-B2B threes row: Pinnacle no-vig fair, best domestic price + book, the gap, US books' own fair + main line, teammates flagged.
The paper log never changes a bet decision. Run: python3 -m unittest tests.test_threes_pgap_1217"""
import copy, datetime as dt, os, sys, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sharp import props_paper_1217 as P, lane_tiers as LT
try: from test_props_paper_1217 import ev, ctx, NOW
except ImportError: from tests.test_props_paper_1217 import ev, ctx, NOW
try: from test_prop_promote_1217 import prow, nm_
except ImportError: from tests.test_prop_promote_1217 import prow, nm_

LANE = 'nba_threes_under_dog_b2b'
DOG_B2B = dict(b2b=dict(home=False, away=True))


def threes(player='Y', pin=(1.8, 2.05), pin_line=1.5, dk=None, fd=None):
    q = {'pinnacle': {('over', pin_line): pin[0], ('under', pin_line): pin[1]}}
    if dk: q['draftkings'] = dk
    if fd: q['fanduel'] = fd
    return {('player_threes', player): q}


class Stop(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(LT.pilot_stop_units(LANE), -12.5)
        self.assertEqual(LT.PILOT_STOP_UNITS, -5.0)          # default for any other pilot
        self.assertEqual(LT.PILOT_MAX_ROWS, 100)

    def test_boundary(self):
        # -12.0u: live; exactly -12.5u: stopped (<= is inclusive); counts the tracker's 1u-flat record
        rows = [prow(n=i, player=nm_(i), pilot_live=True, won=0) for i in range(12)]
        r = prow(player='Zed Zulu'); P.pilot_decide(rows, [r]); self.assertIs(r['pilot_live'], True, r['pilot_why'])
        self.assertIn('-12.00u', r['pilot_why'])
        rows2 = rows + [prow(n=40, player='Half Win', pilot_live=True, won=0.5), prow(n=41, player='Lo Ss', pilot_live=True, won=0, price=1.5)]
        r = prow(player='Zed Zulu'); P.pilot_decide(rows2, [r]); self.assertIs(r['pilot_live'], False)   # -13u
        # -12.5 exactly: 12 losses and a win at 1.5 then a loss... build -12.5 = 13 losses + one win at 1.5
        rows3 = [prow(n=i, player=nm_(i), pilot_live=True, won=0) for i in range(13)] + [prow(n=50, player='Win Half', pilot_live=True, won=1, price=1.5)]
        r = prow(player='Zed Zulu'); P.pilot_decide(rows3, [r]); self.assertIs(r['pilot_live'], False); self.assertIn('stop at -12.5u', r['pilot_why'])

    def test_other_lane_keeps_default(self):
        # a lane without its own level still uses -5u; 12/18 (Sean): the rebounds pilot uses the threes pilot's -12.5u
        self.assertEqual(LT.pilot_stop_units('nba_ast_under_b2b'), -5.0)
        self.assertEqual(LT.pilot_stop_units('nba_reb_under_star_home_or_dog'), -12.5)


class PriceGap(unittest.TestCase):
    def test_stamp_fields(self):
        m = threes(dk={('over', 1.5): 1.7, ('under', 1.5): 2.1}, fd={('over', 1.5): 1.75, ('under', 1.5): 2.0})
        rows = [r for r in P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx('away', 'home', **DOG_B2B)) if r['lane'] == LANE]
        self.assertEqual(len(rows), 1); g = rows[0]['pgap']
        fo = (1 / 1.8) / (1 / 1.8 + 1 / 2.05); fu = 1 - fo
        self.assertAlmostEqual(g['pin_fair'], round(fu, 4)); self.assertEqual(g['best_book'], 'DK'); self.assertEqual(g['best_price'], 2.1)
        self.assertAlmostEqual(g['gap_pct'], round(100 * (fu * 2.1 - 1), 2))
        self.assertEqual(g['dom_fair_n'], 2); self.assertEqual(g['dom_main_line'], 1.5); self.assertIs(g['lines_differ'], False)
        self.assertEqual(g['dom_prices'], {'DK': 2.1, 'FD': 2.0}); self.assertTrue(g['pin_has_line']); self.assertEqual(g['teammates'], 1)
        self.assertIsNotNone(g['pin_minus_dom'])

    def test_lines_differ(self):
        # US books hang 0.5 both ways (main) and only an under at Pinnacle's 1.5
        m = threes(dk={('over', 0.5): 1.6, ('under', 0.5): 2.3, ('under', 1.5): 1.4}, fd={('over', 0.5): 1.62, ('under', 0.5): 2.25})
        r = [r for r in P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx('away', 'home', **DOG_B2B)) if r['lane'] == LANE][0]
        self.assertEqual(r['pgap']['dom_main_line'], 0.5); self.assertIs(r['pgap']['lines_differ'], True); self.assertIsNone(r['pgap']['dom_fair'])

    def test_paper_log_never_changes_the_bet_call(self):
        # 12/18: true for rows flagged before lane_tiers.THREES_TRIM_FROM (NOW here). From then on pgap.pin_minus_dom <= -2 DOES move a row
        # to the 3 PT B2B Under Trim paper lane by design (tests/test_threes_trim_1218.py).
        m = threes(dk={('over', 1.5): 1.7, ('under', 1.5): 2.1})
        a = [r for r in P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx('away', 'home', **DOG_B2B)) if r['lane'] == LANE]
        b = copy.deepcopy(a); [x.pop('pgap') for x in b]
        P.pilot_decide([], a); P.pilot_decide([], b)
        self.assertEqual([(x['pilot_live'], x['pilot_why']) for x in a], [(x['pilot_live'], x['pilot_why']) for x in b])

    def test_stamp_failure_does_not_block_row(self):
        orig = P.pgap_stamp
        try:
            P.pgap_stamp = lambda *a, **k: 1 / 0
            m = threes(dk={('over', 1.5): 1.7, ('under', 1.5): 2.1})
            r = [r for r in P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx('away', 'home', **DOG_B2B)) if r['lane'] == LANE]
            self.assertEqual(len(r), 1); self.assertNotIn('pgap', r[0]); self.assertIn('ZeroDivision', r[0]['pgap_err'])
        finally:
            P.pgap_stamp = orig

    def test_teammates_count(self):
        m = {}
        for pl in ('A1', 'A2', 'A3'): m.update(threes(pl, dk={('over', 1.5): 1.7, ('under', 1.5): 2.1}))
        rows = [r for r in P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx('away', 'home', **DOG_B2B)) if r['lane'] == LANE]
        self.assertEqual(len(rows), 3)
        other = dict(copy.deepcopy(rows[0]), odds_id='e2', key='x'); rows.append(other)     # another game: its own count
        unrelated = prow(lane='nba_reb_under_star_home_or_dog'); rows.append(unrelated)
        P.pgap_teammates(rows)
        self.assertEqual([r['pgap']['teammates'] for r in rows[:3]], [3, 3, 3]); self.assertEqual(other['pgap']['teammates'], 1)
        self.assertNotIn('pgap', unrelated)

    def test_nopin_row_stamped_without_pinnacle(self):
        m = {('player_threes', 'Bob Bench'): {'draftkings': {('over', 0.5): 1.80, ('under', 0.5): 2.00},
                                               'fanduel': {('over', 0.5): 1.83, ('under', 0.5): 1.95}}}
        rows = [r for r in P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx('away', 'home', **DOG_B2B))
                if r['lane'] == 'nba_threes_under_dog_b2b_nopin']
        self.assertEqual(len(rows), 1); g = rows[0]['pgap']
        self.assertFalse(g['pin_has_line']); self.assertIsNone(g['pin_fair']); self.assertEqual(g['fair_src'], 'us_consensus')
        self.assertEqual(g['best_book'], 'DK'); self.assertIsNotNone(g['gap_pct']); self.assertIsNone(g['lines_differ'])

    def test_other_lanes_not_stamped(self):
        m = {('player_rebounds', 'X'): {'pinnacle': {('over', 8.5): 1.87, ('under', 8.5): 1.95}, 'fanduel': {('under', 8.5): 1.87}}}
        r = P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx('away', 'away', total=218.5))
        self.assertTrue(r); self.assertTrue(all('pgap' not in x for x in r))


if __name__ == '__main__':
    unittest.main()

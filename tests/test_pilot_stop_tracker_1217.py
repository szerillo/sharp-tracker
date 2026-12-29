"""12/17 evening (Sean): the pilot's -5u stop counts from the TRACKER record (the rows the tracker stamped live, graded at the tracker's own
flag price, 1u flat), never from the bets Sean actually placed (fills, fill prices, stakes, skipped or extra bets).
Replay on a made-up history + the real stop helper (sharp/props_paper_1217.pilot_decide). Run: python3 -m unittest tests.test_pilot_stop_tracker_1217"""
import os, sys, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT, props_paper_1217 as P
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try: from test_prop_promote_1217 import prow, nm_          # unittest discover -s tests (CI)
except ImportError: from tests.test_prop_promote_1217 import prow, nm_


class TrackerRecordStop(unittest.TestCase):
    def test_placed_fills_never_count(self):
        # tracker: 4 live losses (-4u). Sean's own fills on extra games lost too, and rows he placed by hand that the tracker did NOT
        # stamp live (pilot_live False) lost: none of that may push the lane to the stop.
        tracker = [prow(n=i, player=nm_(i), pilot_live=True, won=0) for i in range(4)]
        hand = [prow(n=10 + i, player=nm_(10 + i), pilot_live=False, won=0, placed=True, fill_price=1.80, stake_u=0.5) for i in range(6)]
        r = prow(player='Zed Zulu'); P.pilot_decide(tracker + hand, [r])
        self.assertIs(r['pilot_live'], True, r['pilot_why'])
        self.assertIn('-4.00u', r['pilot_why'])

    def test_tracker_price_not_fill_price(self):
        # 5 losses and 1 win on the tracker at its flag price 2.00 -> -4u: still live. Had the win been graded at Sean's worse fill (1.50)
        # the lane would read -4.5u; at a fill of 1.0 it would hit -5u. The stop must use the tracker's 2.00.
        rows = [prow(n=i, player=nm_(i), pilot_live=True, won=0) for i in range(5)]
        rows.append(prow(n=7, player=nm_(7), pilot_live=True, won=1, price=2.00, fill_price=1.01))
        r = prow(player='Zed Zulu'); P.pilot_decide(rows, [r])
        self.assertIs(r['pilot_live'], True, r['pilot_why'])
        self.assertIn('-4.00u', r['pilot_why'])

    def test_stop_fires_on_tracker_losses_even_if_never_placed(self):
        # the tracker's live rows lost 5u at 1u flat; Sean placed none of them (missed / skipped): the lane still stops
        # (12/17 ~21:30 ET: stop -12.5u, so 13 tracker losses)
        rows = [prow(n=i, player=nm_(i), pilot_live=True, won=0, placed=False) for i in range(13)]
        r = prow(player='Zed Zulu'); P.pilot_decide(rows, [r])
        self.assertIs(r['pilot_live'], False); self.assertIn('-12.5', r['pilot_why'])

    def test_scale_is_1u_flat(self):
        # 0.5u pilot stake does not shrink the record: 13 tracker losses = -13u (not -6.5u); default stop -5u, threes pilot -12.5u
        self.assertEqual(LT.PILOT_STOP_UNITS, -5.0); self.assertEqual(LT.pilot_stop_units('nba_threes_under_dog_b2b'), -12.5)
        self.assertEqual(LT.pilot_stop_units('some_future_pilot'), -5.0)
        self.assertEqual(P.units_1u(prow(won=0, stake_u=0.5)), -1.0)
        self.assertAlmostEqual(P.units_1u(prow(won=1, price=1.91, stake_u=0.5)), 0.91)


if __name__ == '__main__':
    unittest.main()

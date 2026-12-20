"""12/19 (Sean, [assists record]): a live lane's record = its whole history filtered by its CURRENT entry rule (lane_tiers section 17).
NHL assists: Shin EV >= 4% on Pinnacle's no-vig fair + fresh quote + strict edge, on flag-time prices, paper or live at the time."""
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sharp import lane_tiers as LT, props_paper_lanes as PPL, props_paper_1217 as P17


def src(**k):
    r = dict(lane='nhl_assists_gap', sport='nhl', side='over', line=0.5, price=2.6, pin_over=2.28, pin_under=1.58,
             fresh=True, ev_strict=0.03, flagged='2026-12-11T23:00:00Z', start='2026-12-12T00:00:00Z',
             nhl_ctx=dict(pos='F', b2b=False))      # 12/19: a forward, team not on a back-to-back (the new rule; tests/test_lanes_split_1219.py)
    r.update(k); return r


def bl(rn, **k):
    """A bet_log row as the loader builds it, with the rule_now stamp."""
    ok, why = rn
    b = dict(src='props', cat='paper P', rule='nhl_assists_gap', sport='nhl', start='2026-12-12T00:00:00Z', id='pr:x', rule_now_ok=ok)
    if why: b['rule_now_why'] = why
    b.update(k); return b


class AssistsRecordRule(unittest.TestCase):
    def test_shin_pass_counts_paper_or_live(self):
        r = src()
        self.assertGreaterEqual(PPL.shin_ev(r), LT.ASSISTS_SHIN_EV_MIN)
        rn = PPL.rule_now(r); self.assertEqual(rn, (True, None))
        for cat in ('paper P', 'lean C'):
            self.assertTrue(LT.in_record(bl(rn, cat=cat))[0], cat)        # an old paper row that passes today's rule counts

    def test_shin_fail_drops_even_if_it_was_live(self):
        r = src(price=2.45)                                                 # same quote, worse price: Shin EV -1.3%
        self.assertLess(PPL.shin_ev(r), LT.ASSISTS_SHIN_EV_MIN)
        rn = PPL.rule_now(r); self.assertFalse(rn[0]); self.assertIn('Shin EV', rn[1])
        ok, why = LT.in_record(bl(rn, cat='lean C'))
        self.assertFalse(ok); self.assertIn("current entry rule", why)

    def test_missing_pinnacle_fails_closed(self):
        for k in ('pin_over', 'pin_under'):
            r = src(); r.pop(k)
            rn = PPL.rule_now(r); self.assertFalse(rn[0], k); self.assertIn('missing', rn[1])
            self.assertFalse(LT.in_record(bl(rn))[0])

    def test_old_checks_still_apply(self):
        self.assertFalse(PPL.rule_now(src(fresh=False))[0])
        self.assertFalse(PPL.rule_now(src(fresh=None))[0])
        self.assertFalse(PPL.rule_now(src(ev_strict=0))[0])
        self.assertFalse(PPL.rule_now(src(ev_strict=None))[0])

    def test_no_time_gate(self):
        """The current rule is judged on prices, not dates: a pre-reset row that passes counts, a post-relive row that fails does not."""
        self.assertTrue(PPL.rule_now(src(flagged='2026-12-01T00:00:00Z', start='2026-12-01T01:00:00Z'))[0])
        self.assertFalse(PPL.rule_now(src(price=2.45, start='2026-12-18T00:00:00Z'))[0])

    def test_live_call_unchanged(self):
        """is_live (the bet call) keeps its dated rule; rule_now only feeds the record."""
        r = src(price=2.45, flagged='2026-12-11T23:00:00Z', start='2026-12-12T00:00:00Z')
        self.assertEqual(PPL.is_live(r), True)                               # pre-relive row was a live bet under the old rule
        self.assertFalse(PPL.rule_now(r)[0])

    def test_unstamped_rows_unaffected(self):
        b = bl((True, None)); b.pop('rule_now_ok')
        self.assertTrue(LT.in_record(b)[0])

    def test_pilot_rule_now(self):
        p = dict(lane='nba_threes_under_dog_b2b', pin_age_min=1.0, price=1.9, reference_only=False)
        self.assertEqual(P17.rule_now(p), (True, None))
        self.assertFalse(P17.rule_now(dict(p, pgap=dict(pin_minus_dom=-2.5)))[0])      # trim, whatever the flag time
        self.assertTrue(P17.rule_now(dict(p, pgap=dict(pin_minus_dom=None)))[0])       # no stamp = no trim (as live)
        self.assertFalse(P17.rule_now(dict(p, pin_age_min=None))[0])
        self.assertFalse(P17.rule_now(dict(p, price=1.15))[0])
        self.assertEqual(P17.rule_now(dict(lane='nba_threes_under_late', price=1.1)), (True, None))   # not a pilot lane


if __name__ == '__main__':
    unittest.main()

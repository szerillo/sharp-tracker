"""12/18 (Sean): "If the backtest shows the lane does better without them then yeah trim. I don't want to be stacking that many bets on a game.
Run them still on paper (3 PT B2B Under Trim)." A dog-B2B threes pilot row whose price-gap stamp says Pinnacle's no-vig under is 2+ pts BELOW
the US books' own (pgap.pin_minus_dom <= -2.0) is never a bet; it is logged in the paper lane nba_threes_under_dog_b2b_trim at its price.
Run: python3 -m unittest tests.test_threes_trim_1218"""
import copy, datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sharp import props_paper_1217 as P, lane_tiers as LT
try: from test_props_paper_1217 import ev, ctx
except ImportError: from tests.test_props_paper_1217 import ev, ctx

LANE, TRIM = 'nba_threes_under_dog_b2b', 'nba_threes_under_dog_b2b_trim'
DOG_B2B = dict(b2b=dict(home=False, away=True))
NOW = dt.datetime(2026, 12, 19, 0, 0, tzinfo=dt.timezone.utc)          # after THREES_TRIM_FROM
FRESH_PIN = (1.8, 2.05)       # Pinnacle under no-vig ~0.4675
# US books lean harder to the under than Pinnacle -> pin_minus_dom ~ -9.7 (trim)
US_SHADE = dict(dk={('over', 1.5): 2.2, ('under', 1.5): 1.7}, fd={('over', 1.5): 2.15, ('under', 1.5): 1.72})
# US books close to Pinnacle -> pin_minus_dom ~ -0.3 (keep)
US_CLOSE = dict(dk={('over', 1.5): 1.75, ('under', 1.5): 2.0}, fd={('over', 1.5): 1.77, ('under', 1.5): 1.98})


def threes(player='Y', dk=None, fd=None):
    q = {'pinnacle': {('over', 1.5): FRESH_PIN[0], ('under', 1.5): FRESH_PIN[1]}}
    if dk: q['draftkings'] = dk
    if fd: q['fanduel'] = fd
    return {('player_threes', player): q}


def flagged(m, now=NOW, seen=None):
    """Pilot-lane rows flag() makes for markets m, with the fresh-Pinnacle stamp re-based on `now` (the test helper stamps a fixed time)."""
    e = ev(m, start=(now + dt.timedelta(minutes=50)).strftime('%Y-%m-%dT%H:%M:%SZ'))
    fresh = (now - dt.timedelta(minutes=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
    for b in e['bookmakers']:
        for mk in b['markets']: mk['last_update'] = fresh
    return [r for r in P.flag('nba', e, now, set() if seen is None else seen, ctx('away', 'home', **DOG_B2B)) if r['lane'] == LANE]


def row(pmd, n=0, flagged_=None, player=None, **k):
    r = dict(key=f'p17:{LANE}:e{n}|player_threes|{player or f"P{n}"}|under', lane=LANE, lane_n=9, sport='nba', market='player_threes',
             player=player or f'P{n}', side='under', line=1.5, game='A @ H', odds_id=f'e{n}', start='2026-12-19T01:00:00Z',
             flagged=flagged_ or '2026-12-19T00:10:00Z', price=1.91, fair=0.55, pin_age_min=1.0, tier='paper', live=False, paper_only=True,
             tags=dict(homeaway='away'), pgap=dict(pin_minus_dom=pmd, teammates=1))
    r.update(k); return r


class Config(unittest.TestCase):
    def test_lane_is_paper(self):
        self.assertNotIn(TRIM, LT.LIVE_LANES); self.assertNotIn(TRIM, LT.PILOT_1217); self.assertIn(TRIM, LT.SUBLANE_PAPER_1217)
        self.assertEqual(LT.THREES_TRIM_PAPER, TRIM); self.assertEqual(P.TRIM_LANE, TRIM); self.assertEqual(LT.THREES_TRIM_PTS, -2.0)
        self.assertIn(LANE, LT.LIVE_LANES)           # the pilot itself stays live
        self.assertNotIn(TRIM, P.LANES)               # flag() never makes rows for it directly

    def test_bet_log_row_is_paper(self):
        b = dict(src='props', cat='paper P', rule=TRIM, sport='nba', start='2026-12-19T01:00:00Z')
        LT.apply(b); self.assertEqual(b['cat'], 'paper P'); self.assertEqual(b['lane_tier'], 'paper'); self.assertIn('3 PT B2B Under Trim', b['lane_why'])
        b = dict(src='props', cat='lean C', rule=TRIM, sport='nba', start='2026-12-19T01:00:00Z', pilot_live=True)    # even if mis-stamped
        LT.apply(b); self.assertEqual(b['cat'], 'paper P')


class TrimmedNeverPlaced(unittest.TestCase):
    def test_flag_then_decide(self):
        rows = flagged(threes(**US_SHADE))
        self.assertEqual(len(rows), 1); self.assertLessEqual(rows[0]['pgap']['pin_minus_dom'], -2.0)
        price = rows[0]['price']; key = rows[0]['key']
        P.pilot_decide([], rows); r = rows[0]
        self.assertIs(r['pilot_live'], False); self.assertEqual(r['lane'], TRIM); self.assertEqual(r['lane_origin'], LANE)
        self.assertEqual(r['tier'], 'paper'); self.assertIs(r['paper_only'], True); self.assertIs(r['live'], False)
        self.assertEqual(r['price'], price); self.assertEqual(r['key'], key)       # logged at the price it had; same key (no re-flag)
        self.assertIn('trim', r['pilot_why']); self.assertEqual(r['trim']['at'], -2.0)
        self.assertFalse(P.is_live(r))
        # board (props_live.json) and the pilot hold list never see it
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'log.jsonl')
            with open(p, 'w') as f: f.write(json.dumps(r) + '\n')
            self.assertEqual(P.board_rows(NOW - dt.timedelta(minutes=5), p), [])
            K = P.pilot_held_keys(p); self.assertEqual(len(K), 1)       # 12/18 review: a trimmed row still holds its key (no stacking)
            self.assertTrue(P.threes_blocked(dict(r, lane='nba_threes_under_gap', side='under'), K))

    def test_written_to_paper_lane_log_and_graded(self):
        rows = flagged(threes(**US_SHADE)); P.pilot_decide([], rows); r = rows[0]
        r['espn'] = 'x'
        P.grade(r, {'3pm': 0}, lambda sp, mk, bp: 0)          # under 1.5 hits
        self.assertEqual(r['won'], 1); self.assertAlmostEqual(r['units'], round(P.STAKE * (r['price'] - 1), 3))
        rec = P.record([r])
        self.assertEqual(rec[TRIM]['rows'], 1); self.assertEqual(rec[TRIM]['won'], 1); self.assertEqual(rec[TRIM]['n'], P.TRIM_LANE_N)
        self.assertAlmostEqual(rec[TRIM]['units_1u'], round(r['price'] - 1, 2))
        self.assertEqual(rec[LANE]['rows'], 0)             # not in the pilot's record
        self.assertNotIn('pilot', rec[TRIM])

    def test_no_second_flag(self):
        seen = set()
        rows = flagged(threes(**US_SHADE), seen=seen); P.pilot_decide([], rows)
        self.assertEqual(flagged(threes(**US_SHADE), now=NOW + dt.timedelta(minutes=5), seen=seen), [])

    def test_boundary_and_missing(self):
        for pmd, trim in ((-2.0, True), (-2.01, True), (-9.7, True), (-1.99, False), (0.0, False), (3.0, False),
                          (None, False), (float('nan'), False), ('x', False), (True, False)):
            r = row(pmd); P.pilot_decide([], [r])
            self.assertEqual(r['lane'] == TRIM, trim, (pmd, r['pilot_why'])); self.assertEqual(r['pilot_live'], not trim, (pmd, r['pilot_why']))
        r = row(-5.0); r.pop('pgap'); r['pgap_err'] = 'boom'; P.pilot_decide([], [r])      # stamp failed: no trim (pilot's normal call)
        self.assertEqual(r['lane'], LANE); self.assertIs(r['pilot_live'], True)

    def test_before_trim_start_keeps_call(self):
        r = row(-9.0, flagged_='2026-12-18T01:00:00Z', start='2026-12-18T02:00:00Z'); P.pilot_decide([], [r])
        self.assertEqual(r['lane'], LANE); self.assertIs(r['pilot_live'], True)

    def test_stopped_pilot_still_trims_to_paper(self):
        prior = [row(0.0, n=i, pilot_live=True, won=0) for i in range(13)]     # -13u: pilot stopped
        r = row(-3.0, n=99); P.pilot_decide(prior, [r]); self.assertEqual(r['lane'], TRIM); self.assertIs(r['pilot_live'], False)


class UntrimmedUnchanged(unittest.TestCase):
    def test_same_call_as_without_trim(self):
        """Untrimmed rows: identical stamps with the trim present vs disabled (trim_hit forced False)."""
        cases = [[row(-1.0, n=1), row(None, n=2), row(4.0, n=3)],
                 [row(0.5, n=4, player='Dup'), row(0.5, n=5, player='Dup', odds_id='e4', key='k5', game='A @ H')]]
        prior = [row(0.0, n=50 + i, pilot_live=True, won=w) for i, w in enumerate((1, 0, 0.5))]
        for new in cases:
            a = copy.deepcopy(new); b = copy.deepcopy(new)
            P.pilot_decide(copy.deepcopy(prior), a)
            orig = P.trim_hit
            try:
                P.trim_hit = lambda r: (False, None); P.pilot_decide(copy.deepcopy(prior), b)
            finally:
                P.trim_hit = orig
            self.assertEqual(a, b)

    def test_trimmed_row_does_not_use_up_pilot_or_block_teammate(self):
        t = row(-4.0, n=1, player='Cut Guy'); k = row(1.0, n=2, player='Keep Guy')
        P.pilot_decide([], [t, k])
        self.assertEqual(t['lane'], TRIM); self.assertIs(k['pilot_live'], True)
        self.assertIn('live pilot row 1 of', k['pilot_why'])         # the trimmed row is not counted as a live pilot row

    def test_flagged_untrimmed_row_live(self):
        rows = flagged(threes(**US_CLOSE)); self.assertEqual(len(rows), 1)
        self.assertGreater(rows[0]['pgap']['pin_minus_dom'], -2.0)
        P.pilot_decide([], rows); self.assertEqual(rows[0]['lane'], LANE); self.assertIs(rows[0]['pilot_live'], True)
        self.assertNotIn('trim', rows[0]); self.assertNotIn('lane_origin', rows[0])

    def test_teammate_counts_keep_origin_lane(self):
        m = {}
        m.update(threes('A1', **US_SHADE)); m.update(threes('A2', **US_CLOSE)); m.update(threes('A3', **US_CLOSE))
        rows = flagged(m); self.assertEqual(len(rows), 3)
        P.pilot_decide([], rows); self.assertEqual(sorted(r['lane'] for r in rows), sorted([TRIM, LANE, LANE]))
        P.pgap_teammates(rows)
        self.assertEqual([r['pgap']['teammates'] for r in rows], [3, 3, 3])      # same count as before the trim existed


if __name__ == '__main__':
    unittest.main()

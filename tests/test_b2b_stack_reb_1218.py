"""12/18 ~1:49 AM ET (Sean, workspace memory [b2b stack size]):
1. Underdog back-to-back threes pilot: 2+ LIVE rows (after the trim) on the same team in the same game -> 0.25u each; a single row -> 0.5u.
   Stamped once at flag time: a late 2nd teammate gets 0.25u and the 1st keeps the 0.5u it was stamped (and filled) at.
2. NBA rebounds unders (nba_reb_under_star_home_or_dog): LIVE pilot at 0.25u from the next slate; stop 100 rows / -12.5u (1u flat).
Run: python3 -m unittest tests.test_b2b_stack_reb_1218"""
import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import props_paper_1217 as P, lane_tiers as LT

LANE, REB, TRIM = 'nba_threes_under_dog_b2b', 'nba_reb_under_star_home_or_dog', 'nba_threes_under_dog_b2b_trim'
START = '2026-12-19T01:00:00Z'


def row(player, lane=LANE, side='away', game='A @ H', flagged='2026-12-19T00:10:00Z', start=START, market=None, pmd=-0.5, **k):
    mk = market or ('player_threes' if lane == LANE else 'player_rebounds')
    r = dict(key=f'p17:{lane}:e|{mk}|{player}|under', lane=lane, sport='nba', market=mk, player=player, side='under', line=1.5,
             game=game, odds_id='e', start=start, flagged=flagged, price=1.91, fair=0.55, pin_age_min=1.0, tier='paper', live=False,
             paper_only=True, tags=dict(homeaway=side))
    if lane == LANE: r['pgap'] = dict(pin_minus_dom=pmd, teammates=1)
    r.update(k); return r


class Config(unittest.TestCase):
    def test_reb_live_pilot_quarter_unit(self):
        self.assertIn(REB, LT.LIVE_LANES); self.assertIn(REB, LT.PILOT_1217)
        self.assertEqual(LT.prop_size_u(REB), 0.25); self.assertEqual(LT.pilot_stop_units(REB), -12.5); self.assertEqual(LT.PILOT_MAX_ROWS, 100)
        self.assertEqual(LT.pilot_from(REB), '2026-12-18T09:00:00Z')

    def test_unchanged_lanes(self):
        self.assertNotIn('nba_ast_under_b2b', LT.LIVE_LANES)                      # assists B2B stays paper
        self.assertEqual(LT.prop_size_u('nhl_sog_under_gap'), 0.5 if 'nhl_sog_under_gap' not in LT.PROPS_LANE_SIZE else LT.PROPS_LANE_SIZE['nhl_sog_under_gap'])
        self.assertEqual(LT.prop_size_u(LANE), 0.5); self.assertEqual(LT.pilot_stop_units(LANE), -12.5)
        self.assertEqual(LT.pilot_from(LANE), LT.PILOT_1217_FROM)                  # threes pilot start unchanged
        P._assert_paper()


class Stack(unittest.TestCase):
    def test_two_teammates_same_pass_quarter_each(self):
        a, b = row('Ann Ames'), row('Bob Barr')
        P.pilot_decide([], [a, b])
        self.assertTrue(a['pilot_live'] and b['pilot_live'])
        self.assertEqual((a['size_u'], b['size_u']), (0.25, 0.25)); self.assertEqual(a['stack']['teammates_live'], 2)

    def test_single_row_half_unit(self):
        a, o = row('Ann Ames'), row('Hal Hunt', side='home')                                 # the other team's row is not a teammate
        P.pilot_decide([], [a, o])
        self.assertEqual((a['size_u'], o['size_u']), (0.5, 0.5))

    def test_late_second_teammate_quarter_first_unchanged(self):
        a = row('Ann Ames'); P.pilot_decide([], [a]); self.assertEqual(a['size_u'], 0.5)
        log = [dict(a)]
        b = row('Bob Barr', flagged='2026-12-19T00:30:00Z'); P.pilot_decide(log, [b])
        self.assertEqual(b['size_u'], 0.25); self.assertEqual(log[0]['size_u'], 0.5)           # 1st never re-sized
        c = row('Cal Cole', flagged='2026-12-19T00:40:00Z'); P.pilot_decide(log + [b], [c]); self.assertEqual(c['size_u'], 0.25)

    def test_trim_first_count_live_rows_only(self):
        a, t = row('Ann Ames'), row('Bob Barr', pmd=-3.0)                                    # A2 trimmed -> paper, not a teammate
        P.pilot_decide([], [a, t])
        self.assertEqual(t['lane'], TRIM); self.assertFalse(t['pilot_live']); self.assertNotIn('size_u', t)
        self.assertEqual(a['size_u'], 0.5)

    def test_other_game_or_day_not_counted(self):
        a = row('Ann Ames'); P.pilot_decide([], [a])
        b = row('Bob Barr', start='2026-12-21T01:00:00Z', flagged='2026-12-21T00:10:00Z'); P.pilot_decide([dict(a)], [b])
        self.assertEqual(b['size_u'], 0.5)

    def test_unknown_team_side_fails_small(self):
        a = row('Ann Ames', side=None); P.pilot_decide([], [a]); self.assertEqual(a['size_u'], 0.25)

    def test_board_uses_stamp_and_never_above_lane(self):
        self.assertEqual(P.row_size_u(dict(size_u=0.25), 0.5), 0.25)
        self.assertEqual(P.row_size_u(dict(size_u=0.75), 0.5), 0.5)
        self.assertEqual(P.row_size_u(dict(size_u=True), 0.5), 0.5)
        self.assertEqual(P.row_size_u(dict(), 0.5), 0.5)
        with tempfile.TemporaryDirectory() as T:
            a, b = row('Ann Ames'), row('Bob Barr'); P.pilot_decide([], [a, b])
            p = os.path.join(T, 'l.jsonl')
            with open(p, 'w') as f:
                for r in (a, b): f.write(json.dumps(r) + '\n')
            B = P.board_rows(dt.datetime(2026, 12, 19, 0, 20, tzinfo=dt.timezone.utc), path=p)
            self.assertEqual(sorted(r['size_u'] for r in B), [0.25, 0.25])

    def test_bet_log_size_uses_stake_and_record_flat(self):
        b = dict(src='props', cat='lean C', rule=LANE, sport='nba', start=START, flagged='2026-12-19T00:10:00Z', pilot_live=True, stake_u=0.25)
        self.assertEqual(LT.size(b, 0.25), 0.25)
        b2 = dict(b); b2.pop('stake_u'); self.assertEqual(LT.size(b2, 0.25), 0.5)
        b3 = dict(b, stake_u=2.0); self.assertEqual(LT.size(b3, 0.25), 0.5)           # junk stamp never sizes up


class Rebounds(unittest.TestCase):
    def test_reb_row_live_quarter(self):
        r = row('Rex Reed', lane=REB); P.pilot_decide([], [r])
        self.assertTrue(r['pilot_live'], r.get('pilot_why')); self.assertEqual(r['size_u'], 0.25); self.assertNotIn('stack', r)
        self.assertTrue(P.is_live(r))

    def test_reb_before_start_paper(self):
        r = row('Rex Reed', lane=REB, flagged='2026-12-18T01:00:00Z', start='2026-12-18T02:00:00Z'); P.pilot_decide([], [r])
        self.assertFalse(r['pilot_live']); self.assertIn('before the pilot start', r['pilot_why'])

    def test_reb_with_threes_on_same_player_allowed_and_logged(self):
        t = row('Same Guy'); P.pilot_decide([], [t])
        r = row('Same Guy', lane=REB, flagged='2026-12-19T00:20:00Z'); P.pilot_decide([dict(t)], [r])
        self.assertTrue(r['pilot_live']); self.assertEqual(r['also_live'], [f'{LANE}/player_threes'])

    def test_reb_no_double_on_same_stat(self):
        r1 = row('Rex Reed', lane=REB); P.pilot_decide([], [r1])
        r2 = row('Rex Reed', lane=REB, flagged='2026-12-19T00:20:00Z', key='other'); P.pilot_decide([dict(r1)], [r2])
        self.assertFalse(r2['pilot_live']); self.assertIn('already a live bet', r2['pilot_why'])

    def test_reb_stop_minus_12_5(self):
        lost = [dict(row('Lou ' + 'abcdefghijklm'[i], lane=REB, game=f'G{i}'), pilot_live=True, won=0) for i in range(13)]
        r = row('Rex Reed', lane=REB); P.pilot_decide(lost, [r])
        self.assertFalse(r['pilot_live']); self.assertIn('-12.5u', r['pilot_why'])
        r2 = row('Ron Roe', lane=REB); P.pilot_decide(lost[:12], [r2]); self.assertTrue(r2['pilot_live'])

    def test_reb_bet_log_lean_c(self):
        b = dict(src='props', cat='lean C', rule=REB, sport='nba', start=START, pilot_live=True)
        LT.apply(b); self.assertEqual(b['cat'], 'lean C')


if __name__ == '__main__':
    unittest.main()


class RowSizeFallback(unittest.TestCase):
    def test_junk_size_falls_back_to_stack_record(self):
        from sharp.props_paper_1217 import row_size_u
        r = {'lane': 'nba_threes_under_dog_b2b', 'size_u': float('nan'), 'stack': {'size_u': 0.25}}
        self.assertEqual(row_size_u(r, 0.5), 0.25)
        r2 = {'lane': 'nba_threes_under_dog_b2b', 'size_u': 'x', 'stack': {'size_u': 'junk'}}
        self.assertEqual(row_size_u(r2, 0.5), 0.25)
        self.assertEqual(row_size_u({'lane': 'nba_threes_under_dog_b2b', 'size_u': 0.5}, 0.5), 0.5)

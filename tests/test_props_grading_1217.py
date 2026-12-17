"""12/17 (Sean, PROPS_FOLLOWUPS_2026-12-17): props grading fixes in sharp/props_test.py, which also grades the LIVE props rows.
1. num() reads negative values ('-1' rushing yards used to be None -> void / never graded).
2. An NFL player in the box score with no line for a category recorded 0 in it (graded, not void).
3. A box score only belongs to a bet if it starts within SAME_GAME_S of the prop's game (no neighbouring-day / same-name matches);
   live grading leaves a row ungraded when the ESPN event's date is not the row's game."""
import datetime as dt, os, sys, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import props_test as PT
from sharp import props_paper_lanes as PPL

LAWRENCE = {'team': 'JAX', 'passing.completions/passingAttempts': '16/26', 'passing.passingYards': '242', 'passing.passingTouchdowns': '1',
            'passing.sacks-sackYardsLost': '2-14', 'rushing.rushingAttempts': '1', 'rushing.rushingYards': '-1', 'rushing.rushingTouchdowns': '0'}
WR = {'team': 'JAX', 'receiving.receptions': '3', 'receiving.receivingYards': '-2', 'receiving.receivingTouchdowns': '1'}
DEF_ONLY = {'team': 'JAX', 'defensive.totalTackles': '1'}


class Num(unittest.TestCase):
    def test_negative_and_formats(self):
        self.assertEqual(PT.num('-1'), -1.0)
        self.assertEqual(PT.num('-12.5'), -12.5)
        self.assertEqual(PT.num('12'), 12.0)
        self.assertEqual(PT.num('3-7'), 3.0)          # made-attempted
        self.assertEqual(PT.num('-2-5'), -2.0)
        self.assertEqual(PT.num('16/26'), 16.0)
        self.assertEqual(PT.num(0), 0.0)
        self.assertEqual(PT.num('+13'), 13.0)          # NBA plus-minus, read the same as before 12/17
        self.assertEqual(PT.num('.938'), 0.938)         # NHL save pct, same as before
        self.assertEqual(PT.num('9.9'), 9.9)
        for bad in ('', '--', '-', None, 'DNP', True, '17:15'):      # '17:15' time on ice: missing, same as before
            self.assertIsNone(PT.num(bad), bad)


class NflZeros(unittest.TestCase):
    def test_negative_rushing_yards_graded(self):
        self.assertEqual(PT.stat('nfl', 'player_rush_yds', LAWRENCE), -1.0)
        self.assertEqual(PT.stat('nfl', 'player_reception_yds', WR), -2.0)

    def test_in_box_without_category_is_zero(self):
        self.assertEqual(PT.stat('nfl', 'player_rush_yds', WR), 0.0)
        self.assertEqual(PT.stat('nfl', 'player_receptions', LAWRENCE), 0.0)
        self.assertEqual(PT.stat('nfl', 'player_rush_attempts', DEF_ONLY), 0.0)
        self.assertEqual(PT.stat('nfl', 'player_pass_completions', WR), 0.0)
        self.assertEqual(PT.stat('nfl', 'player_rush_reception_yds', WR), -2.0)
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', LAWRENCE), 0.0)      # passing TDs do not count
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', WR), 1.0)
        self.assertIsNone(PT.stat('nfl', 'player_anytime_td', DEF_ONLY))      # defense-only, no TD cell: void (ESPN can miss fumble-return TDs)
        self.assertEqual(PT.stat('nfl', 'player_pass_completions', LAWRENCE), 16.0)

    def test_return_and_defensive_tds_count(self):
        # review 12/17: Dylan Laube 2026-11-01, kick-return TD with no rushing/receiving line -> books pay anytime TD Yes
        laube = {'team': 'LV', 'defensive.totalTackles': '1', 'kickReturns.kickReturns': '3', 'kickReturns.kickReturnTouchdowns': '1'}
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', laube), 1.0)
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', {'team': 'X', 'puntReturns.puntReturnTouchdowns': '1'}), 1.0)
        pick6 = {'team': 'X', 'defensive.defensiveTouchdowns': '1', 'interceptions.interceptionTouchdowns': '1'}
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', pick6), 1.0)      # not double counted
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', dict(WR, **{'defensive.defensiveTouchdowns': '0'})), 1.0)
        laube_real = dict(laube, **{'defensive.defensiveTouchdowns': '1'})       # ESPN's defensive cell includes the return TD
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', laube_real), 1.0)
        gipson = {'team': 'NYJ', 'defensive.defensiveTouchdowns': '1', 'puntReturns.puntReturnTouchdowns': '1', 'receiving.receivingTouchdowns': '0'}
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', gipson), 1.0)
        self.assertEqual(PT.stat('nfl', 'player_anytime_td', dict(WR, **{'kickReturns.kickReturnTouchdowns': '1', 'defensive.defensiveTouchdowns': '1'})), 2.0)
        r = dict(sport='nfl', market='player_anytime_td', line=0.5, side='over', price=3.0)
        PPL.grade(r, laube_real, PT.stat); self.assertEqual(r['won'], 1)

    def test_name_only_record_still_void(self):
        self.assertIsNone(PT.stat('nfl', 'player_rush_yds', {'_name': 'X', 'team': 'JAX'}))

    def test_other_sports_unchanged(self):
        self.assertIsNone(PT.stat('nba', 'player_points', {'rebounds': '5'}))
        self.assertEqual(PT.stat('nba', 'player_threes', {'threePointFieldGoalsMade-threePointFieldGoalsAttempted': '2-7'}), 2.0)
        self.assertIsNone(PT.stat('nhl', 'player_assists', {'forwards.goals': '1'}))

    def test_live_grade_under_wins_on_negative(self):
        r = dict(sport='nfl', market='player_rush_yds', line=2.5, side='under', price=1.9)
        PPL.grade(r, LAWRENCE, PT.stat)
        self.assertEqual((r['won'], r['actual'], r['units']), (1, -1.0, 0.225))
        r = dict(sport='nfl', market='player_rush_yds', line=0.5, side='over', price=1.9)
        PPL.grade(r, WR, PT.stat)
        self.assertEqual((r['won'], r['actual']), (0, 0.0))


class SameGame(unittest.TestCase):
    def _byday(self, games):
        import collections
        B = collections.defaultdict(list)
        for players, start in games:
            st = PT._bts(start); B[st.date().isoformat()].append(({PT.nm(p): {'x': 1} for p in players}, st))
        return B

    def test_neighbouring_day_not_matched(self):
        names = {PT.nm(x) for x in ('OG Anunoby', 'Donovan Mitchell', 'Jalen Brunson')}
        B = self._byday([(['OG Anunoby', 'Donovan Mitchell', 'Jalen Brunson'], '2023-10-27T23:30Z')])
        self.assertIsNone(PT.find_box(B, '2023-10-28T23:30:00Z', names))
        self.assertIsNotNone(PT.find_box(B, '2023-10-28T00:10:00Z', names))       # same game, 40 min apart

    def test_picks_the_game_with_most_names(self):
        names = {PT.nm(x) for x in ('A B', 'C D', 'E F', 'G H')}
        B = self._byday([(['A B', 'C D', 'E F'], '2024-01-01T00:00Z'), (['A B', 'C D', 'E F', 'G H'], '2024-01-01T00:30Z')])
        self.assertEqual(len(PT.find_box(B, '2024-01-01T00:15:00Z', names)), 4)

    def test_live_summary_guard(self):
        d = {'header': {'competitions': [{'date': '2026-12-15T01:00Z'}]}}
        self.assertTrue(PT.summary_same_game(d, '2026-12-15T01:00:00Z'))
        self.assertFalse(PT.summary_same_game(d, '2026-12-16T01:00:00Z'))
        self.assertFalse(PT.summary_same_game({}, '2026-12-16T01:00:00Z'))           # no date: fail closed
        self.assertFalse(PT.summary_same_game({'header': {'competitions': [{'date': 'junk'}]}}, '2026-12-16T01:00:00Z'))
        self.assertTrue(PT.summary_same_game(d, '2026-12-15T01:10:00Z'))            # Odds API start 10 min after ESPN's


class LiveWrongGame(unittest.TestCase):
    def test_every_row_of_a_wrong_date_game_is_left_ungraded_and_noted(self):
        import json, tempfile
        rows = [dict(key=f'k{i}', lane='nba_points_under_gap', sport='nba', market='player_points', player=p, line=20.5, side='under',
                     price=1.9, start='2026-12-16T00:10:00Z', espn='999', flagged='2026-12-15T23:30:00Z') for i, p in enumerate(('A B', 'C D'))]
        with tempfile.TemporaryDirectory() as t:
            path = os.path.join(t, 'l.jsonl')
            open(path, 'w').write(''.join(json.dumps(r) + '\n' for r in rows))
            summ = {'header': {'competitions': [{'date': '2026-12-15T00:00Z', 'status': {'type': {'completed': True}}}]}}
            PPL.run(None, lambda u: summ, 'x', {'nba': ('basketball_nba', '', 'basketball/nba')}, dt.datetime(2026, 12, 17, tzinfo=dt.timezone.utc),
                    None, path=path)
            out = [json.loads(l) for l in open(path)]
        self.assertEqual([r.get('won') for r in out], [None, None])
        self.assertTrue(all('not this game' in r.get('grade_note', '') for r in out))


if __name__ == '__main__':
    unittest.main()

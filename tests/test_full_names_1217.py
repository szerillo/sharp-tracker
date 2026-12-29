"""Sean, Dec 17: full fighter / player names on the board (never 'JOH @ MOR', 'J. Hill' or 'Hill/Rountree').
UFC and tennis board rows built from a schedule entry use the schedule's full names; other sports keep their usual text;
the ' @ ' stays (index.html and the bot split away/home on it)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))

MMA = {'sport': 'mma', 'away': 'YAN', 'home': 'WEL', 'away_team': {'abbr': 'YAN', 'displayName': 'John Yannis', 'shortDisplayName': 'J. Yannis'},
       'home_team': {'abbr': 'WEL', 'displayName': 'Malcolm Wellmaker', 'shortDisplayName': 'M. Wellmaker'}}
TEN = {'sport': 'tennis', 'away': 'NAGEL', 'home': 'COX', 'away_team': {'displayName': 'Arthur Nagel'}, 'home_team': {'displayName': 'Nathan Cox'}}
NBA = {'sport': 'nba', 'away': 'BOS', 'home': 'NYK', 'away_team': {'displayName': 'Boston Celtics'}, 'home_team': {'displayName': 'New York Knicks'}}


class FullNames(unittest.TestCase):
    def test_bet_log_gname(self):
        from sharp import bet_log as BL
        self.assertEqual(BL.gname(MMA), 'John Yannis @ Malcolm Wellmaker')
        self.assertEqual(BL.gname(TEN), 'Arthur Nagel @ Nathan Cox')
        self.assertEqual(BL.gname(NBA), 'BOS @ NYK')                       # team sports unchanged
        self.assertEqual(BL.gname({'sport': 'mma', 'away': 'ABC', 'home': 'DEF'}), 'ABC @ DEF')   # no full name known: never worse
        self.assertEqual(BL.gname({}), '? @ ?')

    def test_stale_live_gm(self):
        from sharp import stale_live as SL
        self.assertEqual(SL._gm(MMA, 'mma'), 'John Yannis @ Malcolm Wellmaker')
        self.assertEqual(SL._gm(NBA, 'nba'), 'BOS @ NYK')

    def test_no_code_pairs_left_in_builder(self):
        src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'sharp', 'bet_log.py')).read()
        self.assertNotIn("game=f\"{e.get('away', '?')} @ {e.get('home', '?')}\"", src)


if __name__ == '__main__':
    unittest.main()

"""12/3: backup finals (sharp/results_backup.py) when ESPN has none. Recorded feed shapes; no network.
Run: python3 -m unittest tests.test_results_backup"""
import datetime as dt, json, os, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import results_backup as RB

UTC = dt.timezone.utc
T = lambda n, d, a, h=None, l=None: {'abbr': a, 'displayName': d, 'shortDisplayName': n, 'name': n, 'location': l or d[: -len(n)].strip()}
SCHED = {   # ESPN-keyed games as in data/<sport>/schedule.json
    '401': dict(start='2026-11-28T02:40Z', home_team=T('Clippers', 'LA Clippers', 'LAC'), away_team=T('Pelicans', 'New Orleans Pelicans', 'NO')),
    '402': dict(start='2026-11-28T00:00Z', home_team=T('Redbirds', 'Illinois State Redbirds', 'ILST'), away_team=T('Broncos', 'Santa Clara Broncos', 'SCU')),
    '403': dict(start='2026-11-28T19:00Z', home_team=T('Bulldogs', 'UNC Asheville Bulldogs', 'UNCA'), away_team=T('Eagles', 'Georgia Southern Eagles', 'GASO')),
    '404': dict(start='2026-11-26T02:38Z', home_team=T('Avalanche', 'Colorado Avalanche', 'COL'), away_team=T('Canadiens', 'Montreal Canadiens', 'MTL')),
}
ODDS = [   # the Odds API /scores shape
    dict(id='a1', commence_time='2026-11-28T02:40:00Z', completed=True, home_team='Los Angeles Clippers', away_team='New Orleans Pelicans',
         scores=[dict(name='Los Angeles Clippers', score='112'), dict(name='New Orleans Pelicans', score='104')]),
    dict(id='a2', commence_time='2026-11-28T00:00:00Z', completed=True, home_team='Santa Clara Broncos', away_team='Illinois St Redbirds',   # neutral: listed the other way
         scores=[dict(name='Santa Clara Broncos', score='70'), dict(name='Illinois St Redbirds', score='75')]),
    dict(id='a3', commence_time='2026-11-28T18:00:00Z', completed=True, home_team='Gardner-Webb Bulldogs', away_team='North Carolina Central Eagles',  # not our game
         scores=[dict(name='Gardner-Webb Bulldogs', score='60'), dict(name='North Carolina Central Eagles', score='61')]),
    dict(id='a4', commence_time='2026-11-28T05:00:00Z', completed=False, home_team='LA Clippers', away_team='New Orleans Pelicans', scores=None),
]
NHL = {'games': [dict(id=2026020400, startTimeUTC='2026-11-26T02:38:00Z', gameState='OFF', periodDescriptor=dict(number=3, periodType='REG'),
                      homeTeam=dict(abbrev='COL', name={'default': 'Avalanche'}, score=4), awayTeam=dict(abbrev='MTL', name={'default': 'Canadiens'}, score=2),
                      goals=[dict(periodDescriptor=dict(number=1), teamAbbrev={'default': 'COL'}), dict(periodDescriptor=dict(number=1), teamAbbrev={'default': 'MTL'}),
                             dict(periodDescriptor=dict(number=2), teamAbbrev={'default': 'COL'})])]}


class Backup(unittest.TestCase):
    def test_match_names_spelled_differently(self):
        self.assertEqual(RB.match(SCHED, 'Los Angeles Clippers', 'New Orleans Pelicans', '2026-11-28T02:40:00Z'), ('401', False))
        self.assertEqual(RB.match(SCHED, 'Santa Clara Broncos', 'Illinois St Redbirds', '2026-11-28T00:00:00Z'), ('402', True))   # swapped
        self.assertEqual(RB.match(SCHED, 'Colorado Avalanche', 'Montréal Canadiens', '2026-11-26T02:38:00Z'), ('404', False))      # accent

    def test_same_nicknames_other_schools_never_match(self):
        # NC Central Eagles @ Gardner-Webb Bulldogs (18:00) must not take Georgia Southern Eagles @ UNC Asheville Bulldogs (19:00)
        self.assertEqual(RB.match(SCHED, 'Gardner-Webb Bulldogs', 'North Carolina Central Eagles', '2026-11-28T18:00:00Z'), (None, None))
        self.assertEqual(RB.match(SCHED, 'LA Clippers', 'New Orleans Pelicans', '2026-11-29T02:40:00Z'), (None, None))           # a day off

    def test_ambiguous_claims_are_dropped(self):
        G = [dict(home='LA Clippers', away='New Orleans Pelicans', start='2026-11-28T02:40:00Z', home_score=1, away_score=0, src_id='x'),
             dict(home='Los Angeles Clippers', away='New Orleans Pelicans', start='2026-11-28T03:00:00Z', home_score=0, away_score=1, src_id='y')]
        self.assertEqual(RB.mapped(SCHED, G), {})

    def test_fill_from_odds_api_swaps_scores_back_and_skips_unfinished(self):
        have = {}; events = [('401', '2026-11-28T02:40Z', 'nba'), ('402', '2026-11-28T00:00Z', 'cbb'), ('403', '2026-11-28T19:00Z', 'cbb')]
        now = dt.datetime(2026, 11, 28, 12, tzinfo=UTC)
        with mock.patch.object(RB, 'schedule', return_value=SCHED), mock.patch.object(RB, 'get', return_value=ODDS):
            rows = {r['event_id']: r for r in RB.fill(have, events, now=now, key='k', after_h=6)}
        self.assertEqual(set(rows), {'401', '402'})                                       # 403 had no backup game: stays pending
        self.assertEqual((rows['401']['home_score'], rows['401']['away_score'], rows['401']['source']), (112, 104, 'oddsapi'))
        self.assertEqual((rows['402']['home_score'], rows['402']['away_score']), (75, 70))   # ESPN home = Illinois State
        self.assertIsNone(rows['401']['f5_home'])

    def test_fill_waits_for_espn_first(self):
        events = [('401', '2026-11-28T02:40Z', 'nba')]
        with mock.patch.object(RB, 'schedule', return_value=SCHED), mock.patch.object(RB, 'get', return_value=ODDS) as g:
            self.assertEqual(RB.fill({}, events, now=dt.datetime(2026, 11, 28, 5, tzinfo=UTC), key='k'), [])        # under 6 hours
            self.assertEqual(RB.fill({'401': dict(status='final')}, events, now=dt.datetime(2026, 11, 28, 12, tzinfo=UTC), key='k'), [])
            self.assertEqual(g.call_count, 0)                                             # no credits spent when nothing is missing

    def test_nhl_official_feed(self):
        with mock.patch.object(RB, 'get', return_value=NHL):
            g = RB.nhl_day(dt.date(2026, 11, 25))[0]
        self.assertEqual((g['home'], g['home_score'], g['away_score'], g['p1_home'], g['p1_away']), ('Avalanche', 4, 2, 1, 1))
        eid, sw = RB.match(SCHED, g['home'], g['away'], g['start'])
        self.assertEqual((eid, sw), ('404', False))

    def test_grades_full_game_markets_like_the_tracker_and_leaves_the_rest(self):
        r = dict(home_score=112, away_score=104)
        cases = [(dict(market='ml', side='home'), 1), (dict(market='ml', side='away'), 0), (dict(market='spread', side='home', line=-8), 0.5),
                 (dict(market='spread', side='away', line=7.5), 0), (dict(market='total', side='under', line=215.5), 0),
                 (dict(market='total', side='over', line=215.5), 1), (dict(market='1h_total', side='over', line=110), None),
                 (dict(market='1p_spread', side='away', line=0.5), None), (dict(market='prop_saves', side='under', line=25.5), None)]
        for b, want in cases: self.assertEqual(RB.grade(b, r), want, b)

    def test_key_never_printed(self):
        with mock.patch('urllib.request.urlopen', side_effect=__import__('urllib.error').error.HTTPError('https://api.the-odds-api.com/v4/x?apiKey=SECRET', 401, 'no', {}, None)), \
             mock.patch('builtins.print') as p:
            self.assertIsNone(RB.get('https://api.the-odds-api.com/v4/sports/x/scores/?daysFrom=3&apiKey=SECRET'))
        self.assertNotIn('SECRET', ' '.join(str(c) for c in p.call_args_list))


if __name__ == '__main__':
    unittest.main()

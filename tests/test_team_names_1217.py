"""12/17 (Sean): Odds API vs ESPN team names (sharp/team_names.py). 'Los Angeles Clippers' (Odds API) vs 'LA Clippers' (ESPN) left live prop
rows with no ESPN id, so they were never graded (Jared McCain threes under, Nov 14). Rows logged without an id retry the lookup at grading."""
import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import team_names as TN
from sharp.props_test import nm


def sched(games):
    return {k: dict(event_id=k, start=st, home_team=dict(id='1', displayName=h), away_team=dict(id='2', displayName=a)) for k, (st, a, h) in games.items()}


class Table(unittest.TestCase):
    def test_known_pairs(self):
        self.assertEqual(TN.espn_name('nba', 'Los Angeles Clippers'), nm('LA Clippers'))
        self.assertEqual(TN.espn_name('nba', 'LA Clippers'), nm('LA Clippers'))          # ESPN names pass through
        self.assertEqual(TN.espn_name('nba', 'Los Angeles Lakers'), nm('Los Angeles Lakers'))
        self.assertEqual(TN.espn_name('cbb', 'Michigan St Spartans'), nm('Michigan State Spartans'))
        self.assertEqual(TN.espn_name('cbb', 'UMKC Kangaroos'), nm('Kansas City Roos'))
        self.assertEqual(TN.espn_name('cfb', 'Southern Mississippi Golden Eagles'), nm('Southern Miss Golden Eagles'))
        self.assertEqual(TN.espn_name('nfl', 'Los Angeles Rams'), nm('Los Angeles Rams'))  # NFL/NHL: no mismatch found

    def test_table_is_consistent(self):
        for sp, T in TN.ODDS_TO_ESPN.items():
            targets = {nm(v) for v in T.values()}
            for k in T:
                self.assertNotIn(nm(k), targets - {nm(T[k])}, f'{sp} {k} is another alias target')
                self.assertNotEqual(nm(k), nm(T[k]), f'{sp} {k} maps to itself')

    def test_custom_normaliser_kept_for_unknown_names(self):
        f = lambda s: (s or '').upper()
        self.assertEqual(TN.espn_name('nba', 'Boston Celtics', f), 'BOSTON CELTICS')
        self.assertEqual(TN.espn_name('nba', 'Los Angeles Clippers', f), 'LA CLIPPERS')


class EspnEvent(unittest.TestCase):
    def _root(self, t, sp, games):
        os.makedirs(os.path.join(t, 'data', sp), exist_ok=True)
        json.dump(sched(games), open(os.path.join(t, 'data', sp, 'schedule.json'), 'w'))

    def test_props_live_and_curve_live_find_the_clippers_game(self):
        from sharp import props_live as PL, curve_live as CL
        st = dt.datetime(2026, 11, 14, 3, 40, tzinfo=dt.timezone.utc)
        with tempfile.TemporaryDirectory() as t:
            self._root(t, 'nba', {'401909304': ('2026-11-14T03:30Z', 'Oklahoma City Thunder', 'LA Clippers')})
            self._root(t, 'cbb', {'401909697': ('2026-11-18T00:00Z', 'Ball State Cardinals', 'Florida State Seminoles')})
            old = PL.ROOT, CL.ROOT
            PL.ROOT = CL.ROOT = t
            try:
                self.assertEqual(PL.espn_event('nba', 'Los Angeles Clippers', 'Oklahoma City Thunder', st), '401909304')
                self.assertEqual(CL.espn_event('nba', 'Los Angeles Clippers', 'Oklahoma City Thunder', st), '401909304')
                self.assertEqual(CL.espn_event('cbb', 'Florida St Seminoles', 'Ball State Cardinals', dt.datetime(2026, 11, 18, tzinfo=dt.timezone.utc)), '401909697')
                # home and away swapped (a neutral-site bowl listed the other way round) stays unmatched: grading by side would flip
                self.assertIsNone(PL.espn_event('nba', 'Oklahoma City Thunder', 'Los Angeles Clippers', st))
            finally:
                PL.ROOT, CL.ROOT = old

    def test_paper_lanes_retry_missing_espn_id_at_grading(self):
        from sharp import props_paper_lanes as PPL
        row = dict(key='k', lane='nba_points_under_gap', sport='nba', market='player_points', player='Jabari Smith Jr', line=13.5, side='under',
                   price=1.9, start='2026-12-11T03:40:00Z', game='Houston Rockets @ Los Angeles Clippers', espn=None, flagged='2026-12-11T03:00:00Z')
        calls = []

        def espn_event(sp, home, away, start):
            calls.append((sp, home, away)); return '401937117'
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'l.jsonl'); open(p, 'w').write(json.dumps(row) + '\n')
            PPL.run(None, lambda u: None, 'x', {'nba': ('basketball_nba', '', 'basketball/nba')}, dt.datetime(2026, 12, 17, tzinfo=dt.timezone.utc),
                    espn_event, path=p)
            out = json.loads(open(p).read())
        self.assertEqual(calls, [('nba', 'Los Angeles Clippers', 'Houston Rockets')])
        self.assertEqual(out['espn'], '401937117')


if __name__ == '__main__':
    unittest.main()

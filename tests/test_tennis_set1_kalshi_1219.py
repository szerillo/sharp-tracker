"""12/19 (Sean: "are the records updating for the Challenger set 1 bets?"): Challenger / ITF first-set paper rows are graded from Kalshi's
set-1 settlements (sharp/tennis_kalshi_results.set1_side), and the Flashscore listing reader no longer strands rows with no listed time.
Run: python3 -m unittest tests.test_tennis_set1_kalshi_1219"""
import os, sys, unittest, datetime as dt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'loggers'))
import sharp.tennis_kalshi_results as KR
import flashscore_tennis as F

# real Kalshi set-1 settlements (KXATPCHALLENGERSETWINNER, read 12/19)
K1 = {
    'KXATPCHALLENGERSETWINNER-26DEC18AMBFER-1': dict(series='KXATPCHALLENGERSETWINNER', time='2026-12-18T15:10:00Z',
                                                    players={'Luciano Emanuel Ambrogi': 'no', 'Bruno Fernandez': 'yes'}, winner='Bruno Fernandez'),
    'KXATPCHALLENGERSETWINNER-26DEC09KOUBAS-1': dict(series='KXATPCHALLENGERSETWINNER', time='2026-12-09T14:30:00Z',
                                                    players={'Moise Kouame': 'yes', 'Pierluigi Basile': 'no'}, winner='Moise Kouame'),
    'KXATPCHALLENGERSETWINNER-26DEC10XXXYYY-1': dict(series='KXATPCHALLENGERSETWINNER', time='2026-12-10T14:30:00Z',
                                                    players={'Player One': 'scalar', 'Player Two': 'scalar'}, winner=None),
}


class Set1(unittest.TestCase):
    def test_home_and_away_side(self):
        # paper row: Ambrogi (home, the favourite) vs Fernandez, start 14:00Z -> Fernandez won set 1 -> 'p2' -> the pick lost
        self.assertEqual(KR.set1_side('Luciano Emanuel Ambrogi', 'Bruno Fernandez', '2026-12-18T14:00:00Z', K1), 'p2')
        self.assertEqual(KR.set1_side('Bruno Fernandez', 'Luciano Emanuel Ambrogi', '2026-12-18T14:00:00Z', K1), 'p1')

    def test_na_suffix_name(self):
        self.assertEqual(KR.set1_side('Moise Kouame N/A', 'Pierluigi Basile', '2026-12-09T14:00:00Z', K1), 'p1')

    def test_scalar_and_far_dates_do_not_grade(self):
        self.assertIsNone(KR.set1_side('Player One', 'Player Two', '2026-12-10T14:00:00Z', K1))        # not played: no grade from set 1
        self.assertIsNone(KR.set1_side('Bruno Fernandez', 'Luciano Emanuel Ambrogi', '2026-12-01T14:00:00Z', K1))   # 17 days away

    def test_half_scalar_does_not_grade(self):
        K = {'E-1': dict(series='KXATPCHALLENGERSETWINNER', time='2026-12-10T14:30:00Z', players={'Player One': 'yes', 'Player Two': 'scalar'}, winner=None)}
        self.assertIsNone(KR.set1_side('Player One', 'Player Two', '2026-12-10T14:00:00Z', K))

    def test_backfill_retries_a_series_that_failed(self):
        import json, tempfile
        d = tempfile.mkdtemp(); old_out, old_get = KR.OUT, KR.get; KR.OUT = os.path.join(d, 'k.json'); calls = []
        def fake(u, fail=()):
            calls.append(u); s = u.split('series_ticker=')[1].split('&')[0]
            if s in fail: return None
            return dict(markets=[], cursor='')
        try:
            KR.get = lambda u: fake(u, fail=('KXATPCHALLENGERSETWINNER',)); KR.build()
            D = json.load(open(KR.OUT)); self.assertNotIn('KXATPCHALLENGERSETWINNER', D['set1_series_done']); self.assertIn('KXATPSETWINNER', D['set1_series_done'])
            calls.clear(); KR.get = fake; KR.build()
            first = int(dt.datetime.fromisoformat(KR.FIRST).replace(tzinfo=dt.timezone.utc).timestamp())
            u = next(c for c in calls if 'KXATPCHALLENGERSETWINNER' in c); self.assertIn(f'min_close_ts={first}', u)     # the failed one restarts from FIRST
            u = next(c for c in calls if 'series_ticker=KXATPSETWINNER' in c); self.assertNotIn(f'min_close_ts={first}', u)
        finally: KR.OUT, KR.get = old_out, old_get

    def test_grader_reads_kalshi_set1_before_flashscore(self):
        src = open(os.path.join(ROOT, 'sharp', 'tennis_watch.py')).read()
        i_k, i_f, i_dump = src.index('KR.set1_side('), src.index('FSR.first_set_side('), src.index("'fs_graded.json'")
        self.assertLess(src.index('KSET1 = KR.load_set1()'), i_k); self.assertLess(i_k, i_f); self.assertLess(i_f, i_dump)

    def test_level_map_has_lower_set_series(self):
        import sharp.lane_tiers as LT
        for s, lv in (('KXATPCHALLENGERSETWINNER', 'Challenger'), ('KXWTACHALLENGERSETWINNER', 'Challenger'), ('KXITFWSETWINNER', 'ITF')):
            self.assertEqual(LT.K_SERIES[s], lv)
        self.assertEqual(LT.K_SERIES['KXATPSETWINNER'], 'ATP main')


class FlashscoreListing(unittest.TestCase):
    def test_row_with_no_time_falls_back_to_first_seen(self):
        # the 12/17 redesign: listing rows read with no time and no live flag were never targeted (499 stranded rows)
        L = dict(at='2026-12-18T10:43:00Z', rows=[dict(mid='0GsA9hHc', url='https://www.flashscore.com/match/tennis/a/?mid=0GsA9hHc', home='Kicker N.',
                 away='De La Fuente S.', header='Blumenau (Brazil), clay CHALLENGER MEN - SINGLES:', cls='event__match event__match--scheduled', time='')])
        M = {}
        self.assertEqual(F.merge(L, M, dt.datetime(2026, 12, 18, 11, 0, tzinfo=dt.timezone.utc)), [])           # 17 min after listing: not yet
        # listed as scheduled: wait SCHED_FALLBACK_H (10 h) so the reads are not spent before the match is played
        self.assertEqual(F.merge(dict(L, rows=[]), M, dt.datetime(2026, 12, 18, 13, 30, tzinfo=dt.timezone.utc)), [])
        T = F.merge(dict(L, rows=[]), M, dt.datetime(2026, 12, 18, 20, 45, tzinfo=dt.timezone.utc))
        self.assertEqual([t['mid'] for t in T], ['0GsA9hHc'])

    def test_finished_row_with_no_time_is_read_soon(self):
        L = dict(at='2026-12-18T10:43:00Z', rows=[dict(mid='zzz', url='u', home='A B.', away='C D.', header='X CHALLENGER MEN - SINGLES:',
                 cls='event__match', time='')])
        M = {}; F.merge(L, M, dt.datetime(2026, 12, 18, 10, 44, tzinfo=dt.timezone.utc))
        self.assertEqual([t['mid'] for t in F.merge(dict(L, rows=[]), M, dt.datetime(2026, 12, 18, 13, 30, tzinfo=dt.timezone.utc))], ['zzz'])

    def test_redesign_time_text_parses(self):
        self.assertEqual(F.listing_start('06:45FRO', '2026-12-19T09:00:00Z'), '2026-12-19T11:45:00Z')

    def test_blank_listing_fails_loud(self):
        import json, tempfile
        d = tempfile.mkdtemp(); lp = os.path.join(d, 'l.json')
        json.dump(dict(at='2026-12-19T09:00:00Z', rows=[dict(mid=f'm{i}', url='u', home='', away='', header='', cls='event__match', time='') for i in range(25)]), open(lp, 'w'))
        old = (F.MATCHES, F.RESULTS); F.MATCHES = os.path.join(d, 'm.json'); F.RESULTS = os.path.join(d, 'r.jsonl')
        try: self.assertEqual(F.main(['merge', lp, os.path.join(d, 't.json')]), 5)
        finally: F.MATCHES, F.RESULTS = old


if __name__ == '__main__':
    unittest.main()

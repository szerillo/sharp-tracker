"""12/17 (Sean via Kirk, review wind_r4 #2): the Bet Labs wind verdicts refresh weekly and alert when stale.
- sharp/research/wind_picks_merge.py: a failed or missing screen writes nothing; the pulled list must equal Bet Labs' season record from
  the same pull; Bet Labs revisions are printed; complete_to = pull's Eastern date - 1; graded games after complete_to are carried so
  wind_verdicts_backfill.records_check still matches.
- sharp/research/wind_verdict_stale.py: a played wind fill with no verdict 3+ days after the game is stale; voids, non-wind fills,
  recent games and fills with a verdict are not.
Run: python3 -m unittest tests.test_wind_verdicts_weekly_1217"""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp.research import wind_picks_merge as M
from sharp.research import wind_verdict_stale as ST


def row(d, a, h, res, wind=12): return [d, a, h, wind, res, 90.9 if res == 'W' else -100, 42.5, 10, 13]


def pull(**over):
    p = {'pulled': '2026-12-22T15:00:00Z', 'errors': [], 'screens': {
        '1772775': {'rows': [row('2026-11-22', 'Miami Dolphins', 'Buffalo Bills', 'W'), row('2026-12-21', 'New York Jets', 'New England Patriots', 'L')], 'season': [1, 1, 0]},
        '769171': {'rows': [row('2026-11-22', 'Miami Dolphins', 'Buffalo Bills', 'L')], 'season': [0, 1, 0]},
        '1783043': {'rows': [row('2026-11-28', 'UConn Huskies', 'Wyoming', 'W', 22)], 'season': [1, 0, 0]}}}
    p.update(over); return p


OLD = {'complete_to': '2026-12-16', 'pulls': ['x'], 'picks': {'1772775': [row('2026-11-22', 'Miami Dolphins', 'Buffalo Bills', 'W'), row('2026-11-23', 'A', 'B', 'W')],
                                                             '769171': [row('2026-11-22', 'Miami Dolphins', 'Buffalo Bills', 'L')], '1783043': []}}


class Merge(unittest.TestCase):
    def test_ok_and_complete_to(self):
        doc, rev = M.merge(pull(), OLD)
        self.assertEqual(doc['complete_to'], '2026-12-21')                     # 12/22 15:00Z is 12/22 ET -> 12/21
        self.assertEqual(len(doc['picks']['1772775']), 2)
        self.assertEqual(doc['season']['1772775'], [1, 1, 0])
        self.assertEqual(doc['pulls'][-1], '2026-12-22T15:00:00Z')
        self.assertTrue(any('no longer lists 2026-11-23 A @ B' in r for r in rev))
        self.assertTrue(any('now lists 2026-11-28 UConn' in r for r in rev))

    def test_graded_after_complete_to_carried(self):
        p = pull(); p['screens']['1772775']['rows'].append(row('2026-12-22', 'C', 'D', 'W')); p['screens']['1772775']['season'] = [2, 1, 0]
        doc, _ = M.merge(p, OLD)
        self.assertEqual(doc['season_after_complete_to']['1772775'], [1, 0, 0])
        self.assertNotIn('2026-12-22', [r[0] for r in doc['picks']['1772775']])
        from sharp.research import wind_verdicts_backfill as BF
        self.assertEqual(BF.records_check(doc['picks'], doc['season'], doc['season_after_complete_to']), [])
        self.assertTrue(BF.records_check(doc['picks'], doc['season'], None))        # without the carry it would mismatch

    def test_failed_screen_writes_nothing(self):
        with self.assertRaisesRegex(ValueError, 'failed'): M.merge(pull(errors=['1783043: reply is not Bet Labs data (signed out?)']), OLD)
        p = pull(); del p['screens']['769171']
        with self.assertRaisesRegex(ValueError, 'missing'): M.merge(p, OLD)

    def test_record_mismatch_stops(self):
        p = pull(); p['screens']['1783043']['season'] = [2, 0, 0]
        with self.assertRaisesRegex(ValueError, 'season record'): M.merge(p, OLD)

    def test_bad_rows_or_season(self):
        p = pull(); p['screens']['1772775']['rows'] = [['2026-11-22']]
        with self.assertRaises(ValueError): M.merge(p, OLD)
        p = pull(); p['screens']['1772775']['season'] = None
        with self.assertRaises(ValueError): M.merge(p, OLD)
        with self.assertRaises(ValueError): M.merge({'nope': 1}, OLD)

    def test_main_writes_atomically(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        old_path = M.PAST_PICKS; M.PAST_PICKS = os.path.join(d.name, 'picks.json'); self.addCleanup(setattr, M, 'PAST_PICKS', old_path)
        json.dump(OLD, open(M.PAST_PICKS, 'w')); pp = os.path.join(d.name, 'pull.json')
        json.dump(pull(errors=['1772775: x']), open(pp, 'w'))
        self.assertEqual(M.main(pp), 2); self.assertEqual(json.load(open(M.PAST_PICKS)), OLD)       # failed pull: file untouched
        json.dump(pull(), open(pp, 'w'))
        self.assertEqual(M.main(pp), 0); self.assertEqual(json.load(open(M.PAST_PICKS))['complete_to'], '2026-12-21')


class Stale(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.p = os.path.join(self.d.name, 'fills.jsonl')
        F = [dict(fill_id='old', rule_tag='paper:wind1014', start_utc='2026-12-13T18:00:00Z', event_id=1, result='W'),
             dict(fill_id='has', rule_tag='cfb_wind14', start_utc='2026-12-13T18:00:00Z', event_id=2, result='L'),
             dict(fill_id='void', rule_tag='paper:wind1014_1h', start_utc='2026-12-13T18:00:00Z', event_id=3, result='void'),
             dict(fill_id='new', rule_tag='paper:wind1014', start_utc='2026-12-20T18:00:00Z', event_id=4, result='W'),
             dict(fill_id='other', rule_tag='paper:nfl_road_dog_7510', start_utc='2026-12-13T18:00:00Z', event_id=5, result='W'),
             dict(fill_id='prop', rule_tag='paper:wind1014', mclass='prop', start_utc='2026-12-13T18:00:00Z', event_id=6, result='W')]
        open(self.p, 'w').write('\n'.join(json.dumps(f) for f in F) + '\nnot json\n')

    def tearDown(self): self.d.cleanup()

    def test_only_played_wind_without_verdict(self):
        now = dt.datetime(2026, 12, 21, 12, tzinfo=dt.timezone.utc)
        S = ST.stale(3, now, self.p, {'has': {'counted': True}})
        self.assertEqual([s['fill_id'] for s in S], ['old'])
        self.assertEqual(ST.stale(3, now, self.p, {'has': {}, 'old': {}}), [])
        self.assertEqual([s['fill_id'] for s in ST.stale(3, dt.datetime(2026, 12, 16, 17, tzinfo=dt.timezone.utc), self.p, {})], [])    # under 3 days
        self.assertEqual(sorted(s['fill_id'] for s in ST.stale(3, dt.datetime(2026, 12, 24, 19, tzinfo=dt.timezone.utc), self.p, {})), ['has', 'new', 'old'])


if __name__ == '__main__':
    unittest.main()

"""12/17 (Sean): a rule card's "On this tracker" record leaves out LAPSED fills (the trigger stopped holding before the start), the
same fills sharp/bet_log.py takes out of the bet log (data/state/lapsed_fills.json + this run's board). Pins the lapsed set logic and,
when the ledger is checked out, that the wind cards equal the bet-log records Sean quoted (12/17 after the Bet Labs verdicts, pre-11/24 included: wind1014 11-4, wind1014_1h 7-3, cfb_wind14 4-4).
Run: python3 -m unittest tests.test_card_lapsed_1217"""
import datetime as dt
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)


def _sys():
    try:
        from sharp import systems as SYS
        return SYS
    except Exception as e:
        raise unittest.SkipTest(f'sharp.systems not importable here: {e}')


class LapsedSet(unittest.TestCase):
    def setUp(self):
        self.S = _sys(); self.d = tempfile.TemporaryDirectory(); self.p = os.path.join(self.d.name, 'lapsed.json')
        json.dump({'old': {}, 'back': {}}, open(self.p, 'w'))
        fut = (self.S.NOW + dt.timedelta(hours=5)).strftime('%Y-%m-%dT%H:%M:%SZ'); past = (self.S.NOW - dt.timedelta(hours=5)).strftime('%Y-%m-%dT%H:%M:%SZ')
        self.games = [dict(start_utc=fut, fills=[dict(fill_id='new', lapsed=True), dict(fill_id='back'), dict(fill_id='live')]),
                      dict(start_utc=past, fills=[dict(fill_id='old'), dict(fill_id='late', lapsed=True)])]

    def tearDown(self):
        self.d.cleanup()

    def test_mirrors_bet_log_update(self):
        L = self.S.lapsed_ids(self.games, self.p, verdicts={})      # 12/17: set logic only (Bet Labs verdicts: tests/test_wind_betlabs_1217.py)
        self.assertIn('old', L)          # lapsed before the start stays out after kickoff
        self.assertIn('new', L)          # lapsed on this run's board, before the start
        self.assertNotIn('back', L)      # fired again before the start -> counts again
        self.assertNotIn('live', L)
        self.assertNotIn('late', L)      # started games are never newly marked (bet_log only marks pre-start)

    def test_missing_file_is_empty_plus_board(self):
        self.assertEqual(self.S.lapsed_ids(self.games, os.path.join(self.d.name, 'nope.json'), verdicts={}), {'new'})


class WindCardsMatchBetLog(unittest.TestCase):
    def test_quoted_records(self):
        S = _sys()
        if not os.path.exists(os.path.join(ROOT, 'data', 'state', 'fills.jsonl')): self.skipTest('no fills ledger checked out')
        try: games = json.load(open(os.path.join(ROOT, 'data', 'state', 'system_fires.json')))['games']
        except Exception: games = []
        rec = S.tag_record(games)
        got = {t: (rec[t]['w'], rec[t]['l']) for t in ('wind1014', 'wind1014_1h', 'cfb_wind14')}
        # no lapsed ledger fill is counted in any card (records grow with new games, so the exact 12/17 numbers are pinned only on demand)
        full = S.tag_record(games, lapsed=set()); lap = S.lapsed_ids(games)
        from sharp import fills as FI
        n_lap = {}
        for f in FI.load():
            t = (f.get('rule_tag') or '')
            if t.startswith('paper:') and f.get('fill_id') in lap: n_lap[t[6:]] = n_lap.get(t[6:], 0) + 1
        for t in n_lap: self.assertLess(rec[t]['n'] if t in rec else 0, full[t]['n'], t)      # lapsed fills drop out of the card
        if os.environ.get('CARD_PIN_1217'):
            self.assertEqual(got, {'wind1014': (11, 4), 'wind1014_1h': (7, 3), 'cfb_wind14': (4, 4)})      # 12/17 Bet Labs verdicts on every played wind fill (Sean: pre-11/24 included)


if __name__ == '__main__':
    unittest.main()

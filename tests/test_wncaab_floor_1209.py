"""12/9 bet-sprint: loggers/wncaab_live.py no longer deadlocks on a stale stored credit count under FLOOR (no pull since 11/21)."""
import json, os, sys, tempfile, unittest
from unittest import mock
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from loggers import wncaab_live as W


class Floor(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.state = os.path.join(self.d, 'state.json')
        json.dump(dict(last_pull='2026-11-21T17:21:57Z', remaining=2949682, last_cost=1), open(self.state, 'w'))

    def run_pull(self, live):
        calls = []
        def urlopen(req, timeout=None): calls.append(req.full_url if hasattr(req, 'full_url') else req); raise OSError('no network in test')
        with mock.patch.object(W, 'STATE', self.state), mock.patch.dict(os.environ, {'ODDS_API_KEY': 'k'}), \
             mock.patch.object(W, 'credits_now', return_value=live), mock.patch.object(W.urllib.request, 'urlopen', urlopen), mock.patch.object(W.time, 'sleep'):
            out = W.pull()
        return out, calls

    def test_stale_low_count_refreshed_and_pull_attempted(self):
        out, calls = self.run_pull(14_970_341)
        self.assertIsNone(out)                                       # network refused in the test -> 'unreachable'
        self.assertEqual(len(calls), 3)                              # but the odds pull WAS attempted (3 tries), not skipped at the floor

    def test_still_under_floor_skips(self):
        out, calls = self.run_pull(1_000)
        self.assertIsNone(out); self.assertEqual(calls, [])

    def test_probe_failure_skips(self):
        out, calls = self.run_pull(None)
        self.assertIsNone(out); self.assertEqual(calls, [])


if __name__ == '__main__':
    unittest.main()

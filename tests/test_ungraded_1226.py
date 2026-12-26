"""12/26: every finished bet gets a result or a written reason, and the board audit says so when one does not.
Run: python3 -m unittest tests.test_ungraded_1226"""
import datetime as dt, json, os, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import audit as A, mma_steam as M

NOW = dt.datetime(2026, 12, 26, 9, 0, tzinfo=dt.timezone.utc)
OLD, NEW = '2026-12-20T18:00:00Z', '2026-12-25T18:00:00Z'      # 135 hours and 15 hours before NOW


def row(i='s:1', **k): return dict(dict(id=i, rule='wind1014', game='BAL @ PIT', start=OLD, won=None, board_status='bet', in_record=True), **k)
def ids(rows=(), placed=()): return [i for i, _, _ in A.ungraded(dict(rows=list(rows), placed=dict(rows=list(placed))), NOW)]


class Ungraded(unittest.TestCase):
    def test_a_finished_bet_with_no_result_is_named(self):
        self.assertEqual(ids([row(), row('s:2', won=0), row('s:3', won=0.5), row('s:4', start=NEW)]), ['s:1'])

    def test_a_row_left_out_by_rule_is_not_a_missing_grade(self):
        self.assertEqual(ids([row(excluded='lapsed: Bet Labs did not count this game', won_raw=1)]), [])

    def test_paper_rows_outside_the_record_are_quiet_but_record_rows_are_not(self):
        self.assertEqual(ids([row(board_status='paper', in_record=False), row('p:2', board_status='paper')]), ['p:2'])

    def test_the_24_hours_start_after_the_game(self):
        self.assertEqual(ids([row(start='2026-12-25T05:30:00Z')]), [])        # 27.5 hours after the start
        self.assertEqual(ids([row(start='2026-12-25T04:30Z')]), ['s:1'])      # 28.5 hours, short time format

    def test_no_readable_start_is_never_skipped(self):
        self.assertEqual(ids([row(start=None, flagged=OLD), row('s:2', start='soon', flagged=None)]), ['s:1', 's:2'])

    def test_our_own_fills(self):
        f = lambda i, **k: dict(dict(id=i, game='x', market='total', start=OLD, won=None, match='s:1'), **k)
        lapsed, void = row(excluded='lapsed: x'), row('t:1', excluded='void: the match was not played as listed')
        self.assertEqual(ids([lapsed, void], [f('f:1'), f('f:2', won=1), f('f:3', match='t:1'), f('f:4', match='gone')]), ['f:1', 'f:4'])   # a lapsed bet we hold still pays

    def test_checked_by_hand_rows_are_quiet(self):
        self.assertEqual(ids([row(next(iter(A.NO_RESULT)))]), [])

    def test_a_fill_on_an_open_row_is_not_a_second_alert(self):
        self.assertEqual(ids([row()], [dict(id='f:1', game='x', market='total', start=OLD, won=None, match='s:1')]), ['s:1'])

    def test_each_row_alerts_once_ever(self):
        N = 'every finished bet is graded'; o = dict(name='other', ok=False); state = [{}]
        def run(*i, main=None):
            c = dict(name=N, ok=not i, ids=list(i)); out = A.newly_failing([c, dict(o)], state[0], main); state[0] = dict(checks=[c, o])
            return [x.get('new') for x in out if x['name'] == N]
        self.assertEqual([run('a'), run('a'), run('a', 'b'), run('b')], [[['a']], [], [['b']], []])      # only the new row is named
        self.assertEqual([run(), run('a', 'b')], [[], []])                      # gone from the bet log and back (Dec 13-17): no repeat
        state[0] = {}
        self.assertEqual(run('a', main=dict(checks=[dict(name=N, ok=False, ids=['a'])])), [])            # another job sent it since our checkout

    def test_a_bad_row_never_stops_the_other_checks(self):
        c = self.audit(dict(built='x', rows=[row(sport='nfl')], placed=dict(rows=[None])))[0]
        self.assertIn('could not read', [x for x in c if x['name'] == 'every finished bet is graded'][0]['detail'])

    def audit(self, *logs):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data/state')); sent = []; out = os.path.join(d, 'data/state/audit.json')
        with mock.patch.multiple(A, ROOT=d, SD=os.path.join(d, 'data/state'), OUT=out, NOW=NOW, ACTIVE=False), mock.patch.dict(os.environ, NTFY_TOPIC='t'), \
                mock.patch.dict(sys.modules, ledger_watch=mock.Mock(check=lambda: {})), \
                mock.patch.object(A.urllib.request, 'urlopen', lambda r, timeout: sent.append(r.data.decode())):      # no real git fetch or phone
            for b in logs:
                json.dump(b, open(os.path.join(d, 'data/state/bet_log.json'), 'w')); A.main()
        return json.load(open(out))['checks'], sent

    def test_the_whole_audit_reports_and_alerts_once(self):
        L = dict(built='2026-12-26T08:50:00Z', rows=[row(sport='nfl')]); checks, sent = self.audit(L, L, dict(L, rows=[]), L)
        c = [x for x in checks if x['name'] == 'every finished bet is graded'][0]
        self.assertEqual((c['ok'], c['level'], c['ids']), (False, 'error', ['s:1']))
        self.assertEqual(sum('every finished bet is graded' in s for s in sent), 1)


class MmaOneWordName(unittest.TestCase):
    def grade(self, hist, **k):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data/state')); p = lambda *x: os.path.join(d, *x)
        json.dump(dict(mma=hist), open(p('data/state/hist_schedule.json'), 'w'))
        json.dump({}, open(p('schedule.json'), 'w'))
        bet = dict(dict(key='k', ts='2026-11-14T16:59:57Z', start='2026-11-14T22:45:00Z', fav_name='Juan Diaz', dog_name='Heili Alateng', venue='fanduel', price=0.8, espn=None, espn_side=None), **k)
        open(p('paper'), 'w').write(json.dumps(bet) + '\n')
        with mock.patch.multiple(M, ROOT=d, MD=d, PAPER=p('paper'), GRADED=p('graded'), OUT=p('out'), OPEN=p('open'), snapshot=lambda: None, ticks_latest=lambda: ({}, {})): M.main()
        return [g['won'] for g in json.load(open(p('graded')))]

    H = dict(start='2026-11-14T22:00Z', p1='Alatengheili', p2='Juan Diaz', winner='Juan Diaz')

    def test_graded_when_espn_writes_the_name_as_one_word(self):
        self.assertEqual(self.grade({'1': self.H}), [True])
        self.assertEqual(self.grade({'1': dict(self.H, winner='Alatengheili')}), [False])

    def test_not_graded_from_another_card_another_opponent_or_two_fights(self):
        self.assertEqual(self.grade({'1': dict(self.H, start='2026-09-26T21:00Z')}), [])
        self.assertEqual(self.grade({'1': dict(self.H, p1='Adrian Yanez')}), [])
        self.assertEqual(self.grade({'1': self.H, '2': self.H}), [])
        self.assertEqual(self.grade({'1': dict(self.H, winner=None)}), [])

    def test_flagging_still_uses_the_old_match(self):
        self.assertFalse(M.same('Heili Alateng', 'Alatengheili')); self.assertTrue(M.same_written('Heili Alateng', 'Alatengheili'))
        self.assertFalse(M.same_written('Alateng', 'Alatengheili')); self.assertFalse(M.same_written('', ''))


if __name__ == '__main__':
    unittest.main()

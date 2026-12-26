"""12/26: every finished bet gets a result or a written reason, and the board audit says so when one does not.
Run: python3 -m unittest tests.test_ungraded_1226"""
import datetime as dt, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import audit as A, mma_steam as M

NOW = dt.datetime(2026, 12, 26, 9, 0, tzinfo=dt.timezone.utc)
OLD, NEW = '2026-12-20T18:00:00Z', '2026-12-25T18:00:00Z'      # 135 hours and 15 hours before NOW


def row(i='s:1', **k): return dict(dict(id=i, rule='wind1014', game='BAL @ PIT', start=OLD, won=None, board_status='bet', in_record=True), **k)
def ids(rows=(), placed=()): return [i for i, _ in A.ungraded(dict(rows=list(rows), placed=dict(rows=list(placed))), NOW)]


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
        self.assertEqual(ids([row('p:0xec3b02fe35bb08085008e73d1fe8cd380b2f1a55a720d6ec286629b06f113921')]), [])      # Oral Roberts @ Creighton

    def test_a_fill_on_an_open_row_is_not_a_second_alert(self):
        self.assertEqual(ids([row()], [dict(id='f:1', game='x', market='total', start=OLD, won=None, match='s:1')]), ['s:1'])

    def test_each_row_alerts_once_ever(self):
        N = 'every finished bet is graded'; o = dict(name='other', ok=False); told = set(); prev = [{}]
        def run(*i):
            c = dict(name=N, ok=not i, ids=list(i)); out = A.newly_failing([c, dict(o)], prev[0], told); prev[0] = dict(checks=[c, o]); told.update(x for n in out for x in n['new'])
            return [x['new'] for x in out if x['name'] == N]
        self.assertEqual([run('a'), run('a'), run('a', 'b'), run('b')], [[['a']], [], [['b']], []])      # only the new row is named
        self.assertEqual([run(), run('a', 'b')], [[], []])                      # gone from the bet log and back (Dec 13-17): no repeat

    def test_the_sent_list_is_pruned_but_never_while_the_row_is_open(self):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data/state')); told = {i: dict(id=i, at=a) for i, a in (('old', '2026-09-01T00:00:00Z'), ('old_open', '2026-09-01T00:00:00Z'), ('recent', '2026-12-01T00:00:00Z'))}
        with mock.patch.multiple(A, ROOT=d, SD=os.path.join(d, 'data/state'), NOW=NOW):
            A.save_alerted(told, ['new'], {'old_open', 'new'}); self.assertEqual(set(A.alerted_rows()), {'old_open', 'recent', 'new'})
            open(os.path.join(d, A.ALERTED), 'a').write('not json\n[]\n'); self.assertEqual(len(A.alerted_rows()), 3)

    def test_two_jobs_pushing_at_once_keep_both_alerts(self):
        """The real workflow merge: two clones alert on different rows, the second one rebases with -X theirs and the rowlog driver."""
        d = tempfile.mkdtemp(); g = lambda r, *a: subprocess.run(['git', *a], cwd=r, capture_output=True, text=True, check=True)
        o, a, b = (os.path.join(d, x) for x in 'oab'); g(d, 'init', '-q', '--bare', '-b', 'main', o); g(d, 'init', '-q', '-b', 'main', a)
        def setup(r):
            for k, v in (('user.email', 't@t'), ('user.name', 't'), ('merge.rowlog.driver', f'"{sys.executable}" "{ROOT}/sharp/append_merge.py" %O %A %B %P')): g(r, 'config', k, v)
        def alert(r, i):
            with mock.patch.multiple(A, ROOT=r, SD=os.path.join(r, 'data/state'), NOW=NOW): A.save_alerted(A.alerted_rows(), [i], {i})
            g(r, 'add', '-A'); g(r, 'commit', '-qm', i)
        setup(a); os.makedirs(os.path.join(a, 'data/state')); shutil.copy(os.path.join(ROOT, '.gitattributes'), a); alert(a, 'first'); g(a, 'remote', 'add', 'origin', o); g(a, 'push', '-q', 'origin', 'main')
        g(d, 'clone', '-q', o, b); setup(b)
        alert(a, 's:2'); g(a, 'push', '-q', 'origin', 'main'); alert(b, 's:5'); g(b, 'pull', '-q', '--rebase', '-X', 'theirs', '--no-tags', 'origin', 'main')
        with mock.patch.multiple(A, ROOT=b, SD=os.path.join(b, 'data/state')): self.assertEqual(set(A.alerted_rows()), {'first', 's:2', 's:5'})
        g(b, 'reset', '-q', '--hard', 'HEAD~1'); open(os.path.join(b, A.ALERTED), 'w').close(); g(b, 'fetch', '-q')
        with mock.patch.multiple(A, ROOT=b, SD=os.path.join(b, 'data/state')): self.assertIn('s:2', A.alerted_rows())      # an old checkout still sees what main has

    def test_both_jobs_commit_the_sent_list(self):
        self.assertIn(A.ALERTED, open(os.path.join(ROOT, '.github/workflows/signals.yml')).read())      # tracker.yml adds all of data/state

    def test_a_failed_send_is_tried_again(self):
        L = dict(built='x', rows=[row(sport='nfl')]); fail = [True]
        def flaky():
            if fail.pop() if fail else False: raise OSError('no network')
        sent = self.audit(L, L, L, before_send=flaky)[1]; self.assertEqual(sum('every finished bet' in s or '1 new' in s for s in sent), 1)

    def test_a_bad_row_never_stops_the_other_checks(self):
        c = self.audit(dict(built='x', rows=[row(sport='nfl')], placed=dict(rows=[None])))[0]
        self.assertIn('could not read', [x for x in c if x['name'] == 'every finished bet is graded'][0]['detail'])

    def test_stricter_checks(self):
        g = lambda c, n: next(x for x in c if x['name'] == n); paper = row('c:1', board_status='paper', sport='nfl'); f = dict(id='f:1', game='x', market='ml', start=OLD, won=None, match='c:1'); N = 'every finished bet is graded'
        lev = lambda **k: g(self.audit(dict(built='x', **k))[0], N)['level']
        self.assertEqual([lev(rows=[paper]), lev(rows=[paper], placed=dict(rows=[f])), lev(rows=[paper], placed=dict(rows=[dict(f, won=1)]))], ['error', 'error', 'error'])      # the same with and without our bet
        c = g(self.audit(dict(built='x', rows=[row(sport='nfl')], placed=dict(rows=[None])))[0], 'bet log rows readable'); self.assertEqual((c['ok'], c['level']), (False, 'error'))
        self.assertTrue(g(self.audit(dict(built='x', rows=[]))[0], 'bet log rows readable')['ok'])
        for why, want in (('not on the board: no tool game matched', 'error'), ('matched a tool game, but the rule did not trigger', 'warn')):
            real = A.load; picks = lambda p, d=None: dict(pulled=NOW.isoformat(), picks=[]) if 'betlabs_picks' in p else real(p, d)
            with mock.patch.object(A, 'load', picks), mock.patch.dict(sys.modules, labs_match=mock.Mock(unmatched=lambda *a: [('wind1014', 'A @ B', why)])):
                self.assertEqual(g(self.audit(dict(built='x', rows=[]))[0], 'Bet Labs list games on the board')['level'], want)

    def audit(self, *logs, before_send=lambda: None):
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data/state')); sent = []; out = os.path.join(d, 'data/state/audit.json')
        with mock.patch.multiple(A, ROOT=d, SD=os.path.join(d, 'data/state'), OUT=out, NOW=NOW, ACTIVE=False), mock.patch.dict(os.environ, NTFY_TOPIC='t'), \
                mock.patch.dict(sys.modules, ledger_watch=mock.Mock(check=lambda: {})), \
                mock.patch.object(A.urllib.request, 'urlopen', lambda r, timeout: (before_send(), sent.append(r.data.decode()))):      # no real git fetch or phone
            for b in logs:
                json.dump(b, open(os.path.join(d, 'data/state/bet_log.json'), 'w')); A.main()
        return json.load(open(out))['checks'], sent

    def test_public_files_never_tell_a_fill_from_a_board_row(self):
        """The same audit with one board bet, or with one fill of ours that has no board row, writes the same text; ids carry one form and no order."""
        fill = dict(id='f:20261220:01', game='Lakers @ Suns', market='spread', start=OLD, won=None, match=None, size=0.25, price=0.535, venue='Novig', bet='Lakers +4.5')
        def files(**k):
            seen = []; real = A.save_alerted
            with mock.patch.object(A, 'save_alerted', lambda *a: (real(*a), seen.append(open(os.path.join(A.SD, 'audit_alerted.jsonl')).read()))): c, sent = self.audit(dict(built='x', **k))
            return json.dumps(c), sent, seen[0]
        a, b, both = files(rows=[row(sport='nfl')]), files(rows=[], placed=dict(rows=[fill])), files(rows=[row(sport='nfl')], placed=dict(rows=[fill]))
        strip = lambda t: __import__('re').sub(r'b:[0-9a-f]{16}', 'ID', t)
        self.assertEqual([strip(a[0]), strip(a[2])], [strip(b[0]), strip(b[2])]); self.assertEqual(a[1], b[1])
        for t in (*b, *both):
            for bad in ('f:2', 'Lakers', 'our fill', 'fill"', '0.535', 'Novig', '0.25', '4.5', 'BAL'): self.assertNotIn(bad, str(t))
        got = [c for c in json.loads(both[0]) if c.get('ids')][0]['ids']; self.assertEqual(got, sorted([A.pub('s:1'), A.pub('f:20261220:01')]))

    def test_the_whole_audit_reports_and_alerts_once(self):
        L = dict(built='2026-12-26T08:50:00Z', rows=[row(sport='nfl')]); checks, sent = self.audit(L, L, dict(L, rows=[]), L)
        c = [x for x in checks if x['name'] == 'every finished bet is graded'][0]
        self.assertEqual((c['ok'], c['level'], c['ids']), (False, 'error', [A.pub('s:1')]))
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

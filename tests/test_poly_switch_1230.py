"""12/30, round 2: switching the sharp account list, and undoing it, survives being stopped anywhere, and never makes old bets look new.
Run: python3 -m unittest tests.test_poly_switch_1230 (plain Python, also 3.9)"""
import json, os, shutil, sys, tempfile, time, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import poly_switch as SW
OK = 'yes switch it'


class Killed(BaseException): pass


class Switch(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); f = lambda n: os.path.join(self.d, n); os.makedirs(f('loggers')); open(f('loggers/poly_sharps.py'), 'w').write("acc[w].get('since')")
        for k, v in dict(ROOT=self.d, LIST=f('l.json'), AGG=f('a.gz'), P_LIST=f('l.p.json'), P_AGG=f('a.p.gz'), O_LIST=f('l.o.json'), O_AGG=f('a.o.gz')).items():
            m = mock.patch.object(SW, k, v); m.start(); self.addCleanup(m.stop)
        self.reset()
    def reset(self):
        for x in os.listdir(self.d):
            if x != 'loggers': os.remove(os.path.join(self.d, x))
        A = lambda *w: [dict(w=x, rank=i + 1) for i, x in enumerate(w)]
        self.old = dict(built='old', accounts=A('stay', 'leaves'), specialists=[dict(w='promoted', sports={}), dict(w='oldspec', sports={})])
        json.dump(self.old, open(SW.LIST, 'w')); open(SW.AGG, 'w').write('record old')
        json.dump(dict(built='new', accounts=A('stay', 'joins', 'promoted'), specialists=[dict(w='newspec', sports={})], proposal=dict(made_from=dict(list=SW.sha(SW.LIST), record=SW.sha(SW.AGG)))), open(SW.P_LIST, 'w')); open(SW.P_AGG, 'w').write('record new')
    def now(self): L = json.load(open(SW.LIST)); return L['built'], open(SW.AGG).read(), {x['w'] for x in L['accounts'] + L['specialists'] if x.get('since', 0) >= self.t}
    def run_(self, fn, die=None):
        """fn, killed at its die-th change on disk. -> True when it finished"""
        self.t = int(time.time()); n = [0]; R, D = os.replace, os.remove
        def hit(real):
            def f(*a):
                n[0] += 1
                if n[0] == die: raise Killed
                return real(*a)
            return f
        with mock.patch('os.replace', hit(R)), mock.patch('os.remove', hit(D)):
            try: fn(OK); return True
            except Killed: return False
    NEW = ('new', 'record new', {'joins', 'newspec'}); BACK = ('old', 'record old', {'leaves', 'oldspec'})

    def test_new_accounts_start_now(self): self.assertTrue(self.run_(SW.switch)); self.assertEqual(self.now(), self.NEW); self.assertNotIn(OK, open(SW.LIST).read()); self.assertNotIn('proposal', json.load(open(SW.LIST)))

    def test_undo_starts_the_returning_accounts_now(self):      # reviewer: after a revert, all 8 old bets of a returning account were read as new
        self.run_(SW.switch); self.assertTrue(self.run_(SW.undo)); self.assertEqual(self.now(), self.BACK)

    def test_switch_killed_anywhere_can_be_run_again(self):     # reviewer: new record beside the old list, and the retry said "no proposal"
        k = 1
        while True:
            self.reset()
            if self.run_(SW.switch, die=k): break
            self.assertIn(self.now()[:2], (('old', 'record old'), ('new', 'record old'), ('new', 'record new')), k)
            self.assertTrue(self.run_(SW.switch)); self.assertEqual(self.now()[:2], self.NEW[:2], k); self.assertFalse(os.path.exists(SW.P_LIST) or os.path.exists(SW.P_AGG)); k += 1
        self.assertGreater(k, 5)

    def test_half_finished_switch_can_be_undone(self):
        for k in range(1, 7):
            self.reset(); self.run_(SW.switch, die=k)
            if self.now()[0] == 'old':          # it never got as far as the list: nothing to undo, nothing changed
                with self.assertRaises(SW.No): SW.undo(OK)
                self.assertEqual(json.load(open(SW.LIST)), self.old)
            else: self.assertTrue(self.run_(SW.undo)); self.assertEqual(self.now(), self.BACK, k)

    def test_undo_killed_anywhere_can_be_run_again(self):
        k = 1
        while True:
            self.reset(); self.run_(SW.switch)
            if self.run_(SW.undo, die=k): break
            self.assertTrue(self.run_(SW.undo)); self.assertEqual(self.now()[:2], self.BACK[:2], k); k += 1
        self.assertGreater(k, 3)

    def test_running_either_twice_changes_nothing(self):
        for fn in (SW.switch, SW.undo): self.run_(fn); b = open(SW.LIST).read(); self.assertTrue(self.run_(fn)); self.assertEqual(open(SW.LIST).read(), b)

    def test_refusals(self):
        def no(fn, ref, words):
            b = open(SW.LIST).read(), open(SW.AGG).read()
            with self.assertRaises(SW.No) as c: fn(ref)
            self.assertIn(words, str(c.exception)); self.assertEqual((open(SW.LIST).read(), open(SW.AGG).read()), b)
        no(SW.switch, '', '--ref'); no(SW.undo, OK, 'nothing kept'); open(SW.AGG, 'a').write('x'); no(SW.switch, OK, 'changed since'); self.reset()
        open(os.path.join(self.d, 'loggers/poly_sharps.py'), 'w').write(''); no(SW.switch, OK, 'A1')

    def test_next_months_switch_works_after_this_one(self):
        self.run_(SW.switch); L = json.load(open(SW.LIST)); s0 = {x['w']: x.get('since') for x in L['accounts']}['joins']
        json.dump(dict(built='third', accounts=[dict(w='joins', rank=1), dict(w='leaves', rank=2)], specialists=[], proposal=dict(made_from=dict(list=SW.sha(SW.LIST), record=SW.sha(SW.AGG)))), open(SW.P_LIST, 'w')); open(SW.P_AGG, 'w').write('record 3')
        with mock.patch('time.time', lambda: s0 + 500): self.run_(SW.switch)
        L = {x['w']: x.get('since') for x in json.load(open(SW.LIST))['accounts']}; self.assertEqual(L, dict(joins=s0, leaves=s0 + 500))


if __name__ == '__main__': unittest.main()

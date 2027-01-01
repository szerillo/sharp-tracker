"""12/29 (Sean): the NHL favorite system is ONE row that offers the moneyline or the puck line (sharp/either_bet.py)."""
import json, os, shutil, subprocess, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')); sys.path.insert(0, ROOT)
from sharp import either_bet as EB, bet_log as BL, private_guard as PV

TAG = 'nhl_pl_fav_strong_opp'
class EQ:
    def __init__(s, fair=.538, pin=.541): s.f, s.p = fair, pin
    def fair(s, m, line, side, ts, team):
        assert (m, line) == ('ml', None); return dict(fair=s.f, detail={'Pinnacle': {'p': s.p}} if s.p else {})
def best(eq, m, line, side, ts, team): return [dict(venue='Novig', cost=.5551)]


class Lean(unittest.TestCase):
    def test_rule(self):
        self.assertEqual(EB.prefer(.5699, 'home')[0], 'spread')
        for p, s in ((.57, 'home'), (.70, 'home'), (.52, 'away'), (.60, 'away')): self.assertEqual(EB.prefer(p, s)[0], 'ml')
        for p, s in ((None, 'home'), (0, 'home'), (1.2, 'away'), (True, 'home'), (.55, None)): self.assertEqual(EB.prefer(p, s), (None, None))

    def test_quote_uses_pinnacle_then_fair(self):
        self.assertEqual(EB.quote(EQ(), 'home', 'UTA', 't', best)['p_win'], .541)
        self.assertEqual(EB.quote(EQ(pin=None), 'home', 'UTA', 't', best)['p_win'], .538)
        q = EB.quote(EQ(None, None), 'home', 'UTA', 't', lambda *a: []); self.assertEqual((q['price'], q['p_win']), (None, None))

    def test_note_names_both(self):
        v = EB.view(dict(side='home', now=dict(price=215, venue='ProphetX')), EB.quote(EQ(), 'home', 'UTA', 't', best), 'Utah Mammoth')
        self.assertEqual(v['prefer'], 'spread')
        for w in ('Pick ONE', 'Utah Mammoth moneyline -125', 'Utah Mammoth -1.5 +215', 'lean puck line', 'not proven'): self.assertIn(w, v['note'])
        v = EB.view(dict(side='home', now=None), dict(price=None, venue=None, fair=None, p_win=None, at='t'), 'Utah Mammoth')
        self.assertIn('no price', v['note']); self.assertIn('No lean', v['note'])


class Row(unittest.TestCase):
    def fill(self, **k): return dict(dict(ml_alt=dict(price=.5551, venue='Novig', fair=.538, at='t')), **k)
    def row(self, margin, line=-1.5, won=None, **k):
        return dict(dict(rule=TAG, line=line, price=.296, margin=margin, won=(1 if margin > 0 else 0) if won is None else won, either=EB.for_row(self.fill(), None)), **k)

    def test_first_price_is_kept(self):
        r = {}; self.assertFalse(EB.on_fill(r, dict(price=None))); self.assertTrue(EB.on_fill(r, dict(price=.55, venue='Novig', fair=.54, at='a')))
        self.assertFalse(EB.on_fill(r, dict(price=.60, venue='FD', fair=.6, at='b'))); self.assertEqual(r['ml_alt']['price'], .55)

    def test_grades(self):
        for goals, ml, pl in ((1, 1, 0), (2, 1, 1), (-1, 0, 0), (4, 1, 1)):
            b = self.row(goals - 1.5); EB.grade(b, BL.units); self.assertEqual(b['either']['won'], dict(ml=ml, spread=pl))
        self.assertEqual(b['either']['units_1u'], dict(ml=1.0, spread=round(.704 / .296, 3)))
        b = self.row(-2.5); EB.grade(b, BL.units); self.assertAlmostEqual(b['either']['units_1u']['ml'], -.5551 / .4449, 3)

    def test_no_saved_price_no_units(self):
        b = self.row(.5); b['either'] = EB.for_row({}, None); EB.grade(b, BL.units)
        self.assertEqual(b['either']['won'], dict(ml=1, spread=1)); self.assertIsNone(b['either']['units_1u']['ml'])
        self.assertEqual(EB.records([b])[TAG], dict(ml=dict(w=1, l=0, priced=0, units_1u=0.0), spread=dict(w=1, l=0, priced=1, units_1u=2.378)))

    def test_open_or_excluded_is_not_graded(self):
        for k in (dict(won=None, margin=None), dict(excluded='void'), ):
            b = dict(self.row(.5), **k); b['either']['won'] = 'old'; EB.grade(b, BL.units); self.assertNotIn('won', b['either'])
        self.assertEqual(EB.records([dict(b, counted=False)]), {})

    def test_last_prices_stay_after_the_start(self):
        live = EB.view(dict(side='home', now=dict(price=215, venue='ProphetX')), EB.quote(EQ(), 'home', 'UTA', 't', best), 'Utah Mammoth')
        a = EB.for_row(self.fill(), live); b = EB.for_row(self.fill(), None, a)
        self.assertEqual(a, b); self.assertEqual(b['ml']['now'], .5551); self.assertIn('Pick ONE', b['note'])

    def test_nothing_private(self): PV.check_board(dict(rows=[self.row(.5)])); self.assertRaises(PV.Leak, PV.check_board, dict(rows=[dict(self.row(.5), bet_on='ml')]))


class Hook(unittest.TestCase):
    def test_one_fill_two_prices(self):
        from unittest import mock
        from sharp import systems as SY
        import datetime as dt
        now = dt.datetime.now(dt.timezone.utc); iso = lambda h: (now + dt.timedelta(hours=h)).strftime('%Y-%m-%dT%H:%M:%SZ')
        def go(start, tag=TAG, boom=False):
            L = [dict(fill_id='a', event_id='1'), dict(fill_id='b', event_id='1')]; saved = []
            f = dict(fill_id='a', tag=tag, market='spread', side='home', line=-1.5, price=238); g = dict(event_id='1', home='UTA', away='NJ', home_name='Utah Mammoth', start_utc=start, sport='nhl', fills=[f])
            bp = lambda eq, m, line, side, ts, part: (_ for _ in ()).throw(OSError('x')) if boom and m == 'ml' else [dict(venue='Novig', cost=.5551 if m == 'ml' else .318)]
            with mock.patch.object(SY.F, 'EventQuotes', lambda *a: EQ()), mock.patch.object(SY.F, 'best_price', bp), mock.patch.object(SY.FI, 'load', lambda: L), mock.patch.object(SY.FI, 'save', saved.append):
                SY.refresh_fills(None, g); SY.refresh_fills(None, g)
            return g['fills'], L, saved
        F, L, saved = go(iso(3)); self.assertEqual(len(F), 1); self.assertEqual(F[0]['either']['prefer'], 'spread'); self.assertIn('Utah Mammoth moneyline -125 or Utah Mammoth -1.5 +214', F[0]['either']['note'])
        self.assertEqual(L[0]['ml_alt']['price'], .5551); self.assertNotIn('ml_alt', L[1]); self.assertEqual(len(saved), 1)      # kept once, on this fill only
        for a in (dict(start=iso(-1)), dict(start=iso(3), tag='nhl_pl_fav_gap'), dict(start=iso(3), boom=True)):      # started / another rule / no read: the row as before
            F, L, saved = go(**a); self.assertNotIn('either', F[0]); self.assertEqual(F[0]['now']['venue'], 'Novig'); self.assertEqual(saved, [])


@unittest.skipUnless(shutil.which('node'), 'node not installed')
class Board(unittest.TestCase):
    def test_one_row_with_both(self):
        js = """const A=require(process.argv[1]);const r=JSON.parse(process.argv[2]);
        const M=A.build({BL:{rows:[r]},PL:{lanes:{live:['%s'],reset_from:'2026-12-10'},rows:[]},now:Date.parse('2026-12-29T23:00:00Z')});
        console.log(JSON.stringify(M.act.systems.map(x=>[x.bet,x.either.note,x.cap])))""" % TAG
        r = dict(id='s:x', src='system', cat='system A', rule=TAG, sport='nhl', event_id='1', game='NJ @ UTA', start='2026-12-30T02:00:00Z', market='spread', side='home', line=-1.5,
                 price=.296, venue='Novig', size=.25, board_status='bet', either=dict(ml=dict(price=.555), note='N'))
        o = subprocess.run(['node', '-e', js, os.path.join(ROOT, 'portal', 'act_now.js'), json.dumps(r)], capture_output=True, text=True); self.assertEqual(o.returncode, 0, o.stderr)
        self.assertEqual(json.loads(o.stdout), [['UTA moneyline or UTA -1.5 (pick one)', 'N', .3137]])   # public bet-to = the flag price + 3 points (Sean 12/29), never more than 6% worse (Sean 1/1): .296 x 1.06 = .31376, rounded down


    def test_after_we_bet_it_is_no_longer_a_choice(self):      # Sean's private page: tools/betting/tracker_private.py settled the row
        js = "const A=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(process.argv[2]).map(r=>[A.betWords(r),A.eitherOf(r)])))"
        b = dict(game='NJ @ UTA', side='home', holding=dict(venue='Novig'), either=dict(ml=dict(price=.555), note='N'))
        o = subprocess.run(['node', '-e', js, os.path.join(ROOT, 'portal', 'act_now.js'), json.dumps([dict(b, market='ml', line=None, bet_on='ml'), dict(b, market='spread', line=-1.5, bet_on='spread'), dict(b, market='spread', line=-1.5)])], capture_output=True, text=True)
        self.assertEqual(json.loads(o.stdout), [['UTA moneyline', None], ['UTA -1.5', None], ['UTA moneyline or -1.5 (we hold one of the two; record not finished)', None]])


if __name__ == '__main__': unittest.main()

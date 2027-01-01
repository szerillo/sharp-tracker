"""Jan 1: two flags on one bet are ONE row in Act now, with one stake (portal/act_now.js oneBet; the pings: tools/betting/bet_pings.py one_per_bet). Run: python3 -m unittest tests.test_one_bet_0101"""
import json, os, shutil, subprocess, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); NODE = shutil.which('node')
A, B, X = 'nba_under_good_home_over', 'cfb_homefav_7510_under', 'xch_homedog_fade'
def row(i, rule=A, **k): return dict(dict(id=f's:{i}', src='system', cat='system A', rule=rule, sport='nba', event_id='1', game='SA @ NO', start='2026-12-30T00:00:00Z', market='total', side='under', line=225.5, venue='Novig', price=.5025, won=None, size=.25, tags=[], board_status='bet', board_why='', ctx={}), **k)
JS = """const A=require(process.argv[1]),I=JSON.parse(require('fs').readFileSync(0,'utf8'));I.skipped=new Set(I.skip||[]);const M=A.build(I);
console.log(JSON.stringify({act:[...M.act.systems,...M.act.sharp].map(x=>({id:x.id,bet:x.bet,size:x.size,cap:x.cap,price:x.price,one:x.one||null,notes:x.notes||null,soft:x.soft,auto:x.auto})),not:Object.values(M.notbet).flatMap(o=>Object.values(o)).flatMap(g=>g.rows.map(x=>[x.id,x.reason])),held:M.held.map(x=>x.id),skipped:M.skipped.map(x=>x.id),n:M.n}))"""


@unittest.skipUnless(NODE, 'no node')
class OneBet(unittest.TestCase):
    def go(self, *rows, **k):
        o = subprocess.run([NODE, '-e', JS, os.path.join(ROOT, 'portal', 'act_now.js')], input=json.dumps(dict(dict(now=1798567200000, BL=dict(rows=list(rows), placed=dict(rows=k.pop('placed', []))), PL=dict(rows=[], lanes=dict(live=[A, B, X, 'sharp B nba'], reset_from='2026-12-10'))), **k)), capture_output=True, text=True)
        self.assertEqual(o.returncode, 0, o.stderr); return json.loads(o.stdout)

    def test_one_row_one_stake_the_better_number_or_price(self):
        for a, b, best in ((dict(), dict(line=224.5), 'a'), (dict(), dict(line=226.5, price=.52), 'b'), (dict(price=.51), dict(price=.50), 'b'), (dict(side='over'), dict(side='over', line=224.5), 'b')):
            for flip in (0, 1):
                R = [row('a', **a), row('b', B, **b)]; o = self.go(*(R[::-1] if flip else R)); self.assertEqual((o['n'], len(o['act'])), (1, 1), o); x = o['act'][0]; self.assertEqual((x['id'], x['size'], x['one']['n']), ('s:' + best, .25, 2)); self.assertEqual(x['one']['which'] is None, R[0]['line'] == R[1]['line'])
        o = self.go(row('a'), row('p', '2 top-200 accounts', id='p:1', src='sharp', cat='sharp B', line=224.5)); self.assertEqual(o['n'], 1)      # a system and a sharp flag

    def test_apart(self):
        o = self.go(row('a'), row('o', B, side='over'), row('h', B, market='1h_total', line=112.5), row('m', X, market='ml', side='away', line=None), row('s', X, market='spread', side='away', line=1.5), row('g', B, event_id='2'))
        self.assertEqual(o['n'], 6); self.assertTrue(all(x['one'] is None for x in o['act']))

    def test_gone_only_for_a_real_block_or_a_placed_bet(self):
        """Kirk, Jan 1. Another flag on the bet: blocked now and on the board, or placed = off Act now, with the reason. Anything else = still one row, with a note."""
        K, Y = dict(tags=['Kalshi move against']), dict(tags=['system against'])
        for name, t, off, word in (('clean', {}, 0, None), ('Kalshi', K, 1, 'Kalshi moved the other way'), ('Kalshi ctx', dict(ctx=dict(kalshi_move='against')), 1, 'Kalshi moved'), ('on hold, Kalshi', dict(K, board_status='held'), 1, 'Kalshi moved'), ('system', Y, 1, 'on the other side of this game'),
                                   ('on hold, system', dict(Y, board_status='held'), 1, 'on the other side'), ('expired, Kalshi', dict(K, board_status='dropped'), 0, 'has expired'), ('expired, system', dict(Y, board_status='dropped'), 0, 'has expired'), ('expired', dict(board_status='dropped'), 0, 'has expired'),
                                   ('both sharp sides', dict(tags=['same-market conflict']), 0, 'conflicting bets'), ('cancelled', dict(counted=False, board_status='held'), 0, 'cancelled'), ('on hold', dict(board_status='held', board_why='bet back against'), 0, 'bet back against'),
                                   ('curve gone', dict(id='cv:x', src='curve'), 0, 'could not be checked'), ('paper', dict(K, cat='paper P', board_status='paper'), 0, None), ('watch', dict(K, cat='sharp watch', src='sharp', board_status='held'), 0, None), ('size 0', dict(size=0), 0, None)):
            for l in (224.5, 225.5, 226.5):
                for flip in (0, 1):
                    R = [row('a'), row('b', B, **dict(dict(line=l, price=.51), **t))]; o = self.go(*(R[::-1] if flip else R), CV=dict(rows=[])); self.assertEqual(o['n'], 0 if off else 1, (name, l, o))
                    txt = dict(o['not']).get('s:a', '') if off else ' '.join(o['act'][0]['soft'] + (o['act'][0]['notes'] or [])); self.assertTrue(word is None and not o['act'][0]['notes'] or word and word in txt, (name, l, txt))
                    if off: self.assertNotIn(B, txt)      # the lane's words, not its code name
        o = self.go(row('a'), row('b', B, line=224.5), placed=[dict(match='s:b')]); self.assertEqual(o['n'], 0); self.assertIn('this bet is already placed', dict(o['not'])['s:a'])
        o = self.go(row('a'), row('b', B, src='curve', id='cv:x')); self.assertEqual(o['n'], 1); self.assertIn('unreadable', ' '.join(o['act'][0]['notes']))      # no curve file at all

    def test_skip_is_as_before(self):
        """Skip hides the row that was skipped and nothing else (Kirk, Jan 1: no rule about better numbers here)."""
        for l in (224.5, 225.5, 228.5):
            o = self.go(row('a'), row('b', B, line=l), skip=['s:a']); self.assertEqual(([x['id'] for x in o['act']], o['skipped'], o['act'][0]['one'], o['act'][0]['notes']), (['s:b'], ['s:a'], None, None))
        o = self.go(row('a'), row('b', B), skip=['s:a', 's:b']); self.assertEqual((o['n'], sorted(o['skipped'])), (0, ['s:a', 's:b']))

    def test_nfl_numbers(self):
        pr = lambda a: round(-a / (100 - a) if a < 0 else 100 / (a + 100), 4); N = lambda i, l, a, **k: row(i, B, **dict(dict(sport='nfl', line=l, price=pr(a)), **k))
        for mk, side, a, b, want in (('total', 'under', (44.5, -125), (43.5, 100), 'b'), ('total', 'under', (44.5, -112), (43.5, -110), 'a'), ('total', 'over', (43.5, -125), (44.5, 100), 'b'), ('spread', 'home', (8.5, -120), (8, 100), 'b'), ('spread', 'home', (3.5, -115), (3, 100), 'a'), ('spread', 'home', (7, -110), (-3.5, 488), 'a')):
            for flip in (0, 1):
                R = [N('a', *a, market=mk, side=side), N('b', *b, market=mk, side=side)]; o = self.go(*(R[::-1] if flip else R)); self.assertEqual([x['id'] for x in o['act']], ['s:' + want], (mk, a, b)); self.assertIsNotNone(o['act'][0]['one']['which'])
        o = self.go(row('a', line=226.5, price=.5556), row('b', B, line=225.5, price=.5)); self.assertEqual(o['act'][0]['id'], 's:a')      # other sports: the better number

    def test_the_key_numbers_are_nfl_keys_own(self):
        import sys; sys.path.insert(0, ROOT); from sharp import nfl_keys as NK
        Q = [(m, s, ref / 2, (ref + d) / 2) for m in NK.MARKETS for s in (('over', 'under') if 'total' in m else ('home', 'away')) for ref in (range(66, 120) if m == 'total' else range(26, 64) if 'total' in m else range(-34, 30)) for d in range(0, 7)]
        o = subprocess.run([NODE, '-e', "const A=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(require('fs').readFileSync(0,'utf8')).map(q=>A.NFLK.at(.5,q[0],q[1],q[3],q[2]))))", os.path.join(ROOT, 'portal', 'act_now.js')], input=json.dumps(Q), capture_output=True, text=True); self.assertEqual(o.returncode, 0, o.stderr)
        for q, v in zip(Q, json.loads(o.stdout)): self.assertAlmostEqual(v, NK.equivalent(.5, q[0], q[1], q[3], q[2]), places=9, msg=q)
        self.assertGreater(len(Q), 2000)

    def test_moneyline_or_puck_line_takes_both(self):
        e = row('e', X, sport='nhl', market='spread', side='home', line=-1.5, price=.3, either=dict(ml=dict(price=.55), note='N'))
        for m, l in (('ml', None), ('spread', -1.5)): o = self.go(row('b', X, sport='nhl', market=m, side='home', line=l, price=.5), e); self.assertEqual((o['n'], o['act'][0]['id']), (1, 's:e'))
        o = self.go(row('b', X, sport='nhl', market='ml', side='home', line=None, price=.5), row('c', X, sport='nhl', market='spread', side='home', line=-1.5, price=.3), e); self.assertEqual(o['n'], 1)

    def test_the_page_says_it(self):
        with open(os.path.join(ROOT, 'index.html')) as f: s = f.read()
        self.assertIn('One bet, not ${x.one.n}', s); self.assertIn('also flagged by: ', s); self.assertIn('Note: ${esc(n)}', s)


if __name__ == '__main__': unittest.main()

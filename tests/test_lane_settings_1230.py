"""12/30 (Sean): lane states on the board, every side and total the board calls a bet is one, and the AGREE section. The page's own JS runs in node.
Run: python3 -m unittest tests.test_lane_settings_1230"""
import copy, json, os, re, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import lane_settings as LSET, lane_tiers as LT
NODE = shutil.which('node') or next((p for p in [os.path.expanduser('~/.openclaw/tools/node/bin/node')] if os.path.exists(p)), None)
S = json.load(open(LSET.PATH)); NOW = '2026-12-20T18:00:00Z'
LIVE = dict(live=sorted({k.split('@')[0].split('#')[0] for k in S['lanes']}), reset_from='2026-12-10T05:00:00Z')


def row(i, **k):
    return dict(dict(id=f's:{i}', src='system', cat='lean C', rule='xch_homedog_fade', sport='nhl', event_id=f'e{i}', game='NYR @ STL', start='2026-12-20T19:00:00Z', market='spread', side='away', line=1.5, venue='Novig', price=.68, won=None,
                     size=.25, tags=[], board_status='bet', board_why='', ctx={}), **k)


def settings(**k):
    j = copy.deepcopy(S); [j['lanes'][a].update(b) for a, b in k.items()]; return j


JS = r"""const AN = require(process.argv[2]), I = JSON.parse(require('fs').readFileSync(0, 'utf8')); I.now = Date.parse(I.now); const M = AN.build(I), C = AN.context(I.PL, null, true, I.BL.lane_settings), nb = {};
for (const o of Object.values(M.notbet)) for (const g of Object.values(o)) for (const x of g.rows) nb[x.id] = x.reason;
console.log(JSON.stringify({act: Object.values(M.act).flat().map(x => ({id: x.id, size: x.size, how: x.how, words: x.words})), nb, agree: M.agree.map(x => ({id: x.id, kinds: x.signals.map(s => s.kind), text: x.signals.map(s => s.text).join('|'), call: x.call, words: x.words})), v: Object.fromEntries(I.BL.rows.map(r => [r.id, AN.verdict(r, C, I.now).verdict]))}));"""


def page(rows, s=S):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'run.js'); open(p, 'w').write(JS)
        out = subprocess.run([NODE, p, os.path.join(ROOT, 'portal', 'act_now.js')], input=json.dumps(dict(now=NOW, BL=dict(rows=rows, **({'lane_settings': s} if s else {})), PL=dict(lanes=LIVE, rows=[]))), capture_output=True, text=True, timeout=30)
    if out.returncode: raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class Build(unittest.TestCase):
    def test_the_file_is_sound_and_covers_every_live_lane(self):
        self.assertIsNotNone(LSET.load()); have = {k.split('@')[0].split('#')[0] for k in S['lanes']}; self.assertEqual(set(LT.LIVE_LANES) - have, set())
        self.assertNotRegex(json.dumps(S), r'\$|usd|Sean|ref')

    def test_todays_file_changes_no_call(self):
        shut = {k for k, x in S['lanes'].items() if x['mode'] in ('paper', 'off')}; names = [l for l in S['lanes'] if '@' not in l and '#' not in l]
        rows = [row(i, rule=l) for i, l in enumerate(names)]; LSET.apply(rows, S, LT.lane_of, NOW)
        for l, x in zip(names, rows): self.assertEqual(x['board_status'], 'paper' if l in shut else 'bet', l)

    def test_paper_and_off_are_never_a_bet_from_the_day_they_count(self):
        j = settings(**{'xch_homedog_fade@nhl': dict(mode='off'), 'vrest8_1h': dict(mode='paper')}); j['effective_from'] = '2026-12-20T18:30:00Z'
        rows = [row(1), row(2, sport='nfl'), row(3, rule='vrest8_1h', cat='system B'), row(4, start='2026-12-20T17:00:00Z'), row(5, start='2026-12-20T18:20:00Z'), row(6, board_status='held'), row(7, holding=dict(venue='Novig'))]
        self.assertEqual(LSET.apply(rows, j, LT.lane_of, NOW), 2); self.assertEqual([r['board_status'] for r in rows], ['paper', 'bet', 'paper', 'bet', 'bet', 'held', 'bet']); self.assertIn('off the board', rows[0]['board_why'])

    def test_a_damaged_file_changes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            for t in ('{', '{"lanes": {}}', '{"lanes": {"a": {"mode": "live", "words": "x"}}}'):
                p = os.path.join(d, 'x.json'); open(p, 'w').write(t); self.assertIsNone(LSET.load(p))
        r = row(1); self.assertEqual(LSET.apply([r], None, LT.lane_of, NOW), 0); self.assertEqual(r['board_status'], 'bet')

    def test_the_late_price_rule_is_not_called_a_home_dog_anywhere_on_the_page(self):
        for f in ('index.html', 'portal/act_now.js', 'sharp/lane_settings.json'):
            for l in open(os.path.join(ROOT, f)).read().splitlines():
                if 'xch_homedog_fade' in l: self.assertNotRegex(l.lower().replace('xch_homedog_fade', ''), r'fade the home dog')


    def test_the_log_calls_a_first_period_side_what_it_is(self):
        from sharp.bet_log import curve_words as W
        self.assertEqual(W('1p_spread', dict(side='home', line=.5, team_name='Boston Bruins')), 'Boston Bruins +0.5 first period'); self.assertEqual(W('3p_total', dict(side='under', line=2.5)), 'Under 2.5 3rd-period total')
        self.assertEqual(W('tt_home', dict(side='under', line=30.5, team_name='Oregon Ducks')), 'Under 30.5 Oregon Ducks team total'); self.assertEqual(W('1h_total', dict(side='over', line=68.5)), 'Over 68.5 1H total')


@unittest.skipUnless(NODE, 'node not installed')
class Page(unittest.TestCase):
    def test_every_side_and_total_the_board_calls_a_bet_is_in_act_now(self):
        R = [row(1), row(2, rule='cbb_1h_total_curve', market='1h_total', side='over', sport='cbb'), row(3, rule='nhl_p1_spread_curve', market='1p_spread'), row(4, price=.76), row(5, rule='nfl_home_dog_7510', sport='nfl'), row(6, tags=['system against']), row(7, board_status='held')]
        M = page(R, settings(nfl_home_dog_7510=dict(mode='hand', quiet=True))); self.assertEqual({x['id'] for x in M['act']}, {'s:1', 's:2', 's:3'}); self.assertEqual(M['nb']['s:4'], 'past -250: skipped'); self.assertIn('not recommended', M['nb']['s:5']); self.assertIn('+1.5', next(x for x in M['act'] if x['id'] == 's:1')['words'])
        self.assertEqual({x['id'] for x in page(R, None)['act']}, set())      # an older bet log: the old call

    def test_a_part_of_the_game_is_named_in_the_bet(self):
        P = {'1h': 'FIRST HALF', '2h': 'SECOND HALF', '1q': 'FIRST QUARTER', '2q': 'SECOND QUARTER', '3q': 'THIRD QUARTER', '4q': 'FOURTH QUARTER', '1p': 'FIRST PERIOD', '2p': 'SECOND PERIOD', '3p': 'THIRD PERIOD', '1s': 'FIRST SET', 'set1': 'FIRST SET'}
        G = dict(game='Philadelphia Flyers @ Boston Bruins', side='home', line=.5); B = {'spread': (G, 'Boston Bruins +0.5'), 'ml': (dict(G, line=None), 'Boston Bruins moneyline'), 'total': (dict(G, side='under', line=2.5), 'Under 2.5'),
             'tt_home': (dict(G, side='over', line=1.5), 'Boston Bruins team total Over 1.5'), 'tt_away': (dict(G, side='under', line=1.5), 'Philadelphia Flyers team total Under 1.5')}
        T = [(dict(g, market=f'{k}_{b}', bet=t), f'{w}, {v} only') for k, v in P.items() for b, (g, w) in B.items() for t in (None, 'Home 0.5 Boston Bruins team total')] + [(dict(g, market=b), w) for b, (g, w) in B.items()]
        T += [(dict(game='A Bee vs C Dee', market='1s_ml', side='home', bet='A Bee set 1'), 'A Bee to win, FIRST SET only'), (dict(G, market='reg_ml', line=None), 'Boston Bruins moneyline, 60 MINUTES only (overtime does not count)'), (dict(G, market='q9_spread'), 'Boston Bruins +0.5, ONE PART (Q9) only'),
              (dict(G, market='total', side='under', bet='Under 6.5'), 'Under 6.5'), (dict(G, market='prop_total_saves', bet='A B under 25.5 saves'), 'A B under 25.5 saves')]
        o = subprocess.run([NODE, '-e', "const A=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(process.argv[2]).map(A.betWords)))", os.path.join(ROOT, 'portal', 'act_now.js'), json.dumps([r for r, _ in T])], capture_output=True, text=True, timeout=30)
        self.assertEqual(o.returncode, 0, o.stderr); self.assertEqual(json.loads(o.stdout), [w for _, w in T])

    def test_a_soccer_under_is_in_act_now_all_day_and_says_from_when(self):
        R = [row(i, id=f'p:{i}', src='sharp', cat='sharp B', rule='2 top-200 accounts', sport='soccer', market='total', side='under', line=2.5, price=.5, start=f'2026-12-20T{t}:00Z') for i, t in enumerate(('19:40', '19:11', '19:10', '18:40'))]
        M = page(R); H = {x['id']: x['how'] for x in M['act']}; self.assertEqual(set(H), {'p:0', 'p:1', 'p:2', 'p:3'}); self.assertEqual(M['nb'], {})      # Sean, Dec 30: a bet never leaves Act now because it is early
        self.assertEqual({k for k, h in H.items() if '70 minutes before the start' in h}, {'p:0', 'p:1'})

    def test_a_row_our_code_bets_never_says_place_it_now(self):
        so = dict(src='sharp', cat='sharp B', rule='2 top-200 accounts', sport='soccer', market='total', side='under', line=2.5, price=.5); w = dict(cat='system A', sport='nfl', market='total', side='under', line=42.5, price=.5)
        R = [row(1, id='p:u', **so), row(2, id='p:o', **dict(so, side='over')), row(3, id='p:m', **dict(so, market='ml', side='home', line=None)), row(4, rule='nfl_rain_under', **w), row(5, rule='wind1014', **w), row(6)]
        wind = settings(wind1014=dict(mode='auto', bet_from=180))
        for s, auto in ((S, {'p:u', 's:4'}), (wind, {'p:u', 's:4', 's:5'}), (None, {'p:u', 's:4'})):      # None = a bet log without the lane states
            H = {x['id']: x['how'] for x in page(R, s)['act']}; self.assertTrue(auto <= set(H), (auto, H)); self.assertEqual({k for k, h in H.items() if h != 'place it now'}, auto)
            for k in auto:
                for t in ('our code bets this one automatically', 'only after a "NOT PLACED" ping', "can't see whether it was placed"): self.assertIn(t, H[k])
                self.assertNotRegex(H[k], r'^place it now')
        self.assertTrue({'p:o', 'p:m', 's:5', 's:6'} <= {x['id'] for x in page(R)['act']})      # by hand: still there, still 'place it now'

    def test_a_prop_our_code_bets_is_an_automatic_bet_whatever_its_tier(self):
        L = ['nba_threes_under_dog_b2b', 'nba_reb_under_star_home_or_dog', 'nba_threes_under_gap', 'nhl_saves_under_gap']; auto = {k: dict(mode='auto') for k in L}
        R = [row(i, id=f'pr:{i}', src='props', cat=c, rule=l, sport='nba', market='prop_threes', side='under', bet='A B under 1.5', price=.5) for i, (l, c) in enumerate((l, c) for l in L for c in ('lean C', 'system B'))]
        js = "const A=require(process.argv[1]),I=JSON.parse(process.argv[2]);I.now=Date.parse(I.now);const M=A.build(I),o={};for(const x of M.act.props)o[x.id]=[x.auto,x.how,x.size,x.placer_cap];for(const g of Object.values(M.notbet.props))for(const x of g.rows)o[x.id]=x.reason;console.log(JSON.stringify(o))"
        def go(s, BL=R):
            PL = dict(lanes=LIVE, rows=[dict(key=r['id'][3:], lane=r['rule'], live=True, price=2.0, book='FD', sport='nba', game='A @ B', player=r['id'], side='under', line=1.5, market='player_threes', start=r['start'], recheck=dict(ok=True, state='pass', at='now')) for r in R])
            o = subprocess.run([NODE, '-e', js, os.path.join(ROOT, 'portal', 'act_now.js'), json.dumps(dict(now=NOW, BL=dict(rows=BL, lane_settings=s), PL=PL))], capture_output=True, text=True, timeout=30); self.assertEqual(o.returncode, 0, o.stderr); return json.loads(o.stdout)
        for BL in (R, []):      # on the board, and only in the live feed
            o = go(settings(**auto), BL); self.assertEqual(len(o), 8)
            for x in o.values(): self.assertEqual((x[0], x[3] in {round(.5 + c / 100, 4) for c in S["price_limits"]["props"]["lanes"].values()}), (True, True)); self.assertIn('our code bets this one automatically', x[1])
        self.assertEqual({x[2] for x in go(settings(**auto)).values()}, {.25})      # $125 lanes: 0.25u and 3 cents, as before
        o = go(settings(**dict(auto, nba_threes_under_gap=dict(mode='alerts'), nhl_saves_under_gap=dict(mode='paper'), nba_threes_under_dog_b2b=dict(mode='hand')))); self.assertEqual(o['pr:0'][:2], [False, 'place it now']); self.assertIn('alert only', o['pr:4']); self.assertIn('paper lane', o['pr:6'])

    def test_the_states(self):
        j = settings(**{'xch_homedog_fade@nhl': dict(mode='off'), 'vrest8_1h': dict(u=.1, bet_from=180), 'wind1014': dict(mode='auto', bet_from=180), 'cbb_1h_total_curve': dict(mode='alerts')})
        w = dict(cat='system A', sport='nfl', market='total', side='under', price=.5)
        M = page([row(1), row(2, rule='vrest8_1h', cat='system B', sport='nfl', market='1h_total', side='under', price=.5), row(3, rule='wind1014', **w), row(4, rule='wind1014', start='2026-12-20T22:00:00Z', **w), row(5, rule='cbb_1h_total_curve', market='1h_total', sport='cbb')], j)
        A = {x['id']: x for x in M['act']}; self.assertEqual(set(A), {'s:2', 's:3', 's:4'}); self.assertEqual(A['s:2']['size'], .1); self.assertIn('our code bets this one automatically', A['s:3']['how'])
        self.assertIn('off the board', M['nb']['s:1']); self.assertEqual(A['s:4']['how'], 'our code bets this one automatically from 2:00 PM ET (3 hours before the start): do not place it now'); self.assertIn('alert only', M['nb']['s:5'])

    def test_a_bet_that_waits_for_its_time_stays_in_act_now(self):
        """Dec 30: the soccer unders sat under Not betting with a NO until 70 minutes before the start."""
        w = dict(src='sharp', cat='sharp A', rule='sharp A', sport='soccer', market='total', side='under', line=2.5, price=.44, start='2026-12-20T19:30:00Z')
        M = page([row(1, **dict(w, id='p:a')), row(2, start='2026-12-20T22:00:00Z')], settings(**{'xch_homedog_fade@nhl': dict(bet_from=180)}))
        H = {x['id']: x['how'] for x in M['act']}; self.assertEqual(M['nb'], {}); self.assertEqual(H['p:a'], 'our code bets this one automatically from 1:20 PM ET (70 minutes before the start): do not place it now'); self.assertEqual(H['s:2'], 'a bet, but not yet: place it from 2:00 PM ET (3 hours before the start)')

    def test_the_page_asks_for_this_version_of_the_script(self):
        """Dec 30: a fix was live but browsers kept their saved copy, because ?v= had not changed. It is the first 8 characters of the file's sha256."""
        import hashlib
        self.assertIn('portal/act_now.js?v=' + hashlib.sha256(open(os.path.join(ROOT, 'portal', 'act_now.js'), 'rb').read()).hexdigest()[:8], open(os.path.join(ROOT, 'index.html')).read(), 'act_now.js changed: put its new hash in index.html')

    def test_agree(self):
        sharp = row(9, id='p:0xa', src='sharp', cat='sharp B', rule='2 top-200 accounts', sport='nba', market='ml')
        M = page([sharp, row(1, corr_same=['p:0xa']), row(2, ctx={'kalshi_move': 'with'}), row(3, corr_same=['w:e3|spread|kmove', 'p:0xzz'], ctx={'sharps_with': 2}), row(4, corr_same=['w:e4|spread|big', 's:1']), row(5, cat='paper P', corr_same=['p:0xa']), row(6, corr_same=['p:0xa'], tags=['system against']),
                  row(7, src='props', id='pr:x', market='prop_threes', corr_same=['p:0xa']), row(8, corr_same=['p:0xa'], start='2026-12-20T17:00:00Z'), row(10, price=.76, ctx={'kalshi_move': 'with'})])
        A = {x['id']: x for x in M['agree']}; self.assertEqual({k: v['kinds'] for k, v in A.items()}, {'s:1': ['SYSTEM', 'SHARP'], 's:2': ['SYSTEM', 'KALSHI'], 's:3': ['SYSTEM', 'SHARP', 'KALSHI'], 's:10': ['SYSTEM', 'KALSHI']})
        self.assertIn('2 top-200 accounts', A['s:1']['text']); self.assertIn('2 of them', A['s:3']['text']); self.assertEqual(A['s:1']['call'], 'A bet: see Act now'); self.assertTrue(A['s:10']['call'].startswith('Not a bet')); self.assertEqual({x['size'] for x in M['act']}, {.25})

    def test_the_sections_draw(self):
        h = open(os.path.join(ROOT, 'index.html')).read(); f = lambda a, b: h[h.index(a):h.index(b, h.index(a))]
        code = "const esc = s => String(s).replace(/</g, '&lt;'), TM = x => x, anSport = x => x, anMin = x => x, toAm = x => x, VS = x => x, window = {};" + f('function agreeHtml', 'function actBoard()') \
            + "const S = JSON.parse(process.argv[1]); console.log(agreeHtml([]) + '|' + agreeHtml([{start: 'a', sport: 'nba', signals: [{kind: 'SYSTEM', text: ''}, {kind: 'KALSHI', text: 'moved'}], bet: 'X <b>', game: 'g', words: 'w', call: 'c', price: .5}]) + laneStates(S) + laneStates(null));"
        o = subprocess.run([NODE, '-e', code, json.dumps(settings(wind1014=dict(mode='off'), vrest8_1h=dict(bet_from=180)))], capture_output=True, text=True, timeout=30); self.assertEqual(o.returncode, 0, o.stderr); t = o.stdout
        for w in ('SYSTEM + KALSHI', 'X &lt;b>', 'the stake does not go up', '>OFF<', '>BY HAND<', '>AUTO<', 'from 3 hours before', 'NHL late exchange price'): self.assertIn(w, t)
        self.assertTrue(t.startswith('|')); self.assertNotIn('undefined', t); self.assertNotRegex(f('.an-sec.an-agree', '.an-t .an-p'), r'red|green')
        self.assertLess(h.index('${agreeHtml(M.agree)}'), h.index('aria-label="Act now"'))


if __name__ == '__main__': unittest.main()

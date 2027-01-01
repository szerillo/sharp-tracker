"""Jan 1 (Sean: 6% across the board): the page's bet-to and limits. Never more than 6% worse than the flag price, a lane's own limit when it is tighter, the numbers from
sharp/lane_settings.json. On Sean's Mac it is also held against tools/betting/price_limit.py row by row. The page's own JS runs in node.
Run: python3 -m unittest tests.test_price_limit_0101"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import book_filter as BF
NODE = shutil.which('node') or next((p for p in [os.path.expanduser('~/.openclaw/tools/node/bin/node')] if os.path.exists(p)), None)
S = json.load(open(os.path.join(ROOT, 'sharp', 'lane_settings.json'))); MAC = os.environ.get('PRICE_LIMIT_MAC') or os.path.expanduser('~/.openclaw/workspace/tools/betting')
GRID = [round(.05 + i * .0061, 4) for i in range(108)]
B2B, GAP = 'nba_threes_under_dog_b2b', 'nba_threes_under_gap'
def prob(a): a = float(a); return -a / (-a + 100) if a < 0 else 100 / (a + 100)
def rows():
    out = []
    for p in GRID:
        out += [dict(id='pr:x', market='prop_threes', sport='nba', lane=l, price=p) for l in (B2B, GAP, 'nba_reb_under_star_home_or_dog', 'nhl_saves_under_gap', 'nhl_assists_gap', 'none')]
        out += [dict(id='s:1', market='total', sport='nfl', rule='wind1014', cat='system B', price=p), dict(id='cv:1', market='1h_total', sport='cbb', cat='curve', price=p)]
        out += [dict(id='p:1', market='total', sport='soccer', cat='sharp A', price=p, **k) for k in (dict(fair_at_flag=p + .01), dict(fair_at_flag=p - .01), dict(fair=p + .2), dict(), dict(limit_fair=dict(p=p + .004), fair=.9), dict(limit_fair=dict(p=None), fair=p))]
    return out


@unittest.skipUnless(NODE, 'no node')
class Page(unittest.TestCase):
    def js(self, body, data):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'r.js'); open(p, 'w').write("const AN = require(process.argv[2]), BFJ = require(process.argv[3]), I = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n" + body)
            o = subprocess.run([NODE, p, os.path.join(ROOT, 'portal', 'act_now.js'), os.path.join(ROOT, 'portal', 'book_filter.js')], input=json.dumps(data), capture_output=True, text=True, timeout=60)
        self.assertEqual(o.returncode, 0, o.stderr); return json.loads(o.stdout)

    def caps(self, R, s=S): return self.js('console.log(JSON.stringify(I.R.map(r => { const c = AN.laneCap(r, r.price, r.lane, I.S); return [c, AN.betTo(r.price, c), AN.amIn(c), AN.amIn(AN.betTo(r.price, c))]; })))', dict(R=R, S=s))

    def test_six_percent_everywhere(self):
        for r, (c, b, a, ba) in zip(rows(), self.caps(rows())):
            p = r['price']; self.assertLessEqual(c, p * 1.06 + 1e-9, r); self.assertLessEqual(b, c + 1e-9); self.assertLessEqual(b, p + .03001); self.assertLessEqual(prob(a), c + 3e-4 * (c == .714) + 1e-9); self.assertLessEqual(prob(ba), b + 3e-4 * (b == .714) + 1e-9)
            if r['id'] == 'pr:x': self.assertLessEqual(c, p + S['price_limits']['props']['lanes'].get(r['lane'], S['price_limits']['props']['default']) / 100 + 1e-4)
            f = r.get('limit_fair', {}).get('p') or ('limit_fair' not in r and (r.get('fair') or r.get('fair_at_flag')))
            if r['sport'] == 'soccer': self.assertLessEqual(c, (f or p) + 1e-4)

    def test_the_settings_decide(self):
        j = json.loads(json.dumps(S)); j['price_limits'] = dict(max_worse_pct=4, props=dict(default=3, lanes={GAP: 0.5})); R = [dict(id='pr:x', lane=GAP, price=.5), dict(id='s:1', price=.5)]
        self.assertEqual([x[0] for x in self.caps(R, j)], [.505, .52])
        for bad in (None, dict(max_worse_pct=9, props=dict(default=9, lanes={})), dict(max_worse_pct='x'), 'x'): j['price_limits'] = bad; self.assertEqual([x[0] for x in self.caps(R, j)], [.53, .53], bad)

    def test_the_same_numbers_as_the_mac(self):
        """Page = pings = placers, row by row. Only where Sean's betting code is next to it."""
        if not os.path.exists(os.path.join(MAC, 'price_limit.py')): self.skipTest('no price_limit.py on this machine')
        R = rows(); code = "import sys, json; sys.path.insert(0, sys.argv[1]); import price_limit as L; print(json.dumps([[L.row_cap(r), f'{L.american_in(L.row_cap(r)):+d}'] for r in json.load(sys.stdin)]))"
        o = subprocess.run([sys.executable, '-c', code, MAC], input=json.dumps(R), capture_output=True, text=True); self.assertEqual(o.returncode, 0, o.stderr)
        for r, m, g in zip(R, json.loads(o.stdout), self.caps(R)): self.assertEqual(m, [g[0], g[2]], r)

    def test_page_ping_and_action_one_rounding_at_every_price(self):
        """Every American price from -250 to +400, a game line and the prop lanes. The page's bet-to = the Action note; the page's Max = the ping's Max; where the two limits are the same number,
        all three are. Nothing looser than before Jan 1."""
        if not os.path.exists(os.path.join(MAC, 'price_limit.py')) or not os.path.exists(os.path.join(MAC, 'public_betto_in')): self.skipTest('not next to the staged betting code')
        A = list(range(-250, -100)) + list(range(100, 401)); R = [dict(r, price=round(prob(a), 4)) for a in A for r in (dict(id='s:1', market='total', sport='nfl', cat='system B', rule='wind1014'), dict(id='pr:x', market='prop_threes', sport='nba', lane=B2B), dict(id='pr:x', market='prop_saves', sport='nhl', lane='nhl_saves_under_gap'))]
        code = ("import sys, json; sys.path.insert(0, sys.argv[1]); import action_api_log as A, bet_pings as P, price_limit as L; L.public_from = lambda: '2027-01-01T00:00:00Z'; A.bet_text = lambda r: None; out = []\n"
                "for r in json.load(sys.stdin):\n A._board_ids = lambda x: ['i']; A._board_px_of = lambda i: (r['price'], r); out.append([A.betto_x({}, 2000, '2027-01-05T00:00:00Z'), int(P.row_good_to(r)), L.row_cap(r)])\nprint(json.dumps(out))")
        o = subprocess.run([sys.executable, '-c', code, MAC], input=json.dumps(R), capture_output=True, text=True); self.assertEqual(o.returncode, 0, o.stderr[-1500:]); same = 0
        near = lambda p: -round(100 * p / (1 - p)) if p > .5 else round(100 * (1 - p) / p)
        for r, (act, ping, cap), (c, b, mx, bt) in zip(R, json.loads(o.stdout), self.caps(R)):
            p = r['price']; self.assertEqual((int(bt), int(mx)), (act, ping), r); self.assertEqual(c, cap)
            if b == c: self.assertEqual(act, ping); same += 1
            self.assertLessEqual(prob(act), prob(ping) + 1e-9, r)
            self.assertLessEqual(prob(act), prob(near(min(p + .03, .714))) + 1e-9, r); self.assertLessEqual(prob(ping), prob(near(min(p + .06, .714))) + 1e-9, r)
        self.assertEqual(len(A), 451); self.assertGreater(same, 1000)
        H = [dict(id='s:1', market='ml', sport='nfl', cat='system B', rule='wind1014', price=round(prob(a), 4)) for a in range(-900, -250)]      # past -250: no bet-to in either place
        o = subprocess.run([sys.executable, '-c', code.replace('int(P.row_good_to(r))', '0'), MAC], input=json.dumps(H), capture_output=True, text=True); self.assertEqual(o.returncode, 0, o.stderr[-1500:])
        self.assertEqual({x[0] for x in json.loads(o.stdout)}, {None}); self.assertEqual({x[1] for x in self.caps(H)}, {None})

    def test_past_250_is_skipped_like_the_placer_unless_our_fair_price_beats_it(self):
        now = 1767300000000; st = '2026-01-02T01:00:00Z'
        def go(a, fair, board, book=None, books=None):
            d = 1 + 100 / -a; pl = dict(key='k|player_threes|A B|under', lane=GAP, live=True, sport='nba', market='player_threes', player='A B', side='under', line=2.5, price=d, fair=fair, book='DK', game='A @ B', start=st, recheck=dict(ok=True), book_prices=dict(DK=d, FD=1 + 100 / -(book or a)))
            row = dict(id='pr:' + pl['key'], src='props', cat='lean C', rule=GAP, rec_lane=GAP, lane_tier='live', sport='nba', market='prop_threes', side='under', line=2.5, bet='A B under 2.5 threes', price=round(prob(a), 4), fair_at_flag=.5, venue='DK', size=.25, start=st, flagged='2026-01-01T20:00:00Z', board_status='bet', ctx={}, tags=[], game='A @ B')
            return self.js("globalThis.BookFilter = BFJ; if (I.BL.rows.length && I.books) I.BL.rows[0].bfq = BFJ.quote(I.BL.rows[0], I.books); const M = AN.build(I); console.log(JSON.stringify([M.act.props.map(x => x.cap), Object.values(M.notbet.props).flatMap(o => o.rows.map(x => x.reason))]))",
                           dict(now=now, PL=dict(rows=[pl], lanes=dict(live=[GAP], reset_from='2025-12-10T05:00:00Z')), BL=dict(rows=[row] if board else [], lane_settings=S), **({'books': books} if books else {})))
        for board in (True, False):      # on the board, and only in the live feed
            for a, f, bet in ((-251, .60, 0), (-300, .74, 0), (-300, .75, 0), (-300, None, 0), (-300, .7601, 1), (-250, .60, 1), (-240, None, 1)):
                act, no = go(a, f, board); self.assertEqual((len(act), no), (bet, [] if bet else ['past -250: skipped']), (board, a, f))
                if bet: self.assertEqual(act[0] is None, a < -250, a)      # a bet because our fair price beats it: shown, without a bet-to
        import importlib.util
        if os.path.exists(os.path.join(MAC, 'heavy_fav.py')):
            m = importlib.util.spec_from_file_location('hf', os.path.join(MAC, 'heavy_fav.py')); HF = importlib.util.module_from_spec(m); m.loader.exec_module(HF); C = [[round(.70 + i / 1000, 4), f] for i in range(0, 200, 3) for f in (None, .5, .72, .75, .80, .9)]
            self.assertEqual(self.js('console.log(JSON.stringify(I.map(([p, f]) => AN.heavySkip(p, f))))', C), [HF.skip_reason(p, f) is not None for p, f in C])

    def test_a_reader_never_sees_a_bet_to_past_250(self):
        o = self.js("console.log(JSON.stringify([BFJ.quote({venue: 'DK', price: .75, px: {flag: {by: {DK: .75, FD: .78}, read: ['DK', 'FD']}}}, ['FD']).block, AN.reasonWords({verdict: 'WATCHING', why: 'heavy favorite: worse than -250 and our fair price does not beat it'}, {})]))", {})
        self.assertNotIn('bet to', o[0]); self.assertEqual(o[1], 'past -250: skipped'); 
        # the page's own row, run in node: with a bet-to and without
        h = open(os.path.join(ROOT, 'index.html')).read(); i = h.index('function anActRow(x) {'); j = h.index('\nfunction ', i + 10)
        o = self.js("const ActNow = AN, window = {}, SY = null, esc = s => s, VS = s => s, toAm = AN.amOf, TM = () => '', anSport = () => '', anMin = () => '', xaOn = () => false, xaItem = () => false, RF = () => '', eitherNote = () => '', eitherMl = () => '', anAgainst = () => '', unitText = () => '', UNIT = 1;\n" + h[i:j] + "\nconst r = (p, c) => anActRow({fam: 'props', price: p, cap: c, venue: 'DK', words: 'w', bet: 'b', id: 'i'}); console.log(JSON.stringify([r(.5, .52), r(.75, null)]))", {})
        self.assertIn('bet to <b>-108</b>', o[0]); self.assertNotIn('bet to', o[1]); self.assertIn('-300', o[1])

    def test_the_systems_board_has_no_bet_to_past_250(self):
        """priceOf() of index.html, run in node: the line a system bet can be chased to."""
        h = open(os.path.join(ROOT, 'index.html')).read(); i = h.index('function priceOf(f, g) {'); j = h.index('\n}\n', i) + 3; am = next(l for l in h.splitlines() if l.startswith('const prob = '))
        o = self.js("const ActNow = AN, window = {}, esc = s => s, VS = s => s, toAm = AN.amOf, bfOn = () => false, betText = f => f.side + ' ' + f.line, am = p => (p > 0 ? '+' : '') + p;\n" + am + "\n" + h[i:j] +
                    "\nconsole.log(JSON.stringify(I.map(([a, b]) => priceOf({price: a, venue: 'DK', side: 'under', line: 45.5, bet_to: {line: 45, price: b, venue: 'FD', steps: 1}}, {}))))", [[-200, -290], [-200, -251], [-200, -250], [-250, -250], [-110, -120], [130, 120], [-320, -290], [-320, -240]])
        self.assertEqual(['Bet to' in x for x in o], [False, False, True, True, True, True, False, False]); self.assertIn('under 45 -250', o[2]); self.assertIn('-320', o[6])

    def test_every_bet_to_of_the_page_is_known(self):
        """A new place that prints one must be looked at: index.html has two, anActRow (its cap is null past -250) and priceOf."""
        h = re.sub(r'(?m)(^|\s)//.*$', '', open(os.path.join(ROOT, 'index.html')).read()); self.assertEqual(len(re.findall(r'(?i)bet to:?\s*(?:</b>|<b>)', h)), 2)
        for f in ('portal/expert_agree.js', 'portal/portal-kit.js', 'portal/fit.js', 'record_card.html'):
            p = os.path.join(ROOT, f)
            if os.path.exists(p): self.assertNotRegex(re.sub(r'(?m)(^|\s)//.*$', '', open(p).read()), r'(?i)bet to:?\s*(</b>|<b>|\$\{)|betTo', f)

    def test_the_slam_hot_favorite_exception(self):
        """Tennis, Grand Slams only: a bet to -250 as any other; past it only when our fair price beats the price, and then without a Bet to."""
        for a, f, bet in ((-240, None, 1), (-250, .6, 1), (-290, .72, 0), (-290, None, 0), (-290, .76, 1), (-400, .82, 1)):
            r = dict(id='t:1', src='tennis', sport='tennis', cat='tennis', rule='tennis_hot_fav_slam', lane='tennis_hot_fav_slam', lane_tier='live', tour_level='ATP main', board_status='bet', size=.1, price=round(prob(a), 4), fair_at_flag=f, venue='FD', start='2026-01-02T01:00:00Z', market='ml', side='home', ctx={}, tags=[], game='A B vs C D', bet='A B')
            s = json.loads(json.dumps(S)); s['lanes']['tennis_hot_fav_slam'] = dict(mode='hand', words='Slam hot favorite', u=.1)
            act, no = self.js("const M = AN.build(I); console.log(JSON.stringify([Object.values(M.act).flat().map(x => x.cap), Object.values(M.notbet).flatMap(o => Object.values(o)).flatMap(o => o.rows.map(x => x.reason))]))", dict(now=1767300000000, PL=dict(rows=[], lanes=dict(live=['tennis_hot_fav_slam'], reset_from='2025-12-10T05:00:00Z')), BL=dict(rows=[r], lane_settings=s), tennisPaused=False))
            self.assertEqual(len(act), bet, (a, f, no))
            if bet: self.assertEqual(act[0] is None, a < -250, a)
            else: self.assertEqual(no, ['past -250: skipped'])

    def test_a_reader_past_the_lanes_own_cents_is_told(self):
        cap = round(.5 + S['price_limits']['props']['lanes'][GAP] / 100, 4)      # never typed: the file decides
        now = 1767300000000; pl = dict(key='k|player_threes|A B|under', lane=GAP, live=True, sport='nba', market='player_threes', player='A B', side='under', line=2.5, price=2.0, book='DK', game='A @ B', start='2026-01-02T01:00:00Z', recheck=dict(ok=True), book_prices=dict(DK=2.0, FD=1 / (cap + .004)))
        g = lambda books: self.js("globalThis.BookFilter = BFJ; const M = AN.build(I); console.log(JSON.stringify([M.act.props.map(x => [x.price, x.cap, x.placer_cap]), Object.values(M.notbet.props).flatMap(o => o.rows.map(x => x.reason))]))", dict(now=now, PL=dict(rows=[pl], lanes=dict(live=[GAP])), BL=dict(rows=[], lane_settings=S), books=books))
        self.assertEqual(g(['DK']), [[[.5, cap, cap]], []]); self.assertEqual(g(['FD']), [[], ['past the bet-to at your books']])

    def test_python_and_js_filter_agree_and_old_records_stay(self):
        P = GRID + [.714, .75]; o = self.js('console.log(JSON.stringify(I.map(p => [BFJ.betTo(p), BFJ.betTo(p, "2026-12-31T00:00:00Z"), BFJ.betTo(p, "2027-01-03T00:00:00Z")])))', P)
        for p, x in zip(P, o):
            self.assertEqual(x, [BF.bet_to(p), BF.bet_to(p, '2026-12-31T00:00:00Z'), BF.bet_to(p, '2027-01-03T00:00:00Z')]); self.assertEqual(x[0], x[2])
            self.assertEqual(x[1], p if p >= .714 else round(min(p + .03, .714), 4)); self.assertLessEqual(x[0], max(p, p * 1.06) + 1e-9)


if __name__ == '__main__': unittest.main()

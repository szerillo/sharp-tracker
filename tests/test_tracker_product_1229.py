"""12/29 (Sean, four calls on the tracker):
  C. "The public bet [to] I would put +3 instead of +6": the board's BET TO = the flag price + 3 points, never past -250. Advice text
     only; the placer's order limits mirrored in portal/act_now.js (PROP_SLACK, EXPERT_SLACK) are not changed by it (PROP_SLACK went 5 to 3 cents later on 12/29, Sean).
  D. "NHL Sharp we havent been betting but want to see it with all mains on tracker": NHL sharp A stays TRACKED (size 0, never bet,
     alerts off) and is listed in MAIN_TRACKED so the page shows it beside the bet lanes with its own record.
  E. "bet back fine moving to paper yeah": college basketball bet back is a PAPER lane; its whole history is out of the record.
  B. the book filter on the upcoming board: a pick with no price at the reader's books, or only a price past the bet-to, is NOT BETTING
     with that reason; with every book on nothing changes.
Run: python3 -m unittest tests.test_tracker_product_1229"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT, book_filter as BF, private_guard as PV
NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)
read = lambda *p: open(os.path.join(ROOT, *p)).read()
NOW = '2026-12-29T18:00:00Z'
LANES = dict(live=['nba_under_good_home_over', 'nba_threes_under_dog_b2b'], reset_from='2026-12-10T05:00:00Z')


def sysrow(i, **k):
    r = dict(id=f's:{i}', src='system', cat='system A', rule='nba_under_good_home_over', sport='nba', event_id=f'e{i}', game='SA @ NO', start='2026-12-30T00:00:00Z',
             market='total', side='under', line=225.5, venue='Novig', price=0.5025, won=None, size=0.25, tags=['no signal against'], board_status='bet', board_why='', ctx={})
    r.update(k); return r


ROWS = [sysrow(1),                                                                              # flagged at Novig 0.5025: bet to 0.5325
        sysrow(2, price=0.70), sysrow(3, price=0.75),                                           # never past -250; already past it shows itself
        sysrow(4, px=dict(flag=dict(by={'Novig': 0.5025, 'FD': 0.5238, 'DK': 0.5455}, read=['Novig', 'Kalshi', 'FD', 'Caesars', 'DK'])))]
JS = r"""
const BFJ = require(process.argv[3]); globalThis.BookFilter = BFJ;
const AN = require(process.argv[2]); const I = JSON.parse(require('fs').readFileSync(0, 'utf8')); const out = {};
for (const [name, books] of Object.entries(I.cases)) {
  const rows = books ? BFJ.view(I.rows, books) : I.rows;
  const M = AN.build({BL: {rows, placed: {rows: []}}, PL: I.PL, CV: null, PC: null, EX: [], now: Date.parse(I.now), skipped: new Set(), books: books && !BFJ.isAll(books) ? books : null});
  const nb = {}; for (const o of Object.values(M.notbet)) for (const g of Object.values(o)) for (const x of g.rows) nb[x.id] = [x.reason, !!x.books_off];
  out[name] = {act: M.act.systems.map(x => [x.id, x.price, x.venue, x.cap, x.flag_venue || null]), notbet: nb, n: M.n};
}
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(NODE, 'node not installed')
class Board(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            js = os.path.join(d, 'run.js'); open(js, 'w').write(JS)
            inp = json.dumps(dict(rows=ROWS, PL=dict(rows=[], lanes=LANES), now=NOW, cases={'published': None, 'all': list(BF.ALL), 'fd': ['FD'], 'exch': list(BF.EXCHANGES), 'dk': ['DK'], 'none': []}))
            p = subprocess.run([NODE, js, os.path.join(ROOT, 'portal', 'act_now.js'), os.path.join(ROOT, 'portal', 'book_filter.js')], input=inp, capture_output=True, text=True, timeout=60)
        assert p.returncode == 0, p.stderr[-1500:]
        cls.o = json.loads(p.stdout)

    def test_bet_to_is_flag_plus_3_points(self):
        a = {x[0]: x for x in self.o['published']['act']}
        self.assertEqual([a[f's:{i}'][3] for i in (1, 2, 3, 4)], [0.5325, 0.714, 0.75, 0.5325])
        self.assertEqual([a[f's:{i}'][1:3] for i in (1, 4)], [[0.5025, 'Novig'], [0.5025, 'Novig']])

    def test_every_book_on_is_the_published_board(self):
        self.assertEqual(self.o['all'], self.o['published'])

    def test_fanduel_only(self):
        o = self.o['fd']       # only s:4 stored FanDuel's price: 0.5238, inside its bet-to 0.5325, so it is still a bet, at FanDuel
        self.assertEqual(o['act'], [['s:4', 0.5238, 'FD', 0.5325, 'Novig']])
        self.assertEqual({k: v for k, v in o['notbet'].items()}, {f's:{i}': ['no price recorded at your books', True] for i in (1, 2, 3)})

    def test_a_price_past_the_bet_to_is_not_a_bet(self):
        o = self.o['dk']       # DraftKings had 0.5455 on s:4: past 0.5325
        self.assertEqual(o['act'], []); self.assertEqual(o['notbet']['s:4'], ['past the bet-to at your books (DraftKings -120, bet to -114)', True])

    def test_exchanges_only(self):
        o = self.o['exch']     # every row was flagged at Novig: all four stay, at the flag price
        self.assertEqual([x[:4] for x in o['act']], [x[:4] for x in self.o['published']['act']])

    def test_nothing_selected(self):
        o = self.o['none']; self.assertEqual((o['act'], o['n']), ([], 0))
        self.assertEqual(set(v[0] for v in o['notbet'].values()), {'no book or exchange is switched on'}); self.assertEqual(len(o['notbet']), 4)


class BetTo(unittest.TestCase):
    def test_one_number_in_three_places(self):
        a, b = read('portal', 'act_now.js'), read('portal', 'book_filter.js')
        self.assertIn('const BET_TO_PTS = 0.03;', a); self.assertIn('const BET_TO_PTS = 0.03, BET_TO_CEIL = 0.714;', b); self.assertEqual(BF.BET_TO_PTS, 0.03)

    def test_the_placers_order_limits_are_not_touched(self):
        self.assertIn('const HARD_CEILING = 0.714, EXPERT_SLACK = 0.03, PROP_SLACK = 0.03;', read('portal', 'act_now.js'))

    def test_the_page_says_bet_to(self):
        s = read('index.html'); self.assertIn('bet to <b>${toAm(cap)}</b>', s); self.assertNotIn('good to <b>', s)


class NhlSharpWithTheMains(unittest.TestCase):
    def test_status_is_unchanged_tracked_never_bet(self):
        self.assertEqual(LT.MAIN_TRACKED, ('sharp A nhl',))
        self.assertTrue(LT.is_tracked('sharp A nhl')); self.assertEqual(LT.lane_status('sharp A nhl'), 'tracked')
        self.assertNotIn('sharp A nhl', LT.LIVE_LANES); self.assertIn('sharp A nhl', LT.NO_ALERT_LANES)      # never bet, alerts stay off

    def test_its_whole_history_is_its_record(self):
        for start in ('2026-11-03T00:00:00Z', '2026-12-28T00:00:00Z'):
            b = dict(id='p:x', src='sharp', cat='sharp A', sport='nhl', start=start, flagged=start, price=0.51, won=0)
            LT.apply(b); LT.stamp_record(b)
            self.assertEqual((b['lane'], b['lane_tier'], b['in_record'], b['rec_lane'], b.get('alert_off')), ('sharp A nhl', 'tracked', True, 'sharp A nhl', True))

    def test_the_page_shows_it_beside_the_bet_lanes(self):
        k, i, b = read('portal', 'skin.js'), read('index.html'), read('sharp', 'bet_log.py')
        self.assertIn('main_tracked=list(LT.MAIN_TRACKED)', b)
        for s in (k, i): self.assertIn("record_lanes.main_tracked : ['sharp A nhl']", s)
        self.assertIn("block(n, L, names.length + i, true)", k); self.assertIn('!MT.includes(r.rec_lane)', k)      # its own card; not also inside 'other sports'
        self.assertIn('Tracked, not bet · shown beside the bets, not in the totals above', i)


class BetBackToPaper(unittest.TestCase):
    def row(self, sport='cbb', rule='bet back', start='2026-11-02T08:00:00Z'):
        return dict(id=f'w:1|spread|back', src='watch', cat='watch', rule=rule, sport=sport, start=start, flagged=start, venue='Kalshi', price=0.52, won=1, size=0.0)

    def test_college_basketball_bet_back_is_a_paper_lane_over_its_whole_history(self):
        for start in ('2026-11-02T08:00:00Z', '2026-12-30T00:00:00Z'):
            b = self.row(start=start); LT.apply(b); LT.stamp_record(b)
            self.assertEqual((b['lane'], b['lane_tier'], b['rec_lane'], b['in_record']), ('bet back cbb', 'paper', 'bet back cbb', False))
            self.assertIn('lane is paper or retired now', b['record_why']); self.assertIn('Sean', b['lane_why'])
            self.assertEqual((b['src'], b['cat'], b['size']), ('watch', 'watch', 0.0))      # still a market signal: no size, the tag tables that read it are unchanged
        self.assertEqual(LT.lane_status('bet back cbb'), 'paper'); self.assertFalse(LT.counts_in_record('bet back cbb')); self.assertNotIn('bet back cbb', LT.LIVE_LANES)

    def test_other_signals_and_other_sports_stay_watch_signals(self):
        for b in (self.row(sport='nba'), self.row(rule='Kalshi move'), self.row(sport='cfb')):
            LT.apply(b); LT.stamp_record(b)
            self.assertNotIn('lane', b); self.assertEqual((b['in_record'], b['rec_lane'], b['record_why']), (False, None, 'watch signal: never in the record'))

    def test_never_a_lane_a_placer_could_read_as_a_bet(self):
        self.assertIsNone(LT.lane_of(self.row()))                                           # lane_of (what the bet gates read) still says: not a lane
        PV.check_board(dict(rows=[dict(self.row(), board_status='paper', board_why='paper or watch only: not a bet')]))

    def test_the_page_lists_it_under_paper(self):
        s = read('index.html')
        self.assertIn("if (b.src === 'watch' && b.lane_tier === 'paper' && b.rec_lane) return 'paper';", s); self.assertIn("'bet back cbb': 'CBB bet back (market signal, paper)'", s)


if __name__ == '__main__': unittest.main()

"""12/29 (Sean): the book filter and the price rule (sharp/book_filter.py, portal/book_filter.js, docs/PRICE_RULES.md).
Three rows worked by hand, then the same rows through the Python module and through the page's own JS (node; skipped when missing).

  Row 1  prop, won.  Flag prices (decimal): DK 2.10, FD 1.95, Caesars 1.90.
         all books   -> DK, cost 1/2.10 = 0.4762, plus money: risk 1u, win 0.5238/0.4762 = +1.100u
         bet-to      -> 0.4762 x 1.06 = 0.5047 (6% worse at most, Jan 1; + 0.03 = 0.5062)
         no DK       -> FD, cost 1/1.95 = 0.5128: past the bet-to, the board refused it, so it is left out
         Caesars     -> cost 1/1.90 = 0.5263: past the bet-to, left out
  Row 2  prop, lost. DK 1.80, FD 1.74; Caesars was read and had no line.
         all books   -> DK, cost 0.5556, favourite: lose 0.5556/0.4444 = -1.250u
         bet-to      -> 0.5556 + 0.03 = 0.5856
         no DK       -> FD, cost 0.5747 (inside), favourite: lose 0.5747/0.4253 = -1.351u
         Caesars     -> no line: not a bet for that reader
  Row 3  an older row that stored only the best book: DK at 0.4545 (+120), won.
         all books   -> +0.5455/0.4545 = +1.200u
         no DK       -> not countable (the other books' prices were never stored); never a win or a loss
  Exchanges only: no exchange was read on any of the three rows -> 3 not countable.

  All books:  3 bets, 2-1, +1.100 - 1.250 + 1.200 = +1.050u on 3.250u risked = +32.3%
  No DK:      1 bet, 0-1, -1.351u on 1.351u risked = -100%; 1 past the bet-to, 1 not countable
  Caesars:    no bet; 1 past the bet-to, 1 no line, 1 not countable
Run: python3 -m unittest tests.test_book_filter_1229"""
import json, os, shutil, subprocess, sys, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import book_filter as BF, private_guard as PV
NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)

R1 = dict(id='pr:1', src='props', venue='DK', price=round(1 / 2.10, 4), won=1, px=BF.props_px({'DK': 2.10, 'FD': 1.95, 'Caesars': 1.90}, '2026-12-29T00:00:00Z'))
R2 = dict(id='pr:2', src='props', venue='DK', price=round(1 / 1.80, 4), won=0, px=BF.props_px({'DK': 1.80, 'FD': 1.74}, '2026-12-29T00:00:00Z'))
R3 = dict(id='pr:3', src='props', venue='DK', price=0.4545, won=1)
ROWS = [R1, R2, R3]
HAND = {
    'all':      (BF.ALL,              dict(n=3, w=2, l=1, units=1.050, risked=3.250, roi=32.3, no_line=0, unknown=0)),
    'no_dk':    ([v for v in BF.ALL if v != 'DK'], dict(n=1, w=0, l=1, units=-1.351, risked=1.351, roi=-100.0, no_line=0, unknown=1, past=1)),
    'caesars':  (['Caesars'],         dict(n=0, w=0, l=0, units=0.0, risked=0.0, roi=None, no_line=1, unknown=1, past=1)),
    'exchange': (BF.EXCHANGES,        dict(n=0, w=0, l=0, units=0.0, risked=0.0, roi=None, no_line=0, unknown=3)),
}


class Math(unittest.TestCase):
    def check(self, got, want, who):
        for k, v in want.items():
            if isinstance(v, float): self.assertAlmostEqual(got[k], v, places=2, msg=f'{who} {k}')
            else: self.assertEqual(got[k], v, f'{who} {k}')

    def test_three_rows_by_hand(self):
        for name, (chosen, want) in HAND.items(): self.check(BF.record(ROWS, chosen), want, name)

    def test_each_row(self):
        self.assertEqual(BF.price_for(R1, BF.ALL), ('ok', 0.4762, 'DK')); self.assertEqual(BF.price_for(R1, ['FD', 'Caesars']), ('ok', 0.5128, 'FD'))
        self.assertEqual(BF.price_for(R2, ['Caesars']), ('no_line', None, None)); self.assertEqual(BF.price_for(R2, ['Caesars', 'Novig']), ('unknown', None, None))
        self.assertEqual(BF.price_for(R3, ['FD', 'Caesars']), ('unknown', None, None)); self.assertEqual(BF.price_for(R3, ['DK']), ('ok', 0.4545, 'DK'))
        self.assertEqual(BF.price_for(R3, []), ('unknown', None, None))
        self.assertAlmostEqual(BF.flat_units(0.4762, 1), 1.100, places=3); self.assertAlmostEqual(BF.flat_units(0.5556, 0), -1.250, places=3)
        self.assertEqual(BF.flat_units(0.52, 0.5), 0.0); self.assertIsNone(BF.flat_units(0.52, None)); self.assertIsNone(BF.flat_units(None, 1))

    def test_a_filter_never_turns_a_row_it_cannot_price_into_a_result(self):
        r = BF.record(ROWS, ['FD']); self.assertEqual((r['n'], r['graded'], r['unknown'], r['past']), (1, 1, 1, 1))
        self.assertEqual(BF.record([dict(venue='no-vig (Pinnacle)', price=0.5, won=1)], BF.ALL)['unknown'], 1)      # a no-vig number is not a price anyone could bet
        self.assertEqual(BF.record([dict(venue='Pinnacle', price=0.5, won=1)], BF.ALL)['n'], 0)

    def test_venue_names(self):
        self.assertEqual([BF.canon(x) for x in ('fanduel', 'DK', 'williamhill_us', 'Polymarket', 'betrivers', '↗', None)], ['FD', 'DK', 'Caesars', 'Polymarket', None, None, None])

    def test_bet_to_is_flag_plus_3_points_never_past_250(self):
        self.assertEqual([BF.bet_to(x) for x in (0.5238, 0.70, 0.714, 0.75, None, 0, 1)], [0.5538, 0.714, 0.714, 0.75, None, None, None])
        self.assertEqual((BF.BET_TO_PTS, BF.BET_TO_CEIL), (0.03, 0.714))

    def test_an_open_pick_for_a_reader(self):
        # Row 1 was flagged at DK 0.4762, so its bet-to is 0.5047 (6% worse; +3 points is 0.5062). FanDuel had 0.5128: a price, but past the bet-to.
        q = BF.quote(R1, ['FD']); self.assertEqual((q['status'], q['price'], q['venue'], q['bet_to'], q['inside']), ('ok', 0.5128, 'FD', 0.5047, False)); self.assertIn('past the bet-to', q['block'])
        q = BF.quote(R1, ['DK', 'FD']); self.assertEqual((q['price'], q['venue'], q['inside'], q['block']), (0.4762, 'DK', True, None))
        # Row 2 was flagged at DK 0.5556 (bet to 0.5856); FanDuel 0.5747 is inside it
        q = BF.quote(R2, ['FD']); self.assertEqual((q['price'], q['bet_to'], q['inside'], q['block']), (0.5747, 0.5856, True, None))
        self.assertEqual(BF.quote(R2, ['Caesars'])['block'], 'none of your books had this line at the flag')
        self.assertEqual(BF.quote(R3, ['FD', 'Novig'])['block'], 'no price recorded at your books')
        self.assertEqual(BF.quote(R1, [])['block'], 'no book or exchange is switched on')

    def test_nothing_selected_counts_nothing(self):
        r = BF.record(ROWS, []); self.assertEqual((r['n'], r['graded'], r['unknown'], r['no_line'], r['units']), (0, 0, 3, 0, 0.0))

    def test_a_rows_own_price_is_its_flag_price_at_its_venue(self):
        sharp = dict(venue='Polymarket', price=0.51, won=1, px=dict(flag=dict(by={'Novig': 0.52, 'FD': 0.535}, read=['Novig', 'Kalshi', 'FD', 'Caesars', 'DK'])))
        self.assertEqual(BF.price_for(sharp, ['Polymarket', 'FD']), ('ok', 0.51, 'Polymarket')); self.assertEqual(BF.price_for(sharp, ['FD', 'Caesars']), ('ok', 0.535, 'FD'))
        self.assertEqual(BF.price_for(sharp, ['Caesars', 'DK']), ('no_line', None, None)); self.assertEqual(BF.price_for(sharp, ['ProphetX']), ('unknown', None, None))

    def test_history_start_dates(self):
        R = [dict(R1, flagged='2026-12-18T01:00:00Z'), dict(R2, flagged='2026-12-17T23:00:00Z'), dict(R3, flagged='2026-11-06T00:00:00Z'), dict(venue='Pinnacle', price=0.5, flagged='2026-10-01T00:00:00Z')]
        self.assertEqual(BF.starts(R), {'DK': '2026-11-06', 'FD': '2026-12-17', 'Caesars': '2026-12-18'})

    def test_px_passes_the_private_guard(self):
        PV.check_board(dict(rows=[dict(R1, board_status='bet', board_why='')]))
        self.assertFalse(set(PV.ROW_KEYS) & {'px'})


class Moments(unittest.TestCase):
    """The price rule's four moments from a tape series. Flag 12:00, start 15:00 (unix seconds from 0 for reading ease)."""
    T0, ST = 12 * 3600, 15 * 3600
    S = {'FD': [(T0 - 600, 0.50), (T0 + 600, 0.51), (T0 + 3900, 0.53), (ST - 4000, 0.54), (ST - 300, 0.56)],
         'DK': [(T0 - 1500, 0.49), (T0 + 200, 0.495), (T0 + 1600, 0.50)],             # last quote before the flag is 25 minutes old: no flag price
         'Novig': [(T0 - 60, 0.505), (T0 + 300, 0.507), (T0 + 3600, 0.52), (ST - 3700, 0.525)],
         'Pinnacle': [(T0 - 60, 0.5)]}                                                # a reference, never a price in the record

    def test_four_moments(self):
        px = BF.moments(self.S, self.T0, self.ST, read=('DK', 'FD', 'Caesars', 'Novig', 'Kalshi'))
        self.assertEqual(px['flag']['by'], {'FD': 0.50, 'Novig': 0.505}); self.assertEqual(px['flag']['read'], ['Caesars', 'DK', 'FD', 'Kalshi', 'Novig'])
        self.assertEqual(px['p5']['by'], {'FD': 0.51, 'Novig': 0.507})                 # DK's quote 200 s after the flag is before the 5-minute mark; its next is 26+ min after
        self.assertEqual(px['p60']['by'], {'FD': 0.53, 'Novig': 0.52})
        self.assertEqual(px['t60']['by'], {'FD': 0.54, 'Novig': 0.525})
        self.assertEqual(BF.price_for(dict(px=px), ['DK', 'Caesars']), ('no_line', None, None))
        self.assertEqual(BF.price_for(dict(px=px), ['FD', 'DK'], 'p60'), ('ok', 0.53, 'FD'))

    def test_a_moment_after_the_start_or_before_the_flag_is_left_out(self):
        px = BF.moments(self.S, self.ST - 1800, self.ST)                               # flagged 30 minutes before the start
        self.assertNotIn('p60', px); self.assertNotIn('t60', px)
        self.assertEqual(BF.moments(self.S, self.ST + 10, self.ST), {}); self.assertEqual(BF.moments({}, self.T0, self.ST), {})

    def test_props_px(self):
        px = BF.props_px({'FD': 1.96, 'DK': 1.85, 'Caesars': 1.82, 'BetRivers': 1.9}, 't')
        self.assertEqual(px['flag']['by'], {'FD': 0.5102, 'DK': 0.5405, 'Caesars': 0.5495}); self.assertEqual(px['flag']['read'], ['Caesars', 'DK', 'FD'])
        self.assertIsNone(BF.props_px({}, 't')); self.assertIsNone(BF.props_px(None, 't'))


JS = r"""
const BFJ = require(process.argv[2]); const I = JSON.parse(require('fs').readFileSync(0, 'utf8')); const out = {};
for (const [k, ch] of Object.entries(I.sets)) out[k] = BFJ.record(I.rows, ch);
const open = {id: 'open', venue: 'DK', price: 0.5, won: null};
out._view = BFJ.view(I.rows.concat([open]), I.sets.no_dk).map(r => [r.id, r.venue, r.price, r.units, r.bfq ? r.bfq.block : null]);
out._left = BFJ.leftOut(I.rows, I.sets.no_dk);
out._allSame = BFJ.view(I.rows, BFJ.ALL) === I.rows;
out._none = {view: BFJ.view(I.rows.concat([open]), []).map(r => [r.id, r.bfq && r.bfq.block]), left: BFJ.leftOut(I.rows, []), rec: BFJ.record(I.rows, [])};
out._quote = [[0, ['FD']], [0, ['DK', 'FD']], [1, ['FD']], [1, ['Caesars']], [2, ['FD', 'Novig']], [0, []]].map(([i, ch]) => { const q = BFJ.quote(I.rows[i], ch); return [q.status, q.price, q.venue, q.betTo, q.inside, q.block]; });
out._betTo = [0.5238, 0.70, 0.714, 0.75, null].map(BFJ.betTo);
out._starts = BFJ.starts(I.rows.map((r, i) => Object.assign({}, r, {flagged: ['2026-12-18T01:00:00Z', '2026-12-17T23:00:00Z', '2026-11-06T00:00:00Z'][i]})));
out._pts = [BFJ.BET_TO_PTS, BFJ.BET_TO_CEIL];
console.log(JSON.stringify(out));
"""


@unittest.skipUnless(NODE, 'node not installed')
class Page(Math):
    def run_js(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            js = os.path.join(d, 'run.js'); open(js, 'w').write(JS)
            p = subprocess.run([NODE, js, os.path.join(ROOT, 'portal', 'book_filter.js')], input=json.dumps(dict(rows=ROWS, sets={k: list(v[0]) for k, v in HAND.items()})), capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-800:]); return json.loads(p.stdout)

    def test_three_rows_by_hand(self):
        o = self.run_js()
        for name, (_, want) in HAND.items(): self.check(o[name], want, 'page ' + name)

    def test_the_page_and_python_agree(self):
        o = self.run_js()
        for name, (chosen, _) in HAND.items():
            py = BF.record(ROWS, chosen)
            for k in ('n', 'graded', 'w', 'l', 'p', 'no_line', 'unknown', 'past'): self.assertEqual(o[name][k], py[k], f'{name} {k}')
            self.assertAlmostEqual(o[name]['units'], py['units'], places=3)

    def test_view_keeps_open_rows_and_reprices_graded_ones(self):
        o = self.run_js()
        self.assertEqual([x[0] for x in o['_view']], ['pr:2', 'open'])       # pr:1 is past the bet-to without DK, pr:3 cannot be priced: both left out
        self.assertEqual(o['_view'][0][1:3], ['FD', 0.5747])
        self.assertEqual(o['_view'][1][1:3], ['DK', 0.5]); self.assertEqual(o['_view'][1][4], 'no price recorded at your books')   # the open row keeps its flag price and says why it is not a bet here
        self.assertEqual((o['_left']['unknown'], o['_left']['no_line'], o['_left']['past']), (1, 0, 1))
        self.assertTrue(o['_allSame'])                                               # every book on: the very same rows, so the page reads as it did

    def test_nothing_selected_counts_nothing(self):
        o = self.run_js()['_none']
        self.assertEqual(o['view'], [['open', 'no book or exchange is switched on']]); self.assertEqual((o['left']['unknown'], o['rec']['n'], o['rec']['unknown']), (3, 0, 3))

    def test_an_open_pick_for_a_reader(self):
        o = self.run_js(); want = [(BF.quote(ROWS[i], ch)) for i, ch in ((0, ['FD']), (0, ['DK', 'FD']), (1, ['FD']), (1, ['Caesars']), (2, ['FD', 'Novig']), (0, []))]
        for got, w in zip(o['_quote'], want):
            self.assertEqual(got[:5], [w['status'], w['price'], w['venue'], w['bet_to'], w['inside']])
            self.assertEqual(bool(got[5]), bool(w['block']))
        self.assertEqual(o['_quote'][0][5], 'past the bet-to at your books (FanDuel -105, bet to -101)')

    def test_bet_to_is_flag_plus_3_points_never_past_250(self):
        o = self.run_js(); self.assertEqual(o['_betTo'], [0.5538, 0.714, 0.714, 0.75, None]); self.assertEqual(o['_pts'], [BF.BET_TO_PTS, BF.BET_TO_CEIL])

    def test_history_start_dates(self):
        self.assertEqual(self.run_js()['_starts'], {'DK': '2026-11-06', 'FD': '2026-12-17', 'Caesars': '2026-12-18'})

    def test_a_rows_own_price_is_its_flag_price_at_its_venue(self): pass

    def test_each_row(self): pass
    def test_venue_names(self): pass
    def test_px_passes_the_private_guard(self): pass
    def test_a_filter_never_turns_a_row_it_cannot_price_into_a_result(self): pass


class Wiring(unittest.TestCase):
    def test_page_loads_the_filter_and_all_books_is_the_default(self):
        s = open(os.path.join(ROOT, 'index.html')).read(); j = open(os.path.join(ROOT, 'portal', 'book_filter.js')).read()
        self.assertIn('portal/book_filter.js', s); self.assertIn('BookFilter.view(', s); self.assertIn("(['today', 'tracker'].includes(tab) ? bfBar() : '')", s)      # one selector, both the board and the history
        self.assertIn('the reference books still make the flags', s); self.assertIn('had no playable price at your books', s)
        self.assertIn("const ALL = BOOKS.concat(EXCHANGES)", j); self.assertIn('return ALL.slice()', j)      # nothing saved -> every book on

    def test_bet_log_stamps_px(self):
        s = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn('BF.props_px(', s); self.assertIn('BF.moments(', s)


if __name__ == '__main__': unittest.main()

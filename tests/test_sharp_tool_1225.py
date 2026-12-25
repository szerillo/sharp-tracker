"""12/25 sharp tool check: three safety checks and one note. No network, no data files.
  1. a sharp flag whose game never matched our schedule is not a board bet (new rows; a bet we hold stays a bet)
  2. venue prices attached to a flag carry their age; a board over 45 minutes old never feeds the 'paid less than fair' badge or the
     record at the venue price
  1b. a board bet past -250 that our fair price does not beat says so on the row (the call, size and record do not change)
  3. the +-1.5 price exemption in the system fill is for puck lines and run lines, not a football or basketball spread of 1.5
Run: python3 -m unittest tests.test_sharp_tool_1225"""
import datetime as dt, inspect, json, os, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_log as B, sharp_live as SL, systems as SY

NOW = dt.datetime(2026, 12, 26, 15, 0, tzinfo=dt.timezone.utc); LATER = '2026-12-26T20:00:00Z'


def flag(**k):
    r = dict(id='p:0xabc', src='sharp', cat='sharp B', size=0.25, start=LATER, tags=[], rule='a top-50 account', sport='soccer', event_id=None, side=None,
             market='ml', flagged='2026-12-26T14:00:00Z', price=0.892, bet='Will Manchester City FC vs. Hull City AFC end in a draw: No')
    r.update(k); return r


class Unmatched(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.saved = (B.OUT, B.SD, B.NOW)
        B.OUT = os.path.join(self.d.name, 'bet_log.json'); B.SD = self.d.name; B.NOW = NOW

    def tearDown(self):
        B.OUT, B.SD, B.NOW = self.saved; self.d.cleanup()

    def call(self, r, placed=None):
        if placed: open(os.path.join(B.SD, 'placed.jsonl'), 'w').write(json.dumps(placed) + '\n')
        B.board_status([r]); return r['board_status'], r['board_why']

    def test_no_game_match_is_not_a_bet(self):
        st, why = self.call(flag()); self.assertEqual(st, 'held'); self.assertIn('not matched to our schedule', why); self.assertIn('not a bet', why)
        st, why = self.call(flag(event_id='401', side=None)); self.assertEqual(st, 'held')        # a game but no side: still nothing to check against

    def test_matched_flag_is_still_a_bet(self):
        self.assertEqual(self.call(flag(event_id='401', side='home'))[0], 'bet')

    def test_old_rows_keep_their_call(self):
        self.assertEqual(self.call(flag(flagged='2026-12-19T14:50:59Z'))[0], 'bet')

    def test_a_bet_we_hold_stays_a_bet_with_a_note(self):
        st, why = self.call(flag(), placed=dict(id='f:1', match='p:0xabc', venue='Novig', price=0.77, size=0.25, placed='2026-12-26'))
        self.assertEqual(st, 'bet'); self.assertIn('we hold this', why); self.assertIn('not matched to our schedule', why)

    def test_paper_and_other_sources_untouched(self):
        self.assertEqual(self.call(flag(cat='sharp watch', size=0.0))[0], 'paper')
        self.assertEqual(self.call(dict(id='s:x', src='system', cat='system B', size=0.25, start=LATER, tags=[], rule='nhl_pl_fav_gap', event_id=None, side=None, flagged='2026-12-26T14:00:00Z'))[0], 'bet')
        self.assertFalse(B.unmatched(dict(id='c:401|ml|home', src='sharp', event_id=None, side=None, flagged='2026-12-26T14:00:00Z')))     # grade C rows come off our own board


    def test_past_minus_250_is_said_on_the_row_and_changes_nothing_else(self):
        sysrow = lambda **k: dict(dict(id='s:x', src='system', cat='lean C', size=0.25, start=LATER, tags=[], rule='xch_homedog_fade', event_id='401', side='away', market='ml', flagged='2026-12-26T13:40:00Z'), **k)
        r = sysrow(price=0.75562, fair_at_flag=0.7497); st, why = self.call(r); self.assertEqual(st, 'bet'); self.assertIn('-250 rule skips it', why); self.assertEqual(r['size'], 0.25)
        self.assertEqual(self.call(sysrow(price=0.75562, fair_at_flag=0.78)), ('bet', ''))        # our fair beats the price: the rule allows it
        for p in (0.7142, 0.7143, 0.71429): self.assertEqual(self.call(sysrow(price=p, fair_at_flag=0.70)), ('bet', ''), p)          # -250 itself is fine, as stored
        self.assertIn('-250 rule skips it', self.call(sysrow(price=0.7151, fair_at_flag=0.70))[1])          # -251
        self.assertEqual(self.call(sysrow(price=0.52, fair_at_flag=0.50)), ('bet', ''))
        st, why = self.call(sysrow(price=0.80, fair_at_flag=None)); self.assertIn('-250 rule skips it', why)      # no fair = nothing beats the price
        st, why = self.call(sysrow(price=0.80, fair_at_flag=0.79, ctx=dict(kalshi_move='against'))); self.assertEqual(st, 'held'); self.assertNotIn('-250', why)      # only a bet row gets the note
        self.assertFalse(B.past_250(dict(src='props', market='prop_threes', price=0.80))); self.assertFalse(B.past_250(dict(src='tennis', market='ml', price=0.80)))
        st, why = self.call(flag(event_id='401', side='home', price=0.892, fair_at_flag=None, tags=['bet back against']))
        self.assertEqual(st, 'bet'); self.assertTrue(why.startswith('shown, not a hold: bet back against; flag price is past -250'))


    def test_no_minus_250_note_on_a_bet_we_hold(self):
        st, why = self.call(flag(event_id='401', side='home', price=0.80), placed=dict(id='f:1', match='p:0xabc', venue='Novig', price=0.77, size=0.25, placed='2026-12-26'))
        self.assertEqual(st, 'bet'); self.assertIn('we hold this', why); self.assertNotIn('-250', why)


class StaleBoard(unittest.TestCase):
    ROW = dict(sport='nba', event_id='401', side_std='home', mtype='ml', bet='Magic ML')

    def board(self, at):
        return dict(built=at, board=[dict(event_id='401', priced_at=at, markets=[dict(market='ml', side='home', line=None, fair=0.56, best=[dict(venue='Novig', cost=0.565), dict(venue='DK', cost=0.57)])])])

    def live(self, minutes_old):
        now = NOW.timestamp(); at = dt.datetime.fromtimestamp(now - 60 * minutes_old, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        saved = (SL.NOW, dict(SL._BOARD)); SL.NOW = now; SL._BOARD.clear(); SL._BOARD['nba'] = self.board(at)
        try: return SL.venue_prices(dict(self.ROW))
        finally: SL.NOW = saved[0]; SL._BOARD.clear(); SL._BOARD.update(saved[1])

    def test_fresh_board(self):
        v = self.live(20); self.assertFalse(v['stale']); self.assertEqual(v['age_min'], 20.0); self.assertIs(SL.inside_fair(0.55, v), True); self.assertIs(SL.inside_fair(0.57, v), False)
        self.assertEqual(SL.venue_quotes(dict(venues=v)), {'Novig': 0.565})

    def test_old_board_is_marked_and_never_judged(self):
        for m in (46, 67, 640):
            v = self.live(m); self.assertTrue(v['stale'], m); self.assertEqual(v['q']['Novig'], 0.565)      # the prices stay on the row, with their age
            self.assertIsNone(SL.inside_fair(0.55, v)); self.assertEqual(SL.venue_quotes(dict(venues=v)), {})

    def test_the_badge_does_not_come_back_on_the_next_run(self):
        now = NOW.timestamp(); saved = (SL.NOW, dict(SL._BOARD)); SL.NOW = now
        try:
            for m, want in ((20, True), (46, None), (640, None)):
                SL._BOARD.clear(); SL._BOARD['nba'] = self.board(dt.datetime.fromtimestamp(now - 60 * m, dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'))
                row = dict(self.ROW, cond='0x1', ask=0.55); SL.fill_inside_fair([row], [dict(cond='0x1', inside_fair=None)]); self.assertIs(row['inside_fair'], want, m)
            row = dict(self.ROW, cond='0x1', ask=0.55); SL.fill_inside_fair([row], [dict(cond='0x1', inside_fair=False, venues=dict(fair=0.5))]); self.assertIs(row['inside_fair'], False)      # the read at the flag is kept
        finally: SL.NOW = saved[0]; SL._BOARD.clear(); SL._BOARD.update(saved[1])
        self.assertIn('fill_inside_fair(rows, paper)', inspect.getsource(SL.main))

    def test_unreadable_time_is_stale(self):
        self.assertEqual(SL.board_age(None), (None, True)); self.assertEqual(SL.board_age('soon'), (None, True))

    def test_backfill_board_and_old_rows_unchanged(self):
        v = SL.venue_prices(dict(self.ROW), self.board('2026-11-02T07:21:50Z')); self.assertNotIn('stale', v)      # a backfill passes the board of that moment
        self.assertEqual(SL.venue_quotes(dict(venues=dict(at='2026-11-02T07:21:50Z', fair=0.56, q={'Novig': 0.565, 'DK': 0.57}))), {'Novig': 0.565})
        self.assertEqual(SL.venue_quotes({}), {}); self.assertIsNone(SL.inside_fair(0.5, None))

    def test_the_live_code_uses_them(self):
        s = inspect.getsource(SL.main); self.assertIn("row['inside_fair'] = inside_fair(a, vp)", s); self.assertIn('vq = venue_quotes(p)', s)


class PuckLine(unittest.TestCase):
    def test_football_and_basketball_one_and_a_half_is_a_main_line(self):
        for sp in ('nfl', 'cfb', 'nba', 'cbb'):
            self.assertIn('past -150/+150', SY.price_guard(sp, 'spread', 1.5, 0.97767, 0.6995)); self.assertIn('past -150/+150', SY.price_guard(sp, 'spread', -1.5, 0.7507, None))
            self.assertIn('8 points', SY.price_guard(sp, 'spread', 1.5, 0.55, 0.40)); self.assertIsNone(SY.price_guard(sp, 'spread', 1.5, 0.52, 0.50))

    def test_puck_and_run_lines_keep_the_exemption(self):
        for sp in ('nhl', 'mlb', None):
            self.assertIsNone(SY.price_guard(sp, 'spread', 1.5, 0.70, 0.60)); self.assertIsNone(SY.price_guard(sp, 'spread', -1.5, 0.30, 0.20))

    def test_the_two_rules_are_otherwise_as_before(self):
        self.assertIn('past -150/+150', SY.price_guard('nhl', 'total', 6.5, 0.75, None)); self.assertIn('past -150/+150', SY.price_guard('nfl', '1h_total', 21.5, 0.39, None))
        self.assertIn('8 points', SY.price_guard('nba', 'ml', None, 0.70, 0.60)); self.assertIsNone(SY.price_guard('nba', 'ml', None, 0.90, None)); self.assertIsNone(SY.price_guard('nfl', 'spread', 3.5, 0.5, 0.45))

    def test_the_fill_asks(self):
        s = inspect.getsource(SY.paper_fill); self.assertIn("price_guard(getattr(eq, 'sport', None), market, line, imp, fr.get('fair'))", s); self.assertNotIn('abs(line) == 1.5', s)


if __name__ == '__main__': unittest.main()

"""12/24: no flag once the start is known to have passed, none on a mismatched line. No network, no data files."""
import contextlib, datetime as dt, inspect, io, json, os, tempfile, unittest
from unittest import mock
from sharp import tennis_timing as T, tennis_watch as W, kalshi_flow as K, bet_log as B
NOW = dt.datetime(2026, 11, 21, 14, 2, tzinfo=dt.timezone.utc)


class Late(unittest.TestCase):
    def ev(self, start, status='OPEN_PREGAME', src='novig', now=NOW):
        e = dict(event_id='x', start=start); T.observe(e, start, src, status, now); return e

    def test_past_the_listed_start_still_flags_while_nothing_says_it_began(self):      # a delayed match looks exactly like this
        self.assertTrue(T.flaggable(self.ev('2026-11-21T13:40:00Z'), NOW)); self.assertTrue(T.flaggable(self.ev('2026-11-21T14:03:00Z'), NOW))
        self.assertTrue(T.flaggable(self.ev('2026-11-21T13:40:00Z', 'STATUS_DELAYED', 'espn'), NOW))

    def test_known_to_have_begun_never_flags(self):
        for src, s in (('espn', 'STATUS_IN_PROGRESS'), ('espn', 'STATUS_FINAL'), ('pinnacle', 'live'), ('espn', 'suspended')):
            for start in ('2026-11-21T13:40:00Z', '2026-11-21T15:00:00Z'):                # even with a listed start still ahead
                e = self.ev(start, s, src); T.observe(e, start, 'novig', 'OPEN_PREGAME', NOW); self.assertFalse(T.flaggable(e, NOW), (src, s))

    def test_live_report_survives_the_same_books_next_row(self):                         # Pinnacle: one match, a live row and an upcoming one in one read
        e = self.ev('2026-12-24T04:30:00Z', 'live', 'pinnacle'); T.observe(e, '2026-12-24T04:57:00Z', 'pinnacle', 'scheduled', NOW)
        self.assertTrue(T.pregame(e, NOW)); self.assertFalse(T.flaggable(e, NOW))         # today's test alone lets it through
        later = NOW + dt.timedelta(minutes=61); T.observe(e, '2026-11-22T12:00:00Z', 'pinnacle', 'scheduled', later); self.assertTrue(T.flaggable(e, later))     # not for ever

    def test_unknown_or_stale_never(self):
        self.assertFalse(T.flaggable(self.ev('2026-11-21T15:00:00Z', 'odd', 'espn'), NOW)); self.assertFalse(T.flaggable({}, NOW))
        self.assertFalse(T.flaggable(self.ev('2026-11-21T15:00:00Z'), NOW + dt.timedelta(minutes=61)))

    def test_every_tennis_logger_asks_and_marks(self):
        s = inspect.getsource(W.main)
        for log in ('new_serve.append', 'new_hot.append', 'new_hotdog.append'):
            i = s.index(log); self.assertIn('timing.flaggable(e, NOW)', s[s.rindex('\n        if row[', 0, i):i], log)
        self.assertRegex(s, r"row\['flag'\] = bool\(timing\.flaggable\(e, NOW\)"); self.assertEqual(s.count('rec.update(late(e)); new'), 4)


class Turned(unittest.TestCase):
    """Dec 20, Ottawa 5, Chicago 2 at a neutral site: ESPN had Ottawa at home when we logged it and switched the teams later."""
    G = dict(home='CHI', away='OTT', home_team=dict(displayName='Chicago Blackhawks'), away_team=dict(displayName='Ottawa Senators'))
    R = dict(event_id='401891811', start='2026-12-20T13:00Z', side='home', yes_side='home', home='Ottawa Senators', away='Chicago Blackhawks', price=.5, won=0, units=-.25)
    SPR = dict(R, market='spread', line=-1.5, ticker='KXNHLSPREAD-26DEC20OTTCHI-OTT2'); ML = dict(R, market='ml', line=None, price=.72, ticker='KXNHLGAME-26DEC20OTTCHI-CHI')
    TOT = dict(R, market='total', line=6.5, side='under', yes_side='over', ticker='KXNHLTOTAL-26DEC20OTTCHI-7')

    def grade(self, rows, game, hs, as_):
        with tempfile.TemporaryDirectory() as d:
            p, h = os.path.join(d, 'p.jsonl'), os.path.join(d, 'h.json'); open(p, 'w').write(''.join(json.dumps(r) + '\n' for r in rows)); json.dump({'nhl': {'401891811': dict(final=True, hs=hs, as_=as_)}}, open(h, 'w'))
            with mock.patch.multiple(K, PAPER=p, HIST=h, OUT=os.path.join(d, 'o.json'), TR=d, SCH={'401891811': game}), contextlib.redirect_stdout(io.StringIO()): K.main()
            return [json.loads(l) for l in open(p)]

    def test_ottawa_wins_both(self):
        s, m, t = self.grade([self.SPR, self.ML, self.TOT], self.G, 2, 5); self.assertEqual((s['won'], m['won'], t['won']), (1, 1, 0)); self.assertEqual((s['units'], m['units']), (.25, .097)); self.assertEqual(s['side'], 'home')     # the log keeps what we wrote
        s, m = self.grade([dict(self.SPR, ticker_side='home'), self.ML], self.G, 2, 5); self.assertEqual((s['won'], m['won']), (1, 1))      # a row logged by the new code

    def test_same_game_never_switched(self):
        g = dict(home='OTT', away='CHI', home_team=self.G['away_team'], away_team=self.G['home_team']); s, m = self.grade([self.SPR, dict(self.ML, won=None)], g, 5, 2); self.assertEqual((s['won'], m['won']), (1, 1))

    def test_ottawa_by_one_loses_the_spread(self): s, m = self.grade([self.SPR, self.ML], self.G, 2, 3); self.assertEqual((s['won'], m['won']), (0, 1))

    def test_board_row_in_todays_home_and_away(self):
        self.assertEqual(K.as_scheduled(self.SPR, self.G), ('away', 'away')); self.assertEqual(K.as_scheduled(self.ML, self.G), ('away', 'home')); self.assertEqual(K.as_scheduled(self.TOT, self.G)[0], 'under')
        self.assertEqual(K.as_scheduled(self.SPR, {})[0], 'home')                          # no schedule: nothing is turned


class Line(unittest.TestCase):
    def test_neutral_site_order(self):
        self.assertEqual(K.ticker_yes('KXNHLSPREAD-26DEC20OTTCHI-OTT2', 'home', 'OTT', 'CHI'), 'home'); self.assertEqual(K.ticker_yes('KXNHLGAME-26DEC20OTTCHI-CHI', 'home', 'OTT', 'CHI'), 'away')

    def test_normal_games_unchanged(self):
        for t, h, a, want in (('KXNHLSPREAD-26DEC14FLAPHI-PHI2', 'PHI', 'FLA', 'home'), ('KXNHLSPREAD-26NOV14WPGCHI-WPG2', 'CHI', 'WPG', 'away'), ('KXNHLSPREAD-26DEC18CARUTA-UTA2', 'UTAH', 'CAR', 'home')):
            self.assertEqual(K.ticker_yes(t, 'home', h, a), want); self.assertEqual(K.ticker_yes(t, 'home'), want)
        self.assertEqual(K.ticker_yes('KXNHLSPREAD-26DEC14XXXYYY-YYY2', 'away', 'PHI', 'FLA'), 'home')      # codes we don't know: the ticker's order, as before
        self.assertEqual(K.ticker_yes(None, 'away', 'PHI', 'FLA'), 'away')


class Mismatch(unittest.TestCase):
    R = dict(src='sharp', cat='sharp C', market='total', flagged='2026-12-25T20:17:40Z', price=.2198, fair_at_flag=.465)
    def test_wrong_line_is_caught(self): self.assertTrue(B.mismatch(self.R)); self.assertTrue(B.mismatch(dict(self.R, src='paper', cat='paper P', market='spread', price=.5, fair_at_flag=.8725)))
    def test_real_flags_stay(self):
        for k in (dict(price=.434), dict(price=.36), dict(fair_at_flag=None), dict(price=None), dict(src='props', market='prop_threes'), dict(cat='watch'), dict(price=.75, fair_at_flag=.135)): self.assertFalse(B.mismatch(dict(self.R, **k)), k)
    def test_old_record_untouched(self): self.assertFalse(B.mismatch(dict(self.R, flagged='2026-12-12T20:17:40Z')))


if __name__ == '__main__': unittest.main()

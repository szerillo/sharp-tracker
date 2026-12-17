"""12/9 bet-sprint: prop paper lanes (sharp/props_paper_lanes.py). Paper only; never on the live board."""
import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import props_paper_lanes as PPL
from sharp.lane_tiers import LIVE_LANES, PAPER_CANDIDATES

NOW = dt.datetime(2026, 12, 10, 0, 0, tzinfo=dt.timezone.utc)


def ev(mk, player, ln, pin, books, eid='e1'):
    """Odds API event-odds response: pin = (over, under); books = {book: (over, under)}"""
    bk = [dict(key='pinnacle', markets=[dict(key=mk, last_update='2026-12-09T23:58:00Z', outcomes=[
        dict(name='Over', description=player, price=pin[0], point=ln), dict(name='Under', description=player, price=pin[1], point=ln)])])]
    for b, (o, u) in books.items():
        oc = []
        if o: oc.append(dict(name='Over', description=player, price=o, point=ln))
        if u: oc.append(dict(name='Under', description=player, price=u, point=ln))
        bk.append(dict(key=b, markets=[dict(key=mk, last_update='2026-12-09T23:58:00Z', outcomes=oc)]))
    return dict(id=eid, home_team='H', away_team='A', commence_time='2026-12-10T00:40:00Z', bookmakers=bk)


class T(unittest.TestCase):
    def test_ids_are_the_live_prop_lanes(self):
        # 12/9 23:25 ET (Sean): the three lanes went live (were paper candidates); flagged rows still log to their own file
        from sharp.lane_tiers import PROPS_LIVE_1209, PROPS_TO_PAPER_1210   # 12/10 (Sean): nba_points_under_gap paper
        self.assertEqual(set(PPL.RULES), set(PROPS_LIVE_1209)); self.assertTrue(set(PPL.RULES) - set(PROPS_TO_PAPER_1210) - set(__import__('sharp.lane_tiers', fromlist=['x']).MOVED_TO_PAPER_1217) <= set(LIVE_LANES))   # 12/17: assists + pass TDs paper

    def test_nhl_assists_needs_4pct_either_side(self):
        # Pinnacle 2.00/2.00 -> fair 0.5 each side. 2.06 = +3% (no), 2.10 = +5% (yes)
        self.assertEqual(PPL.flag('nhl', ev('player_assists', 'X', 0.5, (2.0, 2.0), {'fanduel': (2.06, None)}), NOW, set()), [])
        r = PPL.flag('nhl', ev('player_assists', 'X', 0.5, (2.0, 2.0), {'draftkings': (2.10, 1.80)}), NOW, set())
        self.assertEqual([(x['lane'], x['side'], x['book'], x['tier'], x['live']) for x in r], [('nhl_assists_gap', 'over', 'DK', 'paper', False)])
        r = PPL.flag('nhl', ev('player_assists', 'X', 0.5, (2.0, 2.0), {'draftkings': (1.80, 2.12)}), NOW, set())
        self.assertEqual([x['side'] for x in r], ['under'])

    def test_nba_points_under_only(self):
        r = PPL.flag('nba', ev('player_points', 'Y', 22.5, (1.9, 1.9), {'fanduel': (2.2, 2.06), 'williamhill_us': (1.8, 2.04)}), NOW, set())
        self.assertEqual([(x['lane'], x['side'], x['book'], x['price']) for x in r], [('nba_points_under_gap', 'under', 'FD', 2.06)])
        self.assertEqual(r[0]['ev'], 3.0)

    def test_nfl_pass_tds_both_sides_best_book(self):
        r = PPL.flag('nfl', ev('player_pass_tds', 'Q', 1.5, (1.8, 2.05), {'fanduel': (1.9, None), 'draftkings': (1.95, None)}), NOW, set())
        self.assertEqual([(x['lane'], x['side'], x['book']) for x in r], [('nfl_pass_td_gap', 'over', 'DK')])

    def test_live_markets_and_other_books_ignored_and_dedupe(self):
        self.assertEqual(PPL.flag('nba', ev('player_threes', 'Z', 2.5, (2.0, 2.0), {'fanduel': (2.5, 2.5)}), NOW, set()), [])
        self.assertEqual(PPL.flag('nhl', ev('player_total_saves', 'G', 25.5, (2.0, 2.0), {'fanduel': (2.5, 2.5)}), NOW, set()), [])
        self.assertEqual(PPL.flag('nba', ev('player_points', 'Y', 22.5, (1.9, 1.9), {'betmgm': (2.5, 2.5)}), NOW, set()), [])
        seen = set(); d = ev('player_points', 'Y', 22.5, (1.9, 1.9), {'fanduel': (None, 2.08)})
        self.assertEqual(len(PPL.flag('nba', d, NOW, seen)), 1); self.assertEqual(PPL.flag('nba', d, NOW, seen), [])

    def test_grade_and_close(self):
        stat = lambda sp, mk, p: p['v']
        r = dict(sport='nba', market='player_points', line=22.5, side='under', price=2.0, fair=0.5, player='Y')
        PPL.grade(r, {'v': 20}, stat); self.assertEqual((r['won'], r['units']), (1, 0.25))
        r2 = dict(r); PPL.grade(r2, None, stat); self.assertEqual(r2['won'], 'void')
        r3 = dict(r, side='over'); PPL.grade(r3, {'v': 20}, stat); self.assertEqual((r3['won'], r3['units']), (0, -0.25))
        c = dict(r); PPL.close([c], ev('player_points', 'Y', 22.5, (2.2, 1.7), {}), NOW)
        self.assertAlmostEqual(c['close_fair'], round((1 / 1.7) / (1 / 2.2 + 1 / 1.7), 4))
        self.assertEqual(c['clv'], round(100 * (c['close_fair'] - 0.5), 2)); self.assertGreater(c['clv'], 0); self.assertEqual(c['line_value'], 0)

    def test_run_writes_own_log_only(self):
        d = ev('player_points', 'Y', 22.5, (1.9, 1.9), {'fanduel': (None, 2.08)})
        def get(u):
            if '/events?' in u: return [dict(id='e1', home_team='H', away_team='A', commence_time='2026-12-10T00:40:00Z')] if 'basketball_nba' in u else []
            if '/odds?' in u: return d if 'basketball_nba' in u else None
            return None
        plan = {'nba': ('basketball_nba', '', 'basketball/nba'), 'nhl': ('icehockey_nhl', '', 'hockey/nhl'), 'nfl': ('americanfootball_nfl', '', 'football/nfl')}
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'props_paper_lanes.jsonl')
            new, rec = PPL.run('k', get, 'api', plan, NOW, lambda *a: '401', path=p)
            self.assertEqual(new, 1); self.assertEqual(os.listdir(t), ['props_paper_lanes.jsonl'])
            rows = [json.loads(l) for l in open(p)]
            self.assertEqual((rows[0]['lane'], rows[0]['espn'], rows[0]['live']), ('nba_points_under_gap', '401', False))
            new, rec = PPL.run('k', get, 'api', plan, NOW, lambda *a: '401', path=p)     # second pass: deduped
            self.assertEqual(new, 0); self.assertEqual(rec['nba_points_under_gap']['rows'], 1)


if __name__ == '__main__':
    unittest.main()

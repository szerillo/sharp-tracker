"""12/19 ~11 PM ET (Sean approved the split hunt changes; workspace research/process/SPLIT_HUNT_2026-12-19.md):
  1. nhl_assists_gap bets forwards only, never on the 2nd night of a back-to-back (unknown = no bet); skipped rows -> nhl_assists_gap_cut_paper.
  2. nba_reb_under_star_home_or_dog bets only lines all 3 US books post at flag time; thinner rows -> nba_reb_under_star_home_or_dog_thin_paper.
  3. nhl_sog_under_gap -> paper (whole history leaves the record; earlier games keep their call).
  4. New paper lanes nba_ast_under_playoffs / nba_pts_under_ot_last; paper tags travel 1,000+ miles and opponent allows a lot of threes.
Run: python3 -m unittest tests.test_lanes_split_1219"""
import datetime as dt, gzip, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sharp import lane_tiers as LT, props_paper_1217 as P, props_paper_lanes as PPL
try: from test_props_paper_1217 import ev, ctx
except ImportError: from tests.test_props_paper_1217 import ev, ctx

FROM = LT.LANES_1219_FROM
AFTER, BEFORE = '2026-12-20T23:00:00Z', '2026-12-19T23:00:00Z'


def assists(flagged=AFTER, start=None, **k):
    r = dict(key='pl:e|player_assists|X|0.5|over', lane='nhl_assists_gap', sport='nhl', side='over', line=0.5, price=2.6, pin_over=2.28,
             pin_under=1.58, fresh=True, ev_strict=0.03, flagged=flagged, start=start or flagged.replace('23:00', '23:59'), game='A @ H',
             book='FD', market='player_assists', player='X', nhl_ctx=dict(pos='F', b2b=False))
    r.update(k); return r


class Config(unittest.TestCase):
    def test_lane_status(self):
        self.assertNotIn('nhl_sog_under_gap', LT.LIVE_LANES)
        for l in ('nhl_assists_gap', 'nba_reb_under_star_home_or_dog', 'nhl_saves_under_gap', 'nba_threes_under_gap', 'nba_threes_under_dog_b2b'):
            self.assertIn(l, LT.LIVE_LANES, l)
        for l in (LT.ASSISTS_CUT_PAPER, LT.REB_THIN_PAPER, 'nba_ast_under_playoffs', 'nba_pts_under_ot_last'):
            self.assertNotIn(l, LT.LIVE_LANES, l); self.assertEqual(LT.lane_status(l), 'paper', l); self.assertFalse(LT.counts_in_record(l), l)
        self.assertNotIn('nba_ast_under_playoffs', LT.PILOT_1217); self.assertNotIn('nba_pts_under_ot_last', LT.PILOT_1217)
        self.assertEqual(LT.REB_MIN_BOOKS, 3)
        self.assertGreaterEqual(FROM, '2026-12-20T04:00:00Z')

    def test_sub_lanes_are_paper_rows(self):
        for l in (LT.ASSISTS_CUT_PAPER, LT.REB_THIN_PAPER, 'nba_ast_under_playoffs', 'nba_pts_under_ot_last'):
            b = dict(src='props', cat='lean C', rule=l, sport='nba', start=AFTER, pilot_live=True)
            LT.apply(b); self.assertEqual((b['cat'], b['lane_tier']), ('paper P', 'paper'), l)
            self.assertFalse(LT.in_record(b)[0], l)


class Sog(unittest.TestCase):
    def row(self, start):
        return dict(id=f'pr:k|player_shots_on_goal|X|2.5', src='props', cat='lean C', rule='nhl_prop_under_gap', sport='nhl', start=start, flagged=start)

    def test_new_games_paper_old_keep_call_none_in_record(self):
        b = LT.apply(self.row(AFTER)); self.assertEqual((b['cat'], b['lane_tier'], b['lane']), ('paper P', 'paper', 'nhl_sog_under_gap'))
        o = LT.apply(self.row(BEFORE)); self.assertEqual(o['cat'], 'lean C'); self.assertEqual(o['lane'], 'nhl_sog_under_gap')
        for x in (b, o):
            ok, why = LT.in_record(x); self.assertFalse(ok); self.assertIn('paper or retired now', why)
        self.assertTrue(LT.live_at('nhl_sog_under_gap', BEFORE)); self.assertFalse(LT.live_at('nhl_sog_under_gap', AFTER))
        self.assertEqual(LT.size(o, 1.0), 0.25)       # history keeps the live props size it was bet at
        self.assertEqual(LT.lane_status('nhl_sog_under_gap'), 'paper')


class Assists(unittest.TestCase):
    def test_forward_rested_is_live(self):
        r = assists(); self.assertIsNone(PPL.assists_cut(r)); self.assertTrue(PPL.is_live(r)); self.assertEqual(PPL.rule_now(r), (True, None))

    def test_cut_rows_never_live(self):
        for c, word in ((dict(pos='D', b2b=False), 'defenseman'), (dict(pos='G', b2b=False), 'goalie'), (dict(pos=None, b2b=False), 'unknown'),
                        (dict(pos='F', b2b=True), 'back-to-back'), (dict(pos='F', b2b=None), 'unknown'), (None, 'stamp')):
            r = assists(nhl_ctx=c) if c is not None else {k: v for k, v in assists().items() if k != 'nhl_ctx'}
            self.assertFalse(PPL.is_live(r), c); self.assertIn(word, PPL.assists_cut(r), c)
            ok, why = PPL.rule_now(r); self.assertFalse(ok); self.assertIn(word, why)

    def test_rows_flagged_before_keep_their_call_but_record_is_rescored(self):
        r = assists(flagged=BEFORE, nhl_ctx=dict(pos='D', b2b=False))
        self.assertIsNone(PPL.assists_cut(r)); self.assertTrue(PPL.is_live(r))       # was a bet: keeps its live call
        ok, why = PPL.rule_now(r); self.assertFalse(ok); self.assertIn('defenseman', why)      # but leaves the record (current rule)
        b = dict(src='props', cat='lean C', rule='nhl_assists_gap', sport='nhl', start=r['start'], id='pr:x', rule_now_ok=ok, rule_now_why=why)
        LT.apply(b); self.assertFalse(LT.in_record(b)[0])
        b2 = dict(b, rule_now_ok=True); b2.pop('rule_now_why'); LT.apply(b2); self.assertTrue(LT.in_record(b2)[0])

    def test_stamp_from_roster_and_schedule(self):
        S = {'1': dict(event_id='1', start='2026-12-20T00:00Z', home='TOR', away='TB', home_team=dict(id='21', displayName='Toronto Maple Leafs'),
                       away_team=dict(id='20', displayName='Tampa Bay Lightning')),
             '0': dict(event_id='0', start='2026-12-19T00:00Z', home='MTL', away='TB', home_team=dict(id='10', displayName='Montreal Canadiens'),
                       away_team=dict(id='20', displayName='Tampa Bay Lightning'))}
        R = {'21': [dict(displayName='Fwd Leaf', position=dict(abbreviation='C', parent=dict(abbreviation='F'))),
                    dict(displayName='Dee Leaf', position=dict(abbreviation='D'))],
             '20': [dict(displayName='Wing Bolt', position=dict(abbreviation='RW'))]}
        calls = []
        def get(u):
            calls.append(u); tid = u.split('/teams/')[1].split('/')[0]
            return dict(athletes=[dict(position='All', items=R[tid])])
        rows = [assists(player='Fwd Leaf', game='Tampa Bay Lightning @ Toronto Maple Leafs', start='2026-12-20T00:00:00Z'),
                assists(player='Dee Leaf', game='Tampa Bay Lightning @ Toronto Maple Leafs', start='2026-12-20T00:00:00Z'),
                assists(player='Wing Bolt', game='Tampa Bay Lightning @ Toronto Maple Leafs', start='2026-12-20T00:00:00Z'),
                assists(player='Nobody', game='Tampa Bay Lightning @ Toronto Maple Leafs', start='2026-12-20T00:00:00Z')]
        for r in rows: r.pop('nhl_ctx')
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'data', 'nhl'))
            json.dump(S, open(os.path.join(d, 'data', 'nhl', 'schedule.json'), 'w'))
            n = PPL.stamp_nhl_ctx(rows, get, dt.datetime(2026, 12, 19, 23, tzinfo=dt.timezone.utc), root=d)
        self.assertEqual(n, 4); self.assertEqual(len(calls), 2)       # one roster call per team
        c = [r['nhl_ctx'] for r in rows]
        self.assertEqual((c[0]['pos'], c[0]['side'], c[0]['team'], c[0]['b2b']), ('F', 'home', 'TOR', False))
        self.assertEqual((c[1]['pos'], c[1]['b2b']), ('D', False))
        self.assertEqual((c[2]['pos'], c[2]['side'], c[2]['team'], c[2]['b2b']), ('F', 'away', 'TB', True))      # TB played at MTL the night before
        self.assertIsNone(c[3]['pos'])
        flagged = [dict(r, flagged=AFTER) for r in rows]
        self.assertEqual([PPL.is_live(r) for r in flagged], [True, False, False, False])

    def test_failed_roster_fetch_leaves_row_unstamped(self):
        S = {'1': dict(event_id='1', start='2026-12-20T00:00Z', home='TOR', away='TB', home_team=dict(id='21', displayName='Toronto Maple Leafs'),
                       away_team=dict(id='20', displayName='Tampa Bay Lightning'))}
        r = assists(player='Fwd Leaf', game='Tampa Bay Lightning @ Toronto Maple Leafs', start='2026-12-20T00:00:00Z'); r.pop('nhl_ctx')
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'data', 'nhl')); json.dump(S, open(os.path.join(d, 'data', 'nhl', 'schedule.json'), 'w'))
            self.assertEqual(PPL.stamp_nhl_ctx([r], lambda u: None, dt.datetime(2026, 12, 19, 23, tzinfo=dt.timezone.utc), root=d), 0)
        self.assertNotIn('nhl_ctx', r); self.assertFalse(PPL.is_live(r))

    def test_bet_log_maps_cut_rows_to_the_paper_sub_lane(self):
        src = open(os.path.join(os.path.dirname(__file__), '..', 'sharp', 'bet_log.py')).read()
        self.assertIn('rule=LT.ASSISTS_CUT_PAPER if cut_ else p[\'lane\']', src)


def reb_row(books, flagged=AFTER, n=0):
    return dict(key=f'p17:nba_reb_under_star_home_or_dog:e{n}|player_rebounds|R{n}|under', lane='nba_reb_under_star_home_or_dog', lane_n=3,
                sport='nba', market='player_rebounds', player=f'R{n}', side='under', line=6.5, game='A @ H', odds_id=f'e{n}', start=flagged.replace('23:00', '23:50'),
                flagged=flagged, price=1.95, fair=0.53, pin_age_min=1.0, tier='paper', live=False, paper_only=True, tags=dict(homeaway='home'),
                book_prices={k: 1.9 for k in books})


class Rebounds(unittest.TestCase):
    def test_three_books_live_two_or_one_paper(self):
        rows = [reb_row(('DK', 'FD', 'Caesars'), n=0), reb_row(('FD', 'Caesars'), n=1), reb_row(('DK',), n=2)]
        P.pilot_decide([], rows)
        self.assertIs(rows[0]['pilot_live'], True); self.assertEqual(rows[0]['lane'], 'nba_reb_under_star_home_or_dog')
        for r in rows[1:]:
            self.assertIs(r['pilot_live'], False); self.assertEqual(r['lane'], LT.REB_THIN_PAPER); self.assertFalse(P.is_live(r))
            self.assertEqual(r['lane_origin'], 'nba_reb_under_star_home_or_dog'); self.assertIn('posted this line', r['pilot_why'])
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'log.jsonl')
            with open(p, 'w') as f:
                for r in rows: f.write(json.dumps(r) + '\n')
            self.assertEqual([r['key'] for r in P.board_rows(dt.datetime(2026, 12, 20, 23, 10, tzinfo=dt.timezone.utc), p)], [rows[0]['key']])
        rec = P.record(rows); self.assertEqual(rec[LT.REB_THIN_PAPER]['rows'], 2)

    def test_junk_book_price_does_not_count(self):
        self.assertEqual(P.reb_books(reb_row(('DK', 'FD'))) , 2)
        r = reb_row(('DK', 'FD', 'Caesars')); r['book_prices']['Caesars'] = 'n/a'; self.assertEqual(P.reb_books(r), 2)
        self.assertEqual(P.reb_books(dict(reb_row(()), book_prices=None)), 0)

    def test_before_change_keeps_call_record_rescored(self):
        r = reb_row(('FD', 'Caesars'), flagged='2026-12-19T00:30:00Z'); P.pilot_decide([], [r])
        self.assertIs(r['pilot_live'], True)                                          # flagged before the change: the old rule
        ok, why = P.rule_now(r); self.assertFalse(ok); self.assertIn('needs all 3', why)
        self.assertEqual(P.rule_now(reb_row(('DK', 'FD', 'Caesars'))), (True, None))


def pin(o, u): return {('over', 4.5): o, ('under', 4.5): u}


class NewPaperLanes(unittest.TestCase):
    NOW = dt.datetime(2027, 4, 25, 0, 0, tzinfo=dt.timezone.utc)

    def flag(self, m, c):
        e = ev(m, start=(self.NOW + dt.timedelta(minutes=40)).strftime('%Y-%m-%dT%H:%M:%SZ'))
        fresh = (self.NOW - dt.timedelta(minutes=2)).strftime('%Y-%m-%dT%H:%M:%SZ')
        for b in e['bookmakers']:
            for mk in b['markets']: mk['last_update'] = fresh
        return P.flag('nba', e, self.NOW, set(), c)

    def test_playoff_assists_logs_only_in_the_playoffs(self):
        m = {('player_assists', 'A'): dict(pinnacle=pin(1.9, 1.95), fanduel=pin(1.87, 1.93), draftkings=pin(1.85, 2.05), williamhill_us=pin(1.86, 1.9))}
        c = ctx(); c['postseason'] = True
        rows = [r for r in self.flag(m, c) if r['lane'] == 'nba_ast_under_playoffs']
        self.assertEqual(len(rows), 1); r = rows[0]
        self.assertEqual((r['book'], r['price'], r['tier'], r['live'], r['paper_only']), ('FD', 1.93, 'paper', False, True))   # never the DK 2.05
        P.pilot_decide([], rows); self.assertNotIn('pilot_live', rows[0])       # not a pilot: never stamped live
        self.assertFalse(P.is_live(rows[0]))
        for pv in (False, None):
            c2 = ctx(); c2['postseason'] = pv
            self.assertEqual([r for r in self.flag(m, c2) if r['lane'] == 'nba_ast_under_playoffs'], [], pv)

    def test_bettable_rules(self):
        c = ctx(); c['postseason'] = True
        one = {('player_assists', 'A'): dict(pinnacle=pin(1.9, 1.95), fanduel=pin(1.87, 1.93))}          # only 1 of 3 US books
        self.assertEqual([r for r in self.flag(one, c) if r['lane'] == 'nba_ast_under_playoffs'], [])
        dk = {('player_assists', 'A'): dict(pinnacle=pin(1.9, 1.95), draftkings=pin(1.85, 2.05), betmgm=pin(1.8, 2.0))}   # no FD / Caesars price
        self.assertEqual([r for r in self.flag(dk, c) if r['lane'] == 'nba_ast_under_playoffs'], [])
        self.assertIsNotNone(P.bettable_why({'fanduel': {('under', 4.5): 1.15}, 'draftkings': {('under', 4.5): 1.15}}, 'under', 4.5, 1.15, 0.86))   # floor
        self.assertEqual(P.bettable_why({'fanduel': {('under', 4.5): 1.35}, 'draftkings': {('under', 4.5): 1.35}}, 'under', 4.5, 1.35, 0.70), 'heavy favourite')
        self.assertIsNone(P.bettable_why({'fanduel': {('under', 4.5): 1.35}, 'draftkings': {('under', 4.5): 1.35}}, 'under', 4.5, 1.35, 0.80))

    def test_ot_points_lane(self):
        m = {('player_points', 'A'): dict(pinnacle={('over', 20.5): 1.9, ('under', 20.5): 1.95}, fanduel={('over', 20.5): 1.87, ('under', 20.5): 1.9},
                                          williamhill_us={('over', 20.5): 1.87, ('under', 20.5): 1.91})}
        c = ctx(side='away', b2b=dict(home=False, away=True)); c['ot_last'] = dict(away=True); c['miles'] = dict(away=1200)
        rows = [r for r in self.flag(m, c) if r['lane'] == 'nba_pts_under_ot_last']
        self.assertEqual(len(rows), 1); self.assertTrue(rows[0]['tags']['ot_last']); self.assertTrue(rows[0]['tags']['travel_1000'])
        self.assertEqual(rows[0]['book'], 'Caesars')
        c['ot_last'] = dict(away=False)
        self.assertEqual([r for r in self.flag(m, c) if r['lane'] == 'nba_pts_under_ot_last'], [])
        c = ctx(side='away'); c['ot_last'] = dict(away=True)      # not a back-to-back: no OT tag, no row
        self.assertEqual([r for r in self.flag(m, c) if r['lane'] == 'nba_pts_under_ot_last'], [])


class Context(unittest.TestCase):
    def test_went_ot_and_miles(self):
        self.assertTrue(P.went_ot(dict(linescores=dict(home=[1, 2, 3, 4, 5], away=[1, 2, 3, 4, 6]))))
        self.assertFalse(P.went_ot(dict(linescores=dict(home=[1, 2, 3, 4], away=[1, 2, 3, 4]))))
        self.assertIsNone(P.went_ot(dict())); self.assertIsNone(P.went_ot(None))
        self.assertGreater(P.miles_between('BOS', 'LAL'), 2500); self.assertLess(P.miles_between('NY', 'BKN'), 10)
        self.assertIsNone(P.miles_between('BOS', 'XXX'))

    def test_context_from_schedule(self):
        S = {'9': dict(event_id='9', start='2026-12-21T00:00Z', home='DEN', away='BOS', home_team=dict(id='7', displayName='Denver Nuggets'),
                       away_team=dict(id='2', displayName='Boston Celtics')),
             '8': dict(event_id='8', start='2026-12-20T00:00Z', home='LAL', away='BOS', home_team=dict(id='13', displayName='Los Angeles Lakers'),
                       away_team=dict(id='2', displayName='Boston Celtics'), linescores=dict(home=[1, 2, 3, 4, 9], away=[1, 2, 3, 4, 8]))}
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'data', 'nba')); json.dump(S, open(os.path.join(d, 'data', 'nba', 'schedule.json'), 'w'))
            e = dict(id='o1', home_team='Denver Nuggets', away_team='Boston Celtics')
            c = P.context(lambda u: None, 'nba', e, dt.datetime(2026, 12, 21, 0, tzinfo=dt.timezone.utc), {}, {}, root=d)
        self.assertEqual(c['b2b'], dict(home=False, away=True)); self.assertEqual(c['ot_last'], dict(away=True))
        self.assertTrue(800 < c['miles']['away'] < 900)          # LA -> Denver ~830 mi
        self.assertIs(c['postseason'], False)                      # December: regular season, no ESPN call
        self.assertEqual(c['abbr'], dict(home='DEN', away='BOS'))

    def test_season_type_from_espn_in_spring(self):
        g = dict(event_id='77', start='2027-04-25T23:00Z')
        calls = []
        def get(u):
            calls.append(u); return dict(events=[dict(id='77', season=dict(year=2027, type=3))])
        cache = {}
        self.assertEqual(P.season_type(get, 'nba', g, cache), 3); n = len(calls)
        self.assertEqual(P.season_type(get, 'nba', g, cache), 3); self.assertEqual(len(calls), n)      # cached
        self.assertIsNone(P.season_type(lambda u: None, 'nba', dict(g, event_id='78'), {}))           # unreadable -> None (no row)
        self.assertEqual(P.season_type(lambda u: 1 / 0, 'nba', dict(g, start='2027-01-10T00:00Z'), {}), 2)   # winter: no call at all

    def test_opp_threes_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'nba.jsonl.gz')
            with gzip.open(p, 'wt') as f:
                for i in range(6):     # MIA plays 6 games; its opponents make 10, 11, ... 15 threes
                    f.write(json.dumps(dict(event_id=str(i), start=f'2026-12-{10 + i}T00:30Z', home='MIA', away='BOS', players={
                        'a': {'team': 'BOS', 'threePointFieldGoalsMade-threePointFieldGoalsAttempted': f'{10 + i}-30'},
                        'b': {'team': 'MIA', 'threePointFieldGoalsMade-threePointFieldGoalsAttempted': '1-2'}})) + '\n')
            P._BOX.pop(p, None)
            self.assertAlmostEqual(P.opp_threes_allowed('MIA', '2026-12-20T00:30:00Z', p), 12.5)
            self.assertIsNone(P.opp_threes_allowed('MIA', '2026-12-14T00:30:00Z', p))            # ET day 12/13: only 4 earlier games (needs 5)
            self.assertAlmostEqual(P.opp_threes_allowed('BOS', '2026-12-20T00:30:00Z', p), 1.0)
        self.assertEqual(P.OPP_ALLOWS_LOT, 13.5)


if __name__ == '__main__':
    unittest.main()

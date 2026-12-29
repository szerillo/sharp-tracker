"""12/17 (Sean, PROPS_FOLLOWUPS_2026-12-17): nine prop PAPER lanes (sharp/props_paper_1217.py). Paper only: never live, never on the board."""
import datetime as dt, json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import props_paper_1217 as P
from sharp import lane_tiers as LT

NOW = dt.datetime(2026, 12, 18, 0, 0, tzinfo=dt.timezone.utc)
FRESH = '2026-12-17T23:58:00Z'


def ev(markets, start='2026-12-18T00:20:00Z', eid='e1'):
    """markets = {(mk, player): {book: {(side, line): price}}}; Pinnacle quotes stamped FRESH."""
    bk = {}
    for (mk, pl), books in markets.items():
        for b, q in books.items():
            m = bk.setdefault(b, {}).setdefault(mk, [])
            for (side, ln), pr in q.items(): m.append(dict(name=side.title(), description=pl, price=pr, point=ln))
    return dict(id=eid, home_team='Home Team', away_team='Away Team', commence_time=start,
                bookmakers=[dict(key=b, markets=[dict(key=mk, last_update=FRESH, outcomes=oc) for mk, oc in ms.items()]) for b, ms in bk.items()])


def ctx(side='home', fav='home', total=225.0, b2b=None):
    return dict(team_of=lambda p: side, favorite=fav, total=total, b2b=b2b or dict(home=False, away=False))


class Paper(unittest.TestCase):
    def test_never_live(self):
        lanes = set(P.LANES) | {P.TAG_LANE}
        self.assertEqual(len(lanes), 12)      # 12/17: + nba_threes_under_dog_b2b_nopin (paper); 12/19: + playoffs assists, OT-last-night points (paper)
        # 12/17 later (Sean): only the three 0.1u pilots may be live; the other six stay paper
        self.assertEqual(lanes & set(LT.LIVE_LANES), set(LT.PILOT_1217))
        self.assertEqual(set(LT.PILOT_1217), {'nba_threes_under_dog_b2b', 'nba_reb_under_star_home_or_dog'})      # 12/18: rebounds live again
        self.assertEqual(lanes, set(LT.PAPER_LANES_1217))
        for lane in lanes:      # a row NOT stamped pilot_live is paper in every lane, pilots included
            b = dict(rule=lane, src='props', cat='lean C', start='2027-01-05T00:00:00Z')
            LT.apply(b); self.assertEqual((b['cat'], b['lane_tier']), ('paper P', 'paper'))

    def test_books_are_ours_except_the_reference_lane(self):
        for lane, R in P.LANES.items():
            bk = set(R.get('books', P.BOOKS))
            if R.get('reference_only'): self.assertEqual(bk, {'betrivers'})
            elif R.get('bettable'): self.assertEqual(bk, {'fanduel', 'williamhill_us'}, lane)      # 12/19 split-hunt paper lanes: FD / Caesars price (no DK)
            else: self.assertEqual(bk, {'fanduel', 'williamhill_us', 'draftkings'}, lane)
        # 12/17: MGM is fetched for the no-Pinnacle lane's consensus fair ONLY; it is never a price book for any lane
        self.assertNotIn('betmgm', P.BOOKS); self.assertTrue(all('betmgm' not in R.get('books', P.BOOKS) for R in P.LANES.values()))
        self.assertEqual(set(P.books_for('nba')) - set(P.BOOKS) - set(P.REF_BOOKS), {'betmgm'})

    def test_threes_late_window_and_gap(self):
        m = {('player_threes', 'X'): {'pinnacle': {('over', 2.5): 2.0, ('under', 2.5): 2.0}, 'fanduel': {('under', 2.5): 2.06}, 'betmgm': {('under', 2.5): 2.5}}}
        r = P.flag('nba', ev(m, start='2026-12-18T00:20:00Z'), NOW, set(), ctx())        # 20 min out, +3%
        self.assertEqual([(x['lane'], x['book'], x['ev'], x['tier'], x['live']) for x in r], [('nba_threes_under_late', 'FD', 3.0, 'paper', False)])
        self.assertEqual(P.flag('nba', ev(m, start='2026-12-18T00:45:00Z'), NOW, set(), ctx()), [])     # 45 min out: outside T-30
        m2 = {('player_threes', 'X'): {'pinnacle': {('over', 2.5): 2.0, ('under', 2.5): 2.0}, 'fanduel': {('under', 2.5): 2.03}}}
        self.assertEqual(P.flag('nba', ev(m2), NOW, set(), ctx()), [])        # +1.5%: under the 2% gap

    def test_stale_pinnacle_blocks_gap_lanes(self):
        m = {('player_threes', 'X'): {'pinnacle': {('over', 2.5): 2.0, ('under', 2.5): 2.0}, 'fanduel': {('under', 2.5): 2.2}}}
        d = ev(m); d['bookmakers'][0]['markets'][0]['last_update'] = '2026-12-17T23:40:00Z'      # 20 min old
        self.assertEqual(P.flag('nba', d, NOW, set(), ctx()), [])

    def test_rebounds_star_home_or_dog(self):
        m = {('player_rebounds', 'X'): {'pinnacle': {('over', 9.5): 2.0, ('under', 9.5): 2.0}, 'draftkings': {('under', 9.5): 2.1}},
             ('player_points', 'X'): {'pinnacle': {('over', 24.5): 1.9, ('under', 24.5): 1.9}}}
        d = ev(m, start='2026-12-18T00:50:00Z')
        self.assertEqual([x['lane'] for x in P.flag('nba', d, NOW, set(), ctx('home', 'home'))], ['nba_reb_under_star_home_or_dog'])  # star at home
        self.assertEqual([x['lane'] for x in P.flag('nba', d, NOW, set(), ctx('away', 'home'))], ['nba_reb_under_star_home_or_dog'])  # dog
        self.assertEqual(P.flag('nba', d, NOW, set(), ctx('away', 'away')), [])                                                         # away fav
        r = P.flag('nba', d, NOW, set(), ctx('home', 'home'))[0]
        self.assertEqual((r['tags']['tier'], r['tags']['homeaway'], r['tags']['favdog']), ('star', 'home', 'fav'))

    def test_team_unknown_skips_team_lanes(self):
        m = {('player_assists', 'X'): {'pinnacle': {('over', 5.5): 2.0, ('under', 5.5): 2.0}, 'draftkings': {('under', 5.5): 2.1}}}
        c = ctx(); c['team_of'] = lambda p: None
        self.assertEqual(P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), c), [])

    def test_assists_b2b(self):
        m = {('player_assists', 'X'): {'pinnacle': {('over', 5.5): 2.0, ('under', 5.5): 2.0}, 'draftkings': {('under', 5.5): 2.1}}}
        d = ev(m, start='2026-12-18T00:50:00Z')
        self.assertEqual(P.flag('nba', d, NOW, set(), ctx(b2b=dict(home=False, away=False))), [])
        self.assertEqual([x['lane'] for x in P.flag('nba', d, NOW, set(), ctx(b2b=dict(home=True, away=False)))], ['nba_ast_under_b2b'])

    def test_main_line_lanes_need_no_gap(self):
        m = {('player_rebounds', 'X'): {'pinnacle': {('over', 8.5): 1.87, ('under', 8.5): 1.95}, 'fanduel': {('under', 8.5): 1.87}}}
        d = ev(m, start='2026-12-18T00:50:00Z')
        self.assertEqual([x['lane'] for x in P.flag('nba', d, NOW, set(), ctx('away', 'away', total=218.5))], ['nba_reb_under_highline_lowtotal'])
        self.assertEqual(P.flag('nba', d, NOW, set(), ctx('away', 'away', total=226.0)), [])        # mid total
        m3 = {('player_threes', 'Y'): {'pinnacle': {('over', 1.5): 1.8, ('under', 1.5): 2.05}, 'draftkings': {('under', 1.5): 1.9}}}
        d3 = ev(m3, start='2026-12-18T00:50:00Z')
        self.assertEqual([x['lane'] for x in P.flag('nba', d3, NOW, set(), ctx('away', 'home', b2b=dict(home=False, away=True)))], ['nba_threes_under_dog_b2b'])
        self.assertEqual(P.flag('nba', d3, NOW, set(), ctx('home', 'home', b2b=dict(home=True, away=True))), [])

    def test_pra_betrivers_reference_only(self):
        m = {('player_points_rebounds_assists', 'X'): {'pinnacle': {('over', 30.5): 2.0, ('under', 30.5): 2.0}, 'betrivers': {('under', 30.5): 2.1},
                                                       'fanduel': {('under', 30.5): 2.5}}}
        r = P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx())
        self.assertEqual([(x['lane'], x['book'], x['reference_only']) for x in r], [('nba_pra_under_betrivers_ref', 'BetRivers', True)])
        m['player_points_rebounds_assists', 'X']['pinnacle'] = {('over', 25.5): 2.0, ('under', 25.5): 2.0}
        m['player_points_rebounds_assists', 'X']['betrivers'] = {('under', 25.5): 2.1}
        self.assertEqual(P.flag('nba', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx()), [])     # line under 27.5

    def test_nfl_receptions_top_away(self):
        m = {('player_receptions', 'X'): {'pinnacle': {('over', 5.5): 1.9, ('under', 5.5): 1.9}, 'draftkings': {('under', 5.5): 1.85}},
             ('player_reception_yds', 'X'): {'pinnacle': {('over', 72.5): 1.9, ('under', 72.5): 1.9}}}
        d = ev(m, start='2026-12-18T00:50:00Z')
        self.assertEqual([x['lane'] for x in P.flag('nfl', d, NOW, set(), ctx('away'))], ['nfl_rec_under_top_away'])
        self.assertEqual(P.flag('nfl', d, NOW, set(), ctx('home')), [])

    def test_mlb_k_both_sides(self):
        m = {('pitcher_strikeouts', 'P'): {'pinnacle': {('over', 5.5): 2.0, ('under', 5.5): 2.0}, 'fanduel': {('over', 5.5): 2.1, ('under', 5.5): 1.8}}}
        r = P.flag('mlb', ev(m, start='2026-12-18T00:50:00Z'), NOW, set(), ctx())
        self.assertEqual([(x['lane'], x['side'], x['tags']['tier']) for x in r], [('mlb_k_gap', 'over', 'K mid')])

    def test_dedupe_looks_close_and_grade(self):
        m = {('player_threes', 'X'): {'pinnacle': {('over', 2.5): 2.0, ('under', 2.5): 2.0}, 'fanduel': {('under', 2.5): 2.1}}}
        seen = set(); r = P.flag('nba', ev(m), NOW, seen, ctx())
        self.assertEqual(len(r), 1); self.assertEqual(P.flag('nba', ev(m), NOW, seen, ctx()), [])
        later = NOW + dt.timedelta(minutes=8)
        m['player_threes', 'X']['pinnacle'] = {('over', 2.5): 2.2, ('under', 2.5): 1.8}
        P.look(r, ev(m), later)
        self.assertEqual(len(r[0]['looks']), 2); self.assertGreater(r[0]['clv'], 0); self.assertEqual(r[0]['close_mb'], 12.0)
        stat = lambda sp, mk, p: p['v']
        P.grade(r[0], {'v': 1}, stat); self.assertEqual((r[0]['won'], r[0]['units']), (1, round(0.25 * 1.1, 3)))
        rec = P.record(r); self.assertEqual(rec['nba_threes_under_late']['won'], 1)

    def test_tags_on_live_threes_rows(self):
        m = {('player_threes', 'X'): {'pinnacle': {('over', 2.5): 2.0, ('under', 2.5): 2.0}}, ('player_points', 'X'): {'pinnacle': {('over', 14.5): 1.9, ('under', 14.5): 1.9}}}
        live = [dict(key='k1', odds_id='e1', market='player_threes', player='X', line=2.5, price=2.1, start='2026-12-18T00:20:00Z')]
        tagged = set(); t = P.tag_live_threes(live, tagged, ev(m), NOW, ctx('away', 'home', b2b=dict(home=False, away=True)))
        self.assertEqual(t[0]['tags']['tier'], 'starter'); self.assertEqual((t[0]['tags']['favdog'], t[0]['tags']['rest']), ('dog', 'b2b'))
        self.assertEqual(P.tag_live_threes(live, tagged, ev(m), NOW, ctx()), [])

    def test_clippers_name_matches_espn(self):
        S = {'9': dict(event_id='9', start='2026-12-18T03:00Z', home_team=dict(id='9', displayName='Golden State Warriors'), away_team=dict(id='12', displayName='LA Clippers'))}
        self.assertEqual(P.sched_game(S, 'Golden State Warriors', 'Los Angeles Clippers', P.ts('2026-12-18T03:00Z'))['event_id'], '9')

    def test_b2b_from_schedule(self):
        S = {'1': dict(start='2026-12-17T00:00Z', home_team=dict(id='7', displayName='A'), away_team=dict(id='9', displayName='B')),
             '2': dict(start='2026-12-18T00:30Z', home_team=dict(id='7', displayName='A'), away_team=dict(id='5', displayName='C'))}
        st = P.ts('2026-12-18T00:30Z')
        self.assertTrue(P.played_day_before(S, '7', st)); self.assertFalse(P.played_day_before(S, '5', st))

    def test_run_writes_paper_rows_off_the_board(self):
        m = {('player_threes', 'X'): {'pinnacle': {('over', 2.5): 2.0, ('under', 2.5): 2.0}, 'fanduel': {('under', 2.5): 2.1}}}
        d = ev(m)

        def get(u):
            if '/events?' in u: return [dict(id='e1', commence_time=d['commence_time'], home_team='Home Team', away_team='Away Team')] if 'basketball' in u else []
            if '/odds?' in u and '/events/' not in u: return [dict(id='e1', home_team='Home Team', away_team='Away Team', bookmakers=[dict(key='pinnacle', markets=[
                dict(key='h2h', outcomes=[dict(name='Home Team', price=1.5), dict(name='Away Team', price=2.7)]), dict(key='totals', outcomes=[dict(name='Over', point=219.5, price=1.9)])])])]
            if '/events/e1/odds' in u: return d
            return None
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, 'data', 'nba'))
            new, rec = P.run('k', get, 'api', NOW, lambda *a: '401', path=os.path.join(t, 'l.jsonl'), tags_path=os.path.join(t, 't.jsonl'),
                             live_path=os.path.join(t, 'none.jsonl'), root=t)
            rows = [json.loads(l) for l in open(os.path.join(t, 'l.jsonl'))]
        self.assertEqual(new, 1); self.assertEqual(rows[0]['espn'], '401'); self.assertFalse(rows[0]['live']); self.assertTrue(rows[0]['paper_only'])
        self.assertEqual(rows[0]['tags']['total_tier'], 'low')
        self.assertEqual(rec['nba_threes_under_late']['rows'], 1)


if __name__ == '__main__':
    unittest.main()

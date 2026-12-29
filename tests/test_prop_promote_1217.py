"""12/17 ~11:00 ET (Sean): "re-promote NHL assists using the new method; if the other prop lanes SHOULD be profitable, promote them too".
  - nhl_assists_gap live again (0.25u) for games from RELIVE_1217, only when EV on Pinnacle's Shin no-vig fair is 4%+.
  - Three 12/17 paper lanes live as 0.1u pilots, stamped once at flag time, self-stopping at 100 live rows or -5u (1u flat),
    never stacking on a held player / stat / side, never a reference-only lane.
Run: python3 -m unittest tests.test_prop_promote_1217"""
import os, sys, json, tempfile, datetime as dt, unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import lane_tiers as LT, props_paper_lanes as PPL, props_paper_1217 as P

RL = LT.RELIVE_1217['nhl_assists_gap']
AFTER = '2026-12-18T00:00:00Z'
OLD = '2026-12-16T00:10:00Z'          # before PAPER_1217_FROM: old live record
GAP = '2026-12-17T12:00:00Z'          # paper window


def arow(**k):
    # Pinnacle 2.60 / 1.50 on a 0.5 assists line; DK over 3.10 -> proportional fair 0.366, EV +13.5%; Shin fair is lower (long shot)
    r = dict(key='pl:e|player_assists|Y|0.5|over', lane='nhl_assists_gap', sport='nhl', market='player_assists', side='over', line=0.5,
             start=AFTER, flagged=AFTER, fresh=True, ev_strict=1.0, pin_over=2.60, pin_under=1.50, price=3.10)
    r.update(k); return r


class Assists(unittest.TestCase):
    def test_lane_live_and_size(self):
        self.assertIn('nhl_assists_gap', LT.LIVE_LANES)
        self.assertEqual(LT.prop_size_u('nhl_assists_gap'), 0.25)
        self.assertGreater(RL, LT.PAPER_1217_FROM)

    def test_shin_gate(self):
        r = arow()
        e = PPL.shin_ev(r); self.assertIsNotNone(e)
        prop = (1 / 2.6) / (1 / 2.6 + 1 / 1.5) * 3.10 - 1
        self.assertLess(e, prop)                                   # Shin is stricter on the long-shot over
        self.assertEqual(PPL.is_live(r), e >= 0.04)
        # proportional EV 4%+ but Shin < 4% -> not live
        lo = arow(price=2.85)
        self.assertGreaterEqual((1 / 2.6) / (1 / 2.6 + 1 / 1.5) * 2.85 - 1, 0.04)
        self.assertLess(PPL.shin_ev(lo), 0.04); self.assertFalse(PPL.is_live(lo))
        # clear Shin edge -> live
        hi = arow(price=3.60); self.assertGreaterEqual(PPL.shin_ev(hi), 0.04); self.assertTrue(PPL.is_live(hi))
        # under side uses 1 - fair
        un = arow(side='under', price=1.75, key='pl:e|player_assists|Y|0.5|under')
        self.assertAlmostEqual(PPL.shin_ev(un), (1 - __import__('sharp.devig', fromlist=['x']).devig_pair(1 / 2.6, 1 / 1.5, 'shin')) * 1.75 - 1)
        # old checks still apply
        self.assertFalse(PPL.is_live(dict(hi, fresh=False))); self.assertFalse(PPL.is_live(dict(hi, ev_strict=0)))

    def test_fail_closed_without_pinnacle(self):
        for k in ('pin_over', 'pin_under', 'price'):
            r = arow(price=3.60); r.pop(k); self.assertFalse(PPL.is_live(r), k)
        self.assertFalse(PPL.is_live(arow(price=3.60, pin_over='x')))

    def test_windows(self):
        hi = dict(price=3.60)
        self.assertFalse(PPL.is_live(arow(start=GAP, flagged=GAP, **hi)))             # paper window stays paper
        self.assertFalse(LT.live_at('nhl_assists_gap', GAP)); self.assertTrue(LT.live_at('nhl_assists_gap', RL))
        self.assertTrue(PPL.is_live(arow(start=OLD, flagged=OLD, price=2.85)))       # old history: old rule, no Shin gate
        b = dict(id='pr:x', src='props', cat='lean C', rule='nhl_assists_gap', sport='nhl', start=AFTER, flagged=AFTER)
        out = LT.apply(dict(b)); self.assertEqual(out['cat'], 'lean C'); self.assertNotEqual(out.get('lane_tier'), 'paper')
        self.assertEqual(LT.size(out, 0.25), 0.25)
        g = LT.apply(dict(b, start=GAP)); self.assertEqual((g['cat'], g['lane_tier']), ('paper P', 'paper'))

    def test_row_carries_ev_shin(self):
        now = dt.datetime(2026, 12, 18, 0, 0, tzinfo=dt.timezone.utc)
        d = dict(id='e', home_team='H', away_team='A', commence_time='2026-12-18T00:40:00Z', bookmakers=[
            dict(key='pinnacle', markets=[dict(key='player_assists', outcomes=[dict(name='Over', description='Y', point=0.5, price=2.6), dict(name='Under', description='Y', point=0.5, price=1.5)])]),
            dict(key='draftkings', markets=[dict(key='player_assists', outcomes=[dict(name='Over', description='Y', point=0.5, price=3.6)])])])
        rows = PPL.flag('nhl', d, now, set())
        self.assertEqual(len(rows), 1); self.assertAlmostEqual(rows[0]['ev_shin'], round(100 * PPL.shin_ev(rows[0]), 1))


T0 = '2026-12-18T00:30:00Z'


FIRST = ['Ann Able','Ben Baker','Cal Cole','Dan Dunn','Eli Eads','Fay Ford','Gus Gale','Hal Hart','Ike Irwin','Jon Judd']
LAST = ['Alpha','Bravo','Charlie','Delta','Echo','Foxtrot','Golf','Hotel','India','Juliet']


def nm_(i): return f'{FIRST[i % 10]} {LAST[i // 10]}'


def prow(lane='nba_threes_under_dog_b2b', player='Pat One', n=0, **k):
    r = dict(key=f'p17:{lane}:e{n}|m|{player}|under', lane=lane, sport='nba', market={'nba_ast_under_b2b': 'player_assists',
             'nba_threes_under_dog_b2b': 'player_threes'}.get(lane, 'player_rebounds'), player=player, side='under', line=5.5,
             game='A @ H', start='2026-12-18T01:00:00Z', flagged=T0, price=1.91, pin_age_min=1.0, tier='paper', live=False, paper_only=True)
    r.update(k); return r


class Pilots(unittest.TestCase):
    def test_sets_and_sizes(self):
        # 12/17 r2 (Sean): reb / ast back to paper; 12/18 (Sean): rebounds back LIVE at 0.25u, assists stays paper
        self.assertEqual(set(LT.PILOT_1217), {'nba_threes_under_dog_b2b', 'nba_reb_under_star_home_or_dog'})
        self.assertNotIn('nba_ast_under_b2b', LT.LIVE_LANES); self.assertEqual(LT.prop_size_u('nba_reb_under_star_home_or_dog'), 0.25)
        self.assertEqual(LT.prop_size_u('nba_threes_under_dog_b2b'), 0.5)             # 12/17 4:30 PM (Sean): raised to 0.5u
        for lane in LT.PILOT_1217:
            self.assertIn(lane, LT.LIVE_LANES)
            self.assertFalse(P.LANES[lane].get('reference_only'))
        for lane in set(P.LANES) - set(LT.PILOT_1217): self.assertNotIn(lane, LT.LIVE_LANES, lane)
        self.assertNotIn('nba_pra_under_betrivers_ref', LT.PILOT_1217)      # BetRivers: no account
        self.assertEqual(LT.PILOT_MAX_ROWS, 100); self.assertEqual(LT.PILOT_STOP_UNITS, -5.0); self.assertEqual(LT.pilot_stop_units('nba_threes_under_dog_b2b'), -12.5)

    def test_stamp_live(self):
        r = prow(); P.pilot_decide([], [r])
        self.assertIs(r['pilot_live'], True); self.assertTrue(P.is_live(r)); self.assertEqual(r['tier'], 'live')

    def test_stamp_paper_reasons(self):
        cases = [prow(flagged='2026-12-17T20:00:00Z'), prow(start='2026-12-17T20:30:00Z'), prow(pin_age_min=11), prow(pin_age_min=None),
                 prow(price=1.15), prow(price=None), prow(lane='nba_threes_under_late'), prow(lane='nba_pra_under_betrivers_ref', reference_only=True)]
        for r in cases:
            P.pilot_decide([], [r])
            self.assertFalse(P.is_live(r), r)
            if r['lane'] in LT.PILOT_1217: self.assertIs(r['pilot_live'], False, r)
            else: self.assertNotIn('pilot_live', r)            # non-pilot lanes are never stamped
        # a non-pilot lane stamped by hand is still not live
        self.assertFalse(P.is_live(prow(lane='nba_threes_under_late', pilot_live=True)))

    def test_no_stacking(self):
        held = [dict(sport='nba', market='player_threes', player='Pat One', game='A @ H', start='2026-12-18T01:00:00Z', key='x')]   # live threes lane
        r = prow(lane='nba_threes_under_dog_b2b'); P.pilot_decide([], [r], held); self.assertIs(r['pilot_live'], False)
        r2 = prow(lane='nba_threes_under_dog_b2b', player='Sam Two'); P.pilot_decide([], [r2], held); self.assertIs(r2['pilot_live'], True)
        # same player, other stat -> fine; two pilot rows on the same player/stat/side -> only the first
        a, b = prow(lane='nba_threes_under_dog_b2b', n=1, player='Kit Kane'), prow(lane='nba_threes_under_dog_b2b', n=2, player='Kit Kane')
        b['key'] += 'x'; P.pilot_decide([], [a, b]); self.assertEqual((a['pilot_live'], b['pilot_live']), (True, False))
        # a rematch (other start) is not the same bet
        c = prow(lane='nba_threes_under_dog_b2b', start='2027-01-20T01:00:00Z', flagged='2027-01-20T00:30:00Z')
        P.pilot_decide([], [c], held); self.assertIs(c['pilot_live'], True)

    def test_stop_after_100(self):
        prior = [prow(n=i, player=nm_(i), pilot_live=True) for i in range(100)]
        r = prow(player='Zed Zulu'); P.pilot_decide(prior, [r]); self.assertIs(r['pilot_live'], False); self.assertIn('100', r['pilot_why'])
        r = prow(player='Zed Zulu'); P.pilot_decide(prior[:99], [r]); self.assertIs(r['pilot_live'], True)
        
    def test_stop_at_minus_12_5u(self):
        # 12/17 ~21:30 ET (Sean): the threes pilot's stop moved from -5u to -12.5u (1u flat, tracker record); 13 losses = -13u
        lost = [prow(n=i, player=nm_(i), pilot_live=True, won=0) for i in range(13)]
        r = prow(player='Zed Zulu'); P.pilot_decide(lost, [r]); self.assertIs(r['pilot_live'], False); self.assertIn('-12.5u', r['pilot_why'])
        r = prow(player='Zed Zulu'); P.pilot_decide(lost[:12] + [prow(n=29, player='Wes West', pilot_live=True, won=1, price=1.91)], [r]); self.assertIs(r['pilot_live'], True)
        # ungraded / void rows don't count toward the loss stop
        r = prow(player='Zed Zulu'); P.pilot_decide(lost[:12] + [prow(n=28, player='Val Vine', pilot_live=True, won='void')], [r]); self.assertIs(r['pilot_live'], True)
        # the old -5u level no longer stops it
        r = prow(player='Zed Zulu'); P.pilot_decide(lost[:5], [r]); self.assertIs(r['pilot_live'], True, r['pilot_why'])

    def test_board_and_bet_log_rows(self):
        now = dt.datetime(2026, 12, 18, 0, 31, tzinfo=dt.timezone.utc)
        live = prow(); P.pilot_decide([], [live]); paper = prow(lane='nba_threes_under_late', n=5)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'l.jsonl')
            with open(p, 'w') as f:
                for r in (live, paper, dict(live, key='g', won=1)): f.write(json.dumps(r) + '\n')
            B = P.board_rows(now, p)
        self.assertEqual([r['key'] for r in B], [live['key']])
        self.assertEqual((B[0]['live'], B[0]['tier'], B[0]['size_u']), (True, 'live', 0.5))
        b = dict(id='pr:' + live['key'], src='props', cat='lean C', rule=live['lane'], sport='nba', pilot_live=True, start=live['start'], flagged=live['flagged'])
        out = LT.apply(dict(b)); self.assertEqual(out['cat'], 'lean C'); self.assertEqual(LT.size(out, 0.5), 0.5)
        nb = LT.apply(dict(b, pilot_live=False, cat='paper P')); self.assertEqual((nb['cat'], nb['lane_tier']), ('paper P', 'paper'))

    def test_props_live_adds_pilots_without_touching_other_rows(self):
        src = open(os.path.join(ROOT, 'sharp', 'props_live.py')).read()
        self.assertEqual(src.count('_add_pilots(open_)'), 3)      # def + before the first dump + the rewrite after the 1217 run
        self.assertIn("if r.get('key') not in have", src)

    def test_bet_log_uses_is_live(self):
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn("live = P17.is_live(p)", src); self.assertIn("cat='lean C' if live else 'paper P', rule=p['lane']", src)


class Round2(unittest.TestCase):
    """12/17 ~2:25 PM ET (Sean): reb / ast pilots back to paper; threes dog-b2b at 0.25u; never both it and the threes lane on one bet."""
    def test_demoted_lanes_never_live(self):
        for lane in ('nba_ast_under_b2b',):          # 12/18: rebounds is live again (tests/test_b2b_stack_reb_1218.py); assists stays paper
            r = prow(lane=lane); P.pilot_decide([], [r])
            self.assertNotIn('pilot_live', r); self.assertFalse(P.is_live(dict(r, pilot_live=True)))
            b = LT.apply(dict(rule=lane, src='props', cat='lean C', start=AFTER, pilot_live=True))
            self.assertEqual((b['cat'], b['lane_tier']), ('paper P', 'paper'))
        # 12/18: rebounds rows for games before its own start (PILOT_LANE_FROM, 4 AM ET 12/18) stay paper, even if mis-stamped
        r = prow(lane='nba_reb_under_star_home_or_dog'); P.pilot_decide([], [r])
        self.assertIs(r['pilot_live'], False); self.assertFalse(P.is_live(dict(r, pilot_live=True)))

    def test_threes_lane_yields_to_pilot(self):
        pilot = prow(); P.pilot_decide([], [pilot])
        self.assertTrue(pilot['pilot_live'])
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'l.jsonl'); open(p, 'w').write(json.dumps(pilot) + '\n' + json.dumps(prow(lane='nba_ast_under_b2b', player='Ann Able')) + '\n')
            K = P.pilot_held_keys(p)
        self.assertEqual(len(K), 1)
        lane_row = dict(sport='nba', market='player_threes', player='Pat One', game='A @ H', start=pilot['start'], key='t1')   # no side: threes lane = under
        self.assertTrue(P.threes_blocked(lane_row, K))
        self.assertFalse(P.threes_blocked(dict(lane_row, player='Sam Two'), K))
        self.assertFalse(P.threes_blocked(dict(lane_row, start='2027-01-20T01:00:00Z'), K))
        self.assertFalse(P.threes_blocked(dict(lane_row, market='player_points'), K))
        # review r2 #1: a start listing that moved across an hour (00:55 -> 01:05) is still the same bet
        self.assertTrue(P.threes_blocked(dict(lane_row, start='2026-12-18T01:09:00Z'), P.Held([dict(pilot, start='2026-12-18T00:55:00Z')])))
        # review r2 #2: a stamped row keeps its player even if its lane leaves the pilot list
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'l.jsonl'); open(p, 'w').write(json.dumps(dict(pilot, lane='nba_ast_under_b2b')) + '\n')
            self.assertTrue(P.threes_blocked(lane_row, P.pilot_held_keys(p)))

    def test_props_live_and_bet_log_wire_the_yield(self):
        src = open(os.path.join(ROOT, 'sharp', 'props_live.py')).read()
        self.assertIn("lane_(r) == 'nba_threes_under_gap' and _tb(r)", src); self.assertIn('_tb = lambda r: True', src)     # fail closed
        bl = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn("cat='lean C' if live and not yld and not fav_ and not dup_ else 'paper P'", bl)



class NoPinnacle(unittest.TestCase):
    """12/17 (Sean): threes unders for players Pinnacle doesn't price, dog on a b2b: PAPER sub-lane (backtest failed the pilot bar)."""
    def _d(self, pin=False):
        def ou(desc, ln, o, u): return [dict(name='Over', description=desc, point=ln, price=o), dict(name='Under', description=desc, point=ln, price=u)]
        bm = [dict(key='draftkings', markets=[dict(key='player_threes', outcomes=ou('Bob Bench', 0.5, 1.80, 2.00))]),
              dict(key='fanduel', markets=[dict(key='player_threes', outcomes=ou('Bob Bench', 0.5, 1.83, 1.95))]),
              dict(key='betmgm', markets=[dict(key='player_threes', outcomes=ou('Bob Bench', 0.5, 1.85, 1.95))])]
        if pin: bm.append(dict(key='pinnacle', markets=[dict(key='player_threes', outcomes=ou('Bob Bench', 0.5, 1.90, 1.92))]))
        return dict(id='e', home_team='H', away_team='A', commence_time='2026-12-18T01:00:00Z', bookmakers=bm)

    def test_paper_only(self):
        lane = 'nba_threes_under_dog_b2b_nopin'
        self.assertIn(lane, P.LANES); self.assertIn(lane, LT.PAPER_LANES_1217); self.assertNotIn(lane, LT.LIVE_LANES)
        self.assertNotIn(lane, LT.PILOT_1217)
        b = LT.apply(dict(rule=lane, src='props', cat='lean C', start=AFTER, pilot_live=True)); self.assertEqual(b['cat'], 'paper P')

    def test_flags_only_without_pinnacle(self):
        now = dt.datetime(2026, 12, 18, 0, 30, tzinfo=dt.timezone.utc)
        ctx = dict(team_of=lambda p: 'away', favorite='home', b2b=dict(away=True, home=False), total=220)
        rows = [r for r in P.flag('nba', self._d(), now, set(), ctx) if r['lane'] == 'nba_threes_under_dog_b2b_nopin']
        self.assertEqual(len(rows), 1); r = rows[0]
        self.assertEqual((r['line'], r['side'], r['book'], r['price'], r['cons_books']), (0.5, 'under', 'DK', 2.00, 3))
        self.assertFalse(r['live']); self.assertTrue(r['paper_only']); P.pilot_decide([], [r]); self.assertNotIn('pilot_live', r)
        self.assertEqual([r for r in P.flag('nba', self._d(pin=True), now, set(), ctx) if r['lane'] == 'nba_threes_under_dog_b2b_nopin'], [])
        # review: a bad consensus-only quote (0 / None) must not raise or stop the pass, and the pilot still flags
        bad = self._d(); bad['bookmakers'][2]['markets'][0]['outcomes'][0]['price'] = 0
        r2 = [r for r in P.flag('nba', bad, now, set(), ctx) if r['lane'] == 'nba_threes_under_dog_b2b_nopin']
        self.assertEqual(len(r2), 1); self.assertEqual(r2[0]['cons_books'], 2)
        bad['bookmakers'][0]['markets'][0]['outcomes'][1]['price'] = None
        P.flag('nba', bad, now, set(), ctx)        # no exception
        pd = self._d(pin=True)
        pd['bookmakers'][2]['markets'][0]['outcomes'][0]['price'] = 0
        self.assertTrue(any(r['lane'] == 'nba_threes_under_dog_b2b' for r in P.flag('nba', pd, now, set(), ctx)))
        fav = dict(ctx, favorite='away')
        self.assertEqual([r for r in P.flag('nba', self._d(), now, set(), fav) if r['lane'] == 'nba_threes_under_dog_b2b_nopin'], [])


if __name__ == '__main__':
    unittest.main()

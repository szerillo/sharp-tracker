"""Props search 12/10: fee, unique-prop counting, cumulative thresholds, clustered SE, BH padding, confirm family, and the no-edge null."""
import os, sys, math, unittest
import numpy as np
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp.research import props_search_score as S


def table(n_games=400, per_game=6, price=2.10, fair=0.5, null_over=0.5, seed=0, win=None):
    """One market, both sides of every prop quoted by all three books at the same price. EV = fair * price - 1."""
    rng = np.random.default_rng(seed); n = n_games * per_game
    g = np.repeat(np.arange(n_games), per_game); pid = np.arange(n)
    over_wins = (rng.random(n) < (0.5 if win is None else win)).astype(float)
    T = {}
    for s in (0, 1):
        res = over_wins if s == 0 else 1 - over_wins
        t = dict(fair_src=np.zeros(n, np.int32), g=g.astype(np.int32), day=np.array([f'2025-{1 + (x * 11) // n_games:02d}-{1 + x % 28:02d}' for x in g]),
                 mk=np.zeros(n, np.int32), side=np.full(n, s, np.int32), ln=np.full(n, 2.5), p_fd=np.full(n, price), p_dk=np.full(n, price - 0.05),
                 p_cz=np.full(n, np.nan), f_fd=np.full(n, fair), f_dk=np.full(n, fair), f_cz=np.full(n, fair), fairw=np.full(n, fair), res=res,
                 null_over=np.full(n, null_over), pin_over=np.full(n, fair), pid=pid.astype(np.int32), main=np.ones(n), extra=np.zeros(n),
                 move=np.full(n, np.nan))
        for k, v in t.items(): T[k] = v if k not in T else np.concatenate([T[k], v])
    return dict(sport='nba', gids=[f'g{i}' for i in range(n_games)], markets=['player_points'], tables={'T10': T}, lg=None,
                mkts_in={'T10': ['player_points']}, nb={}, files={})


class T(unittest.TestCase):
    def test_fee(self):
        self.assertAlmostEqual(1 / S.net_dec(2.0), 0.5 + 0.03 * 0.25)          # Novig taker 0.03 x p x (1-p)

    def test_unique_props_and_thresholds(self):
        D = table(n_games=50, per_game=4, price=2.10)                           # EV = 5% at FD, 2.5% at DK
        cells = {c['key']: c for c in S.flatten({'nba': D})}
        k = lambda side, bs, th: ('gap', 'nba', 'T10', 'PIN', 'player_points', side, bs, th)
        n = lambda c: c['train']['n'] + c['test']['n'] + c['fresh']['n']
        self.assertEqual(n(cells[k('over', 'best3', 1)]), 200)                  # one bet per prop, not one per book
        self.assertEqual(n(cells[k('both', 'best3', 5)]), 400)                  # 5% threshold includes EV exactly 5%
        self.assertNotIn(k('over', 'best3', 6), cells)
        self.assertEqual(n(cells[k('over', 'DK', 2)]), 200); self.assertNotIn(k('over', 'DK', 3), cells)
        self.assertEqual(n(cells[('gap', 'nba', 'T10', 'PIN', 'ALL', 'both', 'FD', 4)]), 400)

    def test_roi_and_cluster_se(self):
        D = table(n_games=40, per_game=5, price=2.0, fair=0.52); T_ = D['tables']['T10']
        T_['res'] = np.where(T_['side'] == 0, 1.0, 0.0)                         # every over wins
        c = {c['key']: c for c in S.flatten({'nba': D})}[('gap', 'nba', 'T10', 'PIN', 'player_points', 'over', 'FD', 2)]
        self.assertAlmostEqual(c['test']['roi'], S.net_dec(2.0) - 1); self.assertAlmostEqual(c['test']['roi_raw'], 1.0)
        self.assertEqual(c['test']['se'], 0.0)

    def test_bh_pads_empty_cells(self):
        q = S.bh_q([0.0001, 0.5], 1000)
        self.assertAlmostEqual(q[0], 0.1); self.assertEqual(q[1], 1.0)

    def test_confirm_family(self):
        cells = S.judge(S.flatten({'nba': table(price=2.10, fair=0.5)}), 500)
        fam = {c['key']: c['family'] for c in cells}
        self.assertEqual(fam[('gap', 'nba', 'T10', 'PIN', 'player_points', 'under', 'best3', 2)], 'confirm')
        self.assertEqual(fam[('gap', 'nba', 'T10', 'PIN', 'player_points', 'under', 'best3', 3)], 'discover')

    def test_null_n1_no_false_survivors_and_coupling(self):
        D = table(n_games=400, per_game=6, price=2.10, fair=0.5, null_over=0.5)
        sim = S.sim_results(D, 'N1', np.random.default_rng(1))['T10']
        n = len(sim) // 2
        self.assertTrue(np.all(sim[:n] + sim[n:] == 1))                         # over and under of one prop never both win
        self.assertLess(abs(sim[:n].mean() - 0.5), 0.03)
        ne = S.no_edge_over(D['tables']['T10'])
        self.assertTrue(np.allclose(ne, 0.5))                                   # 2.10 both sides: best prices sum under 100%, gap split
        D2 = table(n_games=400, per_game=6, price=1.87, fair=0.56)              # EV 4.7% vs the reference, but no edge at the price
        self.assertTrue(np.all(S.no_edge_over(D2['tables']['T10']) <= 1 / 1.87 + 1e-12))
        r = S.control({'nba': D2}, 'N1', 5, 500)
        self.assertEqual(r['mean'], 0.0)

    def test_real_edge_is_found(self):
        D = table(n_games=600, per_game=8, price=2.10, win=0.40)                # unders win 60% at 2.10
        cells = S.judge(S.flatten({'nba': D}), 500)
        c = {c['key']: c for c in cells}[('gap', 'nba', 'T10', 'PIN', 'player_points', 'under', 'best3', 3)]
        self.assertTrue(c['survivor']); self.assertGreater(c['test']['t'], 4)
        o = {c['key']: c for c in cells}[('gap', 'nba', 'T10', 'PIN', 'player_points', 'over', 'best3', 3)]
        self.assertFalse(o['survivor'])

    def test_nfl_snap_rule_map(self):
        # Sean 12/10: 0 snaps = void, any snap = grade. The map lists only players with a snap; ESPN LAR / WSH map to nflverse LA / WAS;
        # a regular-season and a playoff meeting of the same pair are paired in date order.
        import tempfile, datetime as dt
        from sharp.research import props_search_build as B
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, 'snap_counts_2025.csv'), 'w').write(
                'game_id,pfr_game_id,season,game_type,week,player,pfr_player_id,position,team,opponent,offense_snaps,offense_pct,defense_snaps,defense_pct,st_snaps,st_pct\n'
                '2025_03_WAS_LA,x,2025,REG,3,Puka Nacua,a,WR,LA,WAS,50,0.8,0,0,0,0\n'
                '2025_03_WAS_LA,x,2025,REG,3,Zero Snaps Jr.,b,WR,LA,WAS,0,0,0,0,0,0\n'
                '2025_03_WAS_LA,x,2025,REG,3,Gunner Only,c,CB,WAS,LA,0,0,0,0,7,0.3\n'
                '2025_20_WAS_LA,y,2025,DIV,20,Playoff Guy,d,RB,WAS,LA,30,0.5,0,0,0,0\n')
            box = lambda m, day: {'_meta': dict(home='LAR', away='WSH', start=dt.datetime(2025 if m > 6 else 2026, m, day, tzinfo=dt.timezone.utc))}
            S_ = B.load_snaps(d, {'reg': box(9, 21), 'post': box(1, 18)})
        self.assertEqual(set(S_['reg']), {'pukanacua', 'gunneronly'})          # special-teams snaps count; 0 snaps is absent = void
        self.assertEqual(set(S_['post']), {'playoffguy'})
        self.assertIn('player_anytime_td', B.NFL_ZERO)


if __name__ == '__main__':
    unittest.main()

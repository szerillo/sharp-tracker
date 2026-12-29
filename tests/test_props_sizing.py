"""12/9 props sizing (sharp/research/props_sizing.py): shrink, RCK bar, expand / retire rule, negative control. Synthetic fills; no network.
Run: python3 -m unittest tests.test_props_sizing"""
import json, os, sys, tempfile, unittest
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp.research import props_sizing as PS


def write(n_by_sub, win_p=0.55, fair=0.52, close=0.51, price=0.4762):
    """Synthetic lane: decimal 2.10, fair 0.52 (raw edge +9.2%), close 0.51, true win rate win_p."""
    d = tempfile.mkdtemp(); rng = np.random.default_rng(7); rows, paper = [], []; i = 0
    order = [mk for j in range(max(n_by_sub.values())) for mk, n in n_by_sub.items() if j < n]      # interleaved, so the later half holds every sub-market
    for mk in order:
        if True:
            key = f'g{i // 2}|{mk}|P{i}|2.5'; i += 1
            rows.append(dict(id='pr:' + key, src='props', rule='x', board_status='bet', event_id=f'g{i // 2}', price=price, venue='DK', won=int(rng.random() < win_p), size=0.25,
                             flagged=f'2026-11-{1 + i // 40:02d}T{i % 24:02d}:00:00Z', start='2026-11-30T00:00:00Z', market=mk))
            paper.append(dict(key=key, market=mk, fair=fair, close_fair=close, odds_id=f'g{i // 2}'))
    bl, pp = os.path.join(d, 'bl.json'), os.path.join(d, 'pp.jsonl')
    json.dump(dict(built='2026-12-09T00:00:00Z', rows=rows), open(bl, 'w'))
    with open(pp, 'w') as f:
        for p in paper: f.write(json.dumps(p) + '\n')
    return d, bl, pp


def run(bl, pp, d, *extra):
    oj = os.path.join(d, 'o.json'); old = sys.argv
    try: sys.argv = ['x', bl, pp, oj, os.path.join(d, 'o.md'), *extra]; PS.main()
    finally: sys.argv = old
    with open(oj) as f: return json.load(f)


class Sizing(unittest.TestCase):
    def test_slope_is_the_smaller_of_realized_and_clv_clipped_and_halved_under_200(self):
        d, bl, pp = write({'player_threes': 120, 'player_shots_on_goal': 120}, win_p=0.60)     # realized far above the close
        o = run(bl, pp, d); t = o['sub_markets']['NBA threes under']
        clv_slope = (0.51 * 2.1 - 1) / (0.52 * 2.1 - 1)
        self.assertAlmostEqual(o['pooled_auto_slope']['used'], clv_slope, places=2)             # the close caps it, not the hot results
        self.assertTrue(t['small_sample_flag']); self.assertAlmostEqual(t['slope_used'], 0.5 * o['pooled_auto_slope']['used'], places=3)
        self.assertTrue(t['call'].startswith('HOLD'))                                           # under 200 fills never expands

    def test_rck_meets_the_drawdown_bar_and_rounds_down(self):
        d, bl, pp = write({'player_threes': 150, 'player_shots_on_goal': 150})
        o = run(bl, pp, d); b = o['options']['(b) RCK on the shrunk edge']
        self.assertLessEqual(b['at_shrunk_edge']['p_down_20u'], 0.05)
        for s, t in o['sub_markets'].items():
            self.assertLessEqual(t['rck_stake_u'], t['rck_stake_u_exact'] + 1e-9); self.assertAlmostEqual(round(t['rck_stake_u'] / 0.05) * 0.05, t['rck_stake_u'], places=6)
        self.assertLess(o['options']['(c) half of (b)']['at_shrunk_edge']['max_dd_worst_5pct'], b['at_shrunk_edge']['max_dd_worst_5pct'])

    def test_expand_needs_200_fills_and_retire_on_zero_edge(self):
        d, bl, pp = write({'player_threes': 400}, win_p=0.60)
        self.assertTrue(run(bl, pp, d)['sub_markets']['NBA threes under']['call'].startswith('EXPAND'))
        d, bl, pp = write({'player_threes': 400}, win_p=0.40, close=0.45)                       # close below the price: shrunk edge 0
        t = run(bl, pp, d)['sub_markets']['NBA threes under']
        self.assertEqual(t['shrunk_edge_pct'], 0.0); self.assertTrue(t['call'].startswith('RETIRE TO PAPER')); self.assertEqual(t['rck_stake_u'], 0.0)

    def test_negative_control_drops_the_stake_and_shows_the_gap_in_the_rule_as_written(self):
        d, bl, pp = write({'player_threes': 120, 'player_shots_on_goal': 120}, win_p=0.62)
        real = run(bl, pp, d)['sub_markets']['NHL shots on goal under']; self.assertGreater(real['rck_stake_u'], 0.05)
        neg = run(bl, pp, d, '--negative', 'NHL shots on goal under')['sub_markets']
        self.assertLessEqual(neg['NHL shots on goal under']['rck_stake_u'], 0.05)               # the outside check
        self.assertGreater(neg['NBA threes under']['rck_stake_u'], 0.05)                        # the untouched sub-market keeps a stake
        strict = run(bl, pp, d, '--negative', 'NHL shots on goal under', '--strict-prereg')['sub_markets']['NHL shots on goal under']
        self.assertGreater(strict['rck_stake_u'], 0.05)                                         # as written, a small sub-market cannot fail on its own data

    def test_own_slope_fix_is_on_in_the_real_table_and_only_lowers(self):
        """12/9 (Sean GO): a sub-market under 200 fills whose OWN data shows no edge (close = price, results at break-even) gets slope 0
        and stake 0 in the real run, not 0.5 x pooled. Fails before the fix (amendment was negative-run only)."""
        d, bl, pp = write({'player_threes': 120, 'player_shots_on_goal': 120}, win_p=0.62)
        B = json.load(open(bl)); P = [json.loads(l) for l in open(pp)]
        rng = np.random.default_rng(11); keys = set()
        for r in B['rows']:
            if r['market'] == 'player_shots_on_goal': r['won'] = int(rng.random() < 0.4762); keys.add(r['id'][3:])
        for p in P:
            if p['key'] in keys: p['close_fair'] = 0.4762                # the flag still shows a raw edge; its own close and results do not
        json.dump(B, open(bl, 'w'))
        with open(pp, 'w') as f:
            for p in P: f.write(json.dumps(p) + '\n')
        fixed = run(bl, pp, d)['sub_markets']; strict = run(bl, pp, d, '--strict-prereg')['sub_markets']
        s, t = fixed['NHL shots on goal under'], strict['NHL shots on goal under']
        self.assertLessEqual(s['slope_used'], s['own_slope'] + 1e-9)
        self.assertLessEqual(s['rck_stake_u'], 0.05); self.assertGreater(t['rck_stake_u'], 0.05)     # as written it would still stake
        for k in fixed: self.assertLessEqual(fixed[k]['slope_used'], strict[k]['slope_used'] + 1e-9, k)   # the slope can only go down
        # Note (12/9): the lane-level RCK scale can then move freed risk to the other sub-markets (threes 0.40 -> 0.60u here). Research
        # table only; live props stay flat 0.25u. Flagged to Sean as a question, not changed here.


if __name__ == '__main__':
    unittest.main()

"""12/8 (Sean via Kirk, decision D2): the board's fee math matches what each venue charged on our fills (Kirk's
research/process/VENUE_FEES_2026-12-08.md). Kalshi unrounded; Polymarket US 0.0695 gross, ranked/capped net of the 70% rebate through 12/31;
Novig 0.03 pregame; ProphetX 2% of net winnings. Quotes before FEE_FIX_FROM keep the old board math. Run: python3 -m unittest tests.test_fees_1208"""
import os, sys, re, glob, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import constants as C, bet_log as B, stale_live as SL, venue_shop as VS

NEW = '2026-12-09T15:00:00Z'; OLD = '2026-12-05T15:00:00Z'


class Fees1208(unittest.TestCase):
    def test_kalshi_unrounded(self):
        for p in (0.3, 0.48, 0.5, 0.68):
            self.assertAlmostEqual(C.exch_fee('Kalshi', p, NEW), 0.07 * p * (1 - p), places=12)
        self.assertAlmostEqual(C.exch_fee('Kalshi', 0.41, NEW) * 304, 5.1477, delta=0.001)    # a real fill: 304 @ 0.41, fee_cost 5.1477
        self.assertEqual(C.exch_fee('Kalshi', 0.5, OLD), 0.02)                                 # older rows: unchanged

    def test_polymarket(self):
        g = 0.0695 * 0.25
        self.assertAlmostEqual(C.exch_fee('Polymarket', 0.5, NEW, routing=False), g, places=12)
        self.assertAlmostEqual(C.exch_fee('Polymarket', 0.5, NEW), g * 0.3, places=12)        # rebate counted in ranking/caps thru 12/31
        self.assertAlmostEqual(C.exch_fee('Polymarket', 0.5, '2027-01-02T00:00:00Z'), g, places=12)
        self.assertEqual(C.exch_fee('Polymarket', 0.5, OLD), 0.0)
        self.assertAlmostEqual(C.exch_fee('Polymarket', 0.52, NEW, routing=False) * 250, 4.34, delta=0.006)   # real order 250 @ 0.52, $4.34

    def test_novig_and_prophetx(self):
        self.assertAlmostEqual(C.exch_fee('Novig', 0.5, NEW), 0.0075)
        for p in (0.3, 0.55, 0.7):
            q = p + C.exch_fee('ProphetX', p, NEW)
            self.assertAlmostEqual(q * (1 - p) * 0.98, (1 - q) * p, places=12)                 # break-even after 2% of winnings
        self.assertEqual(C.exch_fee('ProphetX', 0.5, OLD), 0.0)

    def test_research_scripts_use_real_fee_at_any_date(self):
        self.assertAlmostEqual(C.exch_fee('Kalshi', 0.5, OLD, board=False), 0.0175)
        self.assertEqual(C.exch_fee('Novig', 0.5, '2026-11-20T00:00:00Z', board=False), 0.0)   # Novig fee only from 12/1
        self.assertAlmostEqual(VS.cost(dict(venue='Polymarket', ask=0.5, ts=NEW)), 0.5 + 0.0695 * 0.25 * 0.3)
        self.assertAlmostEqual(VS.cost(dict(venue='Novig', ask=0.5, ts=NEW)), 0.5075)

    def test_costs(self):
        self.assertAlmostEqual(B.cost(dict(venue='Kalshi', ask=0.6, ts=NEW)), 0.6 + 0.07 * 0.24)
        self.assertAlmostEqual(SL.cost(dict(venue='Kalshi', ask=0.45, ts=NEW)), 0.45 + 0.07 * 0.45 * 0.55)

    def test_no_hand_rolled_kalshi_round_up_left(self):
        pat = re.compile(r'ceil\([^)]*0\.07|ceil\(KFEE')
        for f in glob.glob(os.path.join(ROOT, 'sharp', '**', '*.py'), recursive=True):
            if f.endswith('constants.py'): continue
            self.assertIsNone(pat.search(open(f).read()), f)

    def test_rerank_rates(self):
        s = open(os.path.join(ROOT, 'sharp', 'research', 'weekly_rerank.py')).read()
        self.assertIn('0.0695 * contracts(p)', s); self.assertNotIn('0.11 * contracts', s); self.assertIn('0.02 * max(units', s)


if __name__ == '__main__':
    unittest.main()


class SharpATiers1208(unittest.TestCase):
    """12/8 (Sean): per-sport sharp A tier; soccer live, NFL/CFB/NBA/NHL (and CBB, pending Sean) paper; flag-only re-promotion."""
    F = '2026-12-10T00:00:00Z'

    def test_tiers(self):
        self.assertEqual(B.size_units('sharp A', sport='soccer', flagged=self.F, start=self.F), 0.25)
        for sp in ('nfl', 'cfb', 'nba', 'nhl', 'cbb', 'mlb'):
            self.assertEqual(B.size_units('sharp A', sport=sp, flagged=self.F, start=self.F), 0.0, sp)
        self.assertEqual(B.size_units('sharp B', sport='nba', flagged=self.F, start=self.F), B.NBA_SHARP_B_SIZE)   # other categories untouched
        self.assertEqual(B.size_units('sharp B', sport='soccer', flagged=self.F, start=self.F), 0.25)

    def test_live_switch_is_config_only(self):
        old = dict(B.SHARP_A_TIER)
        try:
            B.SHARP_A_TIER['cbb'] = 'live'
            self.assertEqual(B.size_units('sharp A', sport='cbb', flagged=self.F, start=self.F), 0.25)
            self.assertEqual(B.size_units('sharp A', sport='cbb', flagged=self.F, start='2026-12-01T00:00:00Z'), 0.0)   # earlier games keep their call
        finally:
            B.SHARP_A_TIER.clear(); B.SHARP_A_TIER.update(old)

    def test_promote_check_flags_only(self):
        """12/9: the flag is ROI at our fill prices (bootstrap interval, plateau check); CLV is a diagnostic and never decides."""
        def row(i, won, clv, ev=None): return dict(cat='sharp A', sport='nhl', size=0.0, won=won, price=0.5, clv=clv, event_id=ev or f'e{i}', start=f'2026-12-{1 + i // 10:02d}T{i % 10:02d}:00:00Z')
        good = [row(i, 1 if i % 3 else 0, 0.5 + (i % 4) / 10) for i in range(30)]
        r = {c['sport']: c for c in B.sharp_a_promote_check(good)['checks']}
        self.assertTrue(r['nhl']['flag']); self.assertEqual(r['nhl']['n'], 30); self.assertIsNotNone(r['nhl']['clv_t']); self.assertGreater(r['nhl']['roi_ci90'][0], 0)
        self.assertEqual(B.sharp_a_tier('nhl'), 'paper')                                  # flag never promotes
        neg_clv = [row(i, 1 if i % 3 else 0, -0.5 - (i % 4) / 10) for i in range(30)]     # winning at our prices with negative CLV: still flagged
        self.assertTrue({c['sport']: c for c in B.sharp_a_promote_check(neg_clv)['checks']}['nhl']['flag'])
        pos_clv_losing = [row(i, 0 if i % 3 else 1, 2.0) for i in range(30)]              # great CLV, losing at our prices: never flagged
        c = {c['sport']: c for c in B.sharp_a_promote_check(pos_clv_losing)['checks']}['nhl']
        self.assertFalse(c['flag']); self.assertEqual(c['clv_role'], 'diagnostic only')
        fading = [row(i, 1 if i < 26 else 0, 1.0) for i in range(39)]                     # won early, lost the latest third: plateau check blocks the flag
        c = {c['sport']: c for c in B.sharp_a_promote_check(fading)['checks']}['nhl']
        self.assertGreater(c['roi'], 0); self.assertFalse(c['plateau']); self.assertFalse(c['flag'])
        self.assertFalse({c['sport']: c for c in B.sharp_a_promote_check(good[:29])['checks']}['nhl']['flag'])   # needs 30
        self.assertNotIn('soccer', {c['sport'] for c in B.sharp_a_promote_check(good)['checks']})             # live sports not checked

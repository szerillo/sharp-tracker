"""12/9 edge hunt and signal review (sharp/research/edge_hunt.py, edge_hunt_seasons.py, signal_review.py). Small synthetic inputs; no network.
Run: python3 -m unittest tests.test_edge_hunt"""
import gzip, json, os, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp.research import edge_hunt as E
from sharp.research import edge_hunt_seasons as ES
from sharp.research import signal_review as SR


def close(ev, venue, market, side, implied, p, outcome, push=0, line=None, participant=None, p1h=None):
    return dict(event_id=ev, venue=venue, market=market, side=side, line=line, participant=participant, close_implied=implied, p_close=p, p_1h=p1h, outcome=outcome, push=push, void=0,
                close_flags=None, close_age_min=5.0, close_ts='2026-11-10T00:50:00Z', et_date='2026-11-09')


class Hunt(unittest.TestCase):
    def load(self, rows):
        d = tempfile.mkdtemp(); p = os.path.join(d, 'c.jsonl.gz')
        with gzip.open(p, 'wt') as f:
            for r in rows: f.write(json.dumps(r) + '\n')
        return E.load(p, {'1': 'nfl', '2': 'nba'})

    def test_three_way_market_is_never_matched_to_pinnacles_two_way(self):
        rows = [close('1', 'Pinnacle', '1q_ml', 'home', 0.52, 0.50, 1), close('1', 'Kalshi', '1q_ml', 'home', 0.40, 0.40, 1), close('1', 'Kalshi', '1q_ml', 'draw', 0.15, 0.15, 0),
                close('1', 'DK', '1q_ml', 'home', 0.47, 0.45, 1)]
        B = [b for b in self.load(rows) if b['hunt'] == 'H1 close']
        self.assertEqual({b['group'] for b in B}, {'FD / DK / Caesars'})                 # the Kalshi 3-way price is dropped, the DK 2-way price is kept

    def test_gap_fees_best_price_and_push(self):
        rows = [close('2', 'Pinnacle', 'total', 'under', 0.52, 0.50, 1, line=220.5), close('2', 'DK', 'total', 'under', 0.47, 0.5, 1, line=220.5), close('2', 'FD', 'total', 'under', 0.46, 0.5, 1, line=220.5),
                close('2', 'Kalshi', 'total', 'under', 0.46, 0.46, 1, line=220.5), close('2', 'BetMGM', 'total', 'under', 0.30, 0.3, 1, line=220.5),
                close('2', 'Pinnacle', 'spread', 'home', 0.52, 0.50, None, push=1, line=-3.0, participant='BOS'), close('2', 'DK', 'spread', 'home', 0.48, 0.5, None, push=1, line=-3.0, participant='BOS')]
        B = {(b['fam'], b['group']): b for b in self.load(rows) if b['hunt'] == 'H1 close'}
        b = B[('full game: total', 'FD / DK / Caesars')]; self.assertEqual((b['venue'], round(b['gap'], 1), b['side']), ('FD', 4.0, 'under'))     # best of his books
        k = B[('full game: total', 'Kalshi')]; self.assertAlmostEqual(k['cost'], 0.46 + 0.07 * 0.46 * 0.54, places=4)                             # fee in
        self.assertNotIn('BetMGM', {x['venue'] for x in B.values()})
        p = B[('full game: spread', 'FD / DK / Caesars')]; self.assertTrue(p['push']); self.assertEqual(p['ret'], 0.0)                              # a push is a bet with a 0 return

    def test_family_names(self):
        self.assertEqual([E.family(m) for m in ('prop_SOG', 'total', '1h_total', '1h_tt_home', 'tt_away', '1q_ml', '1p_spread')],
                         ['prop: SOG', 'full game: total', '1st half total', '1st half team total', 'team total', '1st quarter ml', '1st period spread'])


class Seasons(unittest.TestCase):
    def test_parse_and_t(self):
        self.assertEqual(ES.parse_rec('2453-2198 +7.9%'), (2453, 2198, 0.079))
        self.assertAlmostEqual(ES.tval(2453, 2198, 0.079), 5.27, places=1)              # the NBA threes backtest
        self.assertIsNone(ES.tval(10, 0, 0.9))

    def test_latest_season_is_the_test_and_bh_counts_every_cell(self):
        d = tempfile.mkdtemp()
        good = {'seasons': {'2023': '600-400 +14.0%', '2024': '590-410 +12.0%', '2025': '300-200 +14.0%'}}
        noise = {'seasons': {'2023': '500-500 -4.5%', '2024': '505-495 -3.5%', '2025': '250-250 -4.5%'}}
        fade = {'seasons': {'2023': '600-400 +14.0%', '2024': '590-410 +12.0%', '2025': '230-270 -12.0%'}}
        json.dump({'B good': good, 'B fade': fade, **{f'B noise {i}': noise for i in range(20)}}, open(os.path.join(d, 'props_x.json'), 'w'))
        oj, om = os.path.join(d, 'o.json'), os.path.join(d, 'o.md'); old = sys.argv
        try: sys.argv = ['x', d, oj, om]; ES.main()
        finally: sys.argv = old
        o = json.load(open(oj)); self.assertEqual(o['tests'], 22)
        self.assertEqual([c['name'] for c in o['survivors']], ['B good'])               # 'fade' wins on TRAIN and loses the held-out season
        self.assertEqual(o['survivors'][0]['test']['season'], '2025')


class Review(unittest.TestCase):
    def test_features_use_no_clv_and_split_is_by_time(self):
        r = dict(id='s:1', src='system', cat='system A', sport='nfl', venue='Novig', bet_type='1h_total', price=0.5, lead_h=2.0, start='2026-11-09T18:00:00Z', flagged='2026-11-09T16:00:00Z',
                 tags=['big money with', 'Kalshi move against', 'sharp flag also', 'no signal against'], move_at_flag=dict(pts=-2.5, dir='against', unit='pts'), depth=dict(novig_qty=250, pinnacle_limit=3000),
                 edge=1.5, clv=9.9, clv_nv=9.9, also=[1])
        f = SR.feats(r)
        self.assertFalse(any('clv' in k.lower() for k in f))
        self.assertEqual((f['market'], f['hours to start'], f['move before flag'], f['agreeing signals'], f['opposing signals'], f['system + sharp agree'], f['Novig depth'], f['day']),
                         ('1st half / period / quarter total', '1-3h', 'big against', '2+', '1', 'yes', '100-500', 'Mon'))
        self.assertEqual(SR.group(dict(src='curve')), 'system')


if __name__ == '__main__':
    unittest.main()

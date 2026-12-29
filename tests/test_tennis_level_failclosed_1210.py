"""12/10 (Sean): tennis is live only at a verified ATP/WTA main draw; unknown / unverifiable level = paper (fail closed).
Cases from the 12/10 board: Roca-Batalla (Pinnacle copy, no tournament, Kalshi Challenger series), a Pinnacle copy of a Next Gen match
under Kalshi's KXATPMATCH series (Basile vs Kouame), and a main-tour Kalshi series with no named tournament anywhere."""
import os, sys, unittest
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from sharp import lane_tiers as LT

AFTER = '2026-12-10T18:00:00Z'
EV = {
    'x:roca': dict(event_id='x:roca', start=AFTER, tour='ATP', tournament=None, source='pinnacle',
                   home_team={'displayName': 'Oriol Roca-Batalla'}, away_team={'displayName': 'Joao Vitor Goncalves Ceolin'}),
    'x:a-basile': dict(event_id='x:a-basile', start=AFTER, tour='ATP', tournament=None, source='pinnacle',
                       home_team={'displayName': 'Moise Kouame N/A'}, away_team={'displayName': 'Pierluigi Basile'}),
    '187758': dict(event_id='187758', start='2026-12-10T17:00:00Z', tour='atp', tournament='Next Gen ATP Finals', source='espn',
                   home_team={'displayName': 'Moise Kouame'}, away_team={'displayName': 'Pierluigi Basile'}),
    'x:nameless': dict(event_id='x:nameless', start=AFTER, tour='ATP', tournament=None, source='pinnacle',
                       home_team={'displayName': 'Some One'}, away_team={'displayName': 'Other Person'}),
    'x:named': dict(event_id='x:named', start=AFTER, tour='ATP', tournament='ATP Challenger La Paz - R16', source='pinnacle',
                    home_team={'displayName': 'Valerio Aboian'}, away_team={'displayName': 'Bruno Fernandez'}),
    '999': dict(event_id='999', start=AFTER, tour='atp', tournament='Australian Open', source='espn',
                home_team={'displayName': 'A Player'}, away_team={'displayName': 'B Player'}),
}
LV = dict(kalshi={'x:roca': 'Challenger', 'x:a-basile': 'ATP main', 'x:nameless': 'ATP main', 'x:named': 'ATP main', '999': 'ATP main'}, hist={})


def lvl(ev):
    return LT.row_level(dict(event_id=ev, start=AFTER, rule='tennis_fs_fav'), EV, LV)[0]


class TennisLevelFailClosed(unittest.TestCase):
    def test_challenger_series_is_paper(self):
        assert lvl('x:roca') == 'Challenger' and not LT.is_main_draw('Challenger')


    def test_next_gen_copy_under_atp_series_is_paper(self):
        assert lvl('x:a-basile') == 'Exhibition'


    def test_main_series_without_named_tournament_is_unknown(self):
        assert lvl('x:nameless') == 'Unknown' and not LT.is_main_draw('Unknown')


    def test_named_lower_level_beats_main_series(self):
        assert lvl('x:named') == 'Challenger'


    def test_verified_main_draw_is_live(self):
        b = LT.apply(dict(id='t:999', src='tennis', rule='tennis_fs_fav', sport='tennis', cat='paper P', event_id='999', start=AFTER), EV, LV)
        assert b['tour_level'] == 'ATP main' and b['lane_tier'] == 'live'


    def test_unknown_row_is_paper_on_apply(self):
        for ev in ('x:roca', 'x:a-basile', 'x:nameless', 'x:named', 'missing'):
            b = LT.apply(dict(id='t:' + ev, src='tennis', rule='tennis_fs_fav', sport='tennis', cat='tennis', event_id=ev, start=AFTER), EV, LV)
            assert b['lane_tier'] == 'paper' and b['cat'] == 'paper P', ev


    def test_other_tennis_lanes_gated_after_resume(self):
        b = LT.apply(dict(id='th:x', src='tennis', rule='tennis_hot_fav', sport='tennis', cat='tennis', event_id='x:roca', start=AFTER), EV, LV)
        assert b['lane_tier'] == 'paper' and b['cat'] == 'paper P'


if __name__ == '__main__':
    unittest.main()

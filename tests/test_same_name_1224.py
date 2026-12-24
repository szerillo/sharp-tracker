"""12/24 same-name grading bug (workspace research/process/GRADER_AND_LOGGER_1224.md). Real ESPN box scores, cut down to a few players
(tests/fixtures/same_name_1224.json): Sebastian Aho twice (Islanders at Carolina, 12/23/2023), Michael Carter / Michael Carter II (Jets at Dallas,
9/17/2023), Egor Chinakhov (Pittsburgh at Anaheim, 11/8/2026: our row said Yegor and was voided on a winner). Every grading path is driven
end to end, so these fail on the old name-only lookup."""
import datetime as dt, json, os, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import props_paper_lanes as PPL, props_paper_1217 as P17, props_threes_3h as P3
FX = json.load(open(os.path.join(ROOT, 'tests', 'fixtures', 'same_name_1224.json')))
PLAN = {'nba': ('basketball_nba', '', 'basketball/nba'), 'nhl': ('icehockey_nhl', '', 'hockey/nhl'), 'nfl': ('americanfootball_nfl', '', 'football/nfl')}


def load(p): return [json.loads(l) for l in open(p) if l.strip()]


def summary(date, home, away, players):
    """players: (id, name, team, category, {stat: value})"""
    T = []
    for ab in (away, home):
        cats = {}
        for i, n, t, c, st in players + ([] if any(p[2] == ab for p in players) else [('8' + ab, 'Zz Other', ab, 'statistics', {'minutes': 1})]):
            if t == ab: cats.setdefault(c, []).append((dict(id=i, displayName=n), st))
        T.append(dict(team=dict(abbreviation=ab), statistics=[dict(name=c, keys=list(L[0][1]), athletes=[dict(athlete=a, stats=[str(v) for v in st.values()]) for a, st in L]) for c, L in cats.items()]))
    return dict(header=dict(competitions=[dict(date=date, status=dict(type=dict(completed=True)), competitors=[dict(homeAway='home', team=dict(id='1', abbreviation=home)), dict(homeAway='away', team=dict(id='2', abbreviation=away))])]),
                boxscore=dict(players=T))


def getter(summ, rosters=None, calls=None):
    """rosters: {team id: [(id, name, position)]}; default = one harmless player a side; False = ESPN roster down"""
    def get(u):
        if calls is not None: calls.append(u)
        if 'summary' in u: return summ
        if '/roster' in u:
            if rosters is False: return None
            t = u.split('/teams/')[1].split('/')[0]
            return dict(athletes=[dict(id=i, displayName=n, position=dict(abbreviation=p)) for i, n, p in (rosters or {}).get(t, [('9' + t, 'Zz Filler', 'C')])])
        return None
    return get


def row(**k): return dict(dict(key='k1', lane='nhl_assists_gap', sport='nhl', espn='1', game='A @ B', start='2026-12-20T00:10:00Z', side='under', price=2.0, flagged='2026-12-19T23:30:00Z', nhl_ctx={}), **k)


def lanes(rows, get, start=None, now=None):
    """grade rows through props_paper_lanes.run, the way the job does"""
    with tempfile.TemporaryDirectory() as t:
        p = os.path.join(t, 'l.jsonl'); open(p, 'w').write(''.join(json.dumps(r) + '\n' for r in rows))
        PPL.run(None, get, 'x', PLAN, now or dt.datetime(2026, 12, 20, 12, tzinfo=dt.timezone.utc), None, path=p)
        return load(p)


class RealBoxes(unittest.TestCase):
    def fx(self, tag, **k):
        f = FX[tag]; st = f['summary']['header']['competitions'][0]['date'].replace('Z', ':00Z')
        return row(espn=f['espn'], start=st, **k), f['summary'], dt.datetime.fromisoformat(st.replace('Z', '+00:00')) + dt.timedelta(hours=12)

    def test_two_sebastian_ahos_are_not_blended(self):
        r, s, now = self.fx('aho', market='player_shots_on_goal', player='Sebastian Aho', line=1.5)
        x = lanes([r], getter(s), now=now)[0]             # CAR 1 shot (under wins), NYI 2 shots (under loses)
        self.assertIsNone(x.get('won')); self.assertTrue(x['grade_hold']); self.assertIn('2 players fit', x['grade_note'])
        for side, ab, won, act in (('home', 'CAR', 1, 1.0), ('away', 'NYI', 0, 2.0)):
            x = lanes([dict(r, tags=dict(homeaway=side))], getter(s), now=now)[0]
            self.assertEqual((x['won'], x['actual'], x['graded_as']['team']), (won, act, ab)); self.assertNotIn('grade_hold', x)

    def test_michael_carter_the_back_is_not_the_safety(self):
        r, s, now = self.fx('carter', market='player_rush_yds', player='Michael Carter', line=5.5); r['sport'] = 'nfl'
        ros = {'20': [('4240657', 'Michael Carter', 'RB'), ('4240456', 'Michael Carter II', 'S')], '6': [('7', 'Zz', 'QB')]}
        x = lanes([r], getter(s, ros), now=now)[0]
        self.assertEqual((x['won'], x['actual'], x['graded_as']['id']), (0, 8.0, '4240657'))      # old code: 0 yards off the safety's line, a false win
        x = lanes([dict(r, market='player_anytime_td', line=0.5, side='over')], getter(s, ros), now=now)[0]
        self.assertTrue(x['grade_hold']); self.assertIsNone(x.get('won'))                          # books list defenders in that market: a person decides
        x = lanes([dict(r, market='player_anytime_td', line=0.5, side='over', player='Michael Carter II')], getter(s, ros), now=now)[0]
        self.assertEqual(x['graded_as']['id'], '4240456')                                         # the row's own suffix settles it

    def test_yegor_egor_was_voided_on_a_winner_and_is_put_right_once(self):
        r, s, now = self.fx('chinakhov', market='player_shots_on_goal', player='Yegor Chinakhov', line=1.5, won='void', units=0.0); r['price'] = 2.44
        x = lanes([r], getter(s), now=now)[0]
        self.assertEqual((x['won'], x['actual'], x['units'], x['graded_as']['name']), (1, 1.0, 0.36, 'Egor Chinakhov'))


class Matching(unittest.TestCase):
    PTS = lambda s, v: {'minutes': 30, 'points': v, 'rebounds': 1, 'assists': 1}

    def nba(self, players, name, rosters=None, **k):
        L = [(i, n, t, 'statistics', self.PTS(v)) for i, n, t, v in players]
        r = row(sport='nba', lane='nba_points_under_gap', market='player_points', player=name, line=10.5, **k)
        return lanes([r], getter(summary('2026-12-20T00:00Z', 'HOM', 'AWY', L), rosters))[0]

    def test_spellings_of_one_player(self):
        for ours, espn in (('Jabari Smith Jr', 'Jabari Smith Jr.'), ('Jabari Smith', 'Jabari Smith Jr.'), ('R.J. Barrett', 'RJ Barrett'), ('A.J. Green', 'AJ Green'), ('Cameron Thomas', 'Cam Thomas'),
                           ('Nic Claxton', 'Nicolas Claxton'), ('Alexis Lafrenière', 'Alexis Lafreniere'), ('Nikola Đurišić', 'Nikola Djurisic'), ('Nikola Durisic', 'Nikola Đurišić'),
                           ('Bub Carrington', 'Carlton Carrington'), ('Marvin Harrison III', 'Marvin Harrison'), ("D’Angelo Russell", "D'Angelo Russell"), ('Shai Gilgeous Alexander', 'Shai Gilgeous-Alexander')):
            if (ours, espn) == ('Nikola Đurišić', 'Nikola Djurisic'): continue      # dj / d: two spellings we do not join; it holds, below
            x = self.nba([('1', espn, 'HOM', 8), ('2', 'Other Guy', 'AWY', 20)], ours)
            self.assertEqual((x.get('won'), x.get('actual')), (1, 8.0), (ours, espn, x.get('grade_note')))

    def test_similar_name_is_a_hold_without_the_team(self):
        for ours, espn in (('Jay Jones', 'Jaylen Jones'), ('C. Thomas', 'Cam Thomas'), ('Will Riley', 'Billy Riley'), ('Elias Pettersson', 'Elias N. Pettersson')):
            x = self.nba([('1', espn, 'HOM', 8)], ours); self.assertTrue(x['grade_hold'], ours); self.assertIsNone(x.get('won'))
        self.assertEqual(self.nba([('1', 'Cam Thomas', 'HOM', 8)], 'C. Thomas', tags=dict(homeaway='home'))['won'], 1)

    def test_the_two_petterssons(self):
        L = [('1', 'Elias Pettersson', 'HOM', 8), ('2', 'Elias N. Pettersson', 'HOM', 20)]
        self.assertEqual(self.nba(L, 'Elias Pettersson')['graded_as']['id'], '1'); self.assertEqual(self.nba(L, 'Elias N. Pettersson')['graded_as']['id'], '2')

    def test_final_with_an_empty_box_is_never_a_void(self):
        s = summary('2026-12-20T00:00Z', 'HOM', 'AWY', [('1', 'Other Guy', 'HOM', 'statistics', self.PTS(8))]); s['boxscore']['players'][0]['statistics'] = []
        ros = {'1': [('5', 'Joel Embiid', 'C')], '2': [('6', 'Zz', 'G')]}; r = row(sport='nba', market='player_points', player='Joel Embiid', line=10.5)
        x = lanes([r], getter(s, ros))[0]; self.assertIsNone(x.get('won')); self.assertIn('waiting', x['grade_note'])

    def test_old_void_survives_a_roster_outage(self):
        x = lanes([row(espn='401892679', start='2026-11-09T01:00:00Z', market='player_shots_on_goal', player='Yegor Chinakhov', line=1.5, won='void', units=0.0)], getter(FX['chinakhov']['summary'], False))[0]
        self.assertEqual(x['won'], 'void'); self.assertNotIn('grade_hold', x)

    def test_nobody_by_that_name_is_never_a_silent_void(self):
        x = self.nba([('1', 'Nikola Djurisic', 'HOM', 8)], 'Nikola Đurišić')
        self.assertIsNone(x.get('won')); self.assertTrue(x['grade_hold']); self.assertIn('no player by that name', x['grade_note'])

    def test_did_not_play_is_still_void_when_the_roster_has_him(self):
        x = self.nba([('1', 'Other Guy', 'HOM', 8)], 'Joel Embiid', {'1': [('5', 'Joel Embiid', 'C')], '2': [('6', 'Zz', 'G')]})
        self.assertEqual((x['won'], x['units']), ('void', 0.0)); self.assertIn('no line in the box', x['void_why'])

    def test_namesake_played_ours_sat(self):
        # only one Jalen Johnson has a line, the other is on the roster and sat: old code graded the wrong man
        ros = {'1': [('1', 'Jalen Johnson', 'F')], '2': [('2', 'Jalen Johnson', 'G')]}
        x = self.nba([('1', 'Jalen Johnson', 'HOM', 8)], 'Jalen Johnson', ros)
        self.assertTrue(x['grade_hold']); self.assertIsNone(x.get('won'))
        x = self.nba([('1', 'Jalen Johnson', 'HOM', 8)], 'Jalen Johnson', ros, tags=dict(homeaway='away'))
        self.assertEqual(x['won'], 'void')

    def test_row_team_disagrees_with_the_box(self):
        x = self.nba([('1', 'Jalen Green', 'HOM', 8)], 'Jalen Green', tags=dict(homeaway='away'))
        self.assertTrue(x['grade_hold']); self.assertIn('the row says AWY', x['grade_note'])

    def test_suffix_that_contradicts(self):
        x = self.nba([('1', 'Byron Murphy II', 'HOM', 8)], 'Byron Murphy Jr.')
        self.assertTrue(x['grade_hold'])

    def test_josh_allen_and_josh_hines_allen(self):
        L = [('1', 'Josh Allen', 'BUF', 'rushing', {'rushingYards': 30, 'rushingTouchdowns': 2}), ('2', 'Josh Hines-Allen', 'JAX', 'defensive', {'totalTackles': 3, 'defensiveTouchdowns': 0})]
        ros = {'1': [('1', 'Josh Allen', 'QB')], '2': [('2', 'Josh Hines-Allen', 'DE')]}
        r = row(sport='nfl', market='player_anytime_td', player='Josh Allen', line=0.5, side='over', price=46.0)
        x = lanes([r], getter(summary('2026-12-20T00:00Z', 'BUF', 'JAX', L), ros))[0]
        self.assertTrue(x['grade_hold']); self.assertIsNone(x.get('won'))
        x = lanes([dict(r, market='player_rush_yds', line=24.5)], getter(summary('2026-12-20T00:00Z', 'BUF', 'JAX', L), ros))[0]
        self.assertEqual((x['won'], x['actual']), (1, 30.0))                                      # an edge rusher has no rushing-yards prop
        # Jacksonville without Buffalo: the only Josh Allen there is the edge rusher, who did not score (the +4500 false wins)
        x = lanes([r], getter(summary('2026-12-20T00:00Z', 'TEN', 'JAX', L[1:]), {'1': [('8', 'Zz', 'QB')], '2': ros['2']}))[0]
        self.assertEqual((x['won'], x['graded_as']['id']), (0, '2'))

    def test_saves_belong_to_the_goalie(self):
        L = [('1', 'Matt Murray', 'HOM', 'goalies', {'saves': 25}), ('2', 'Matt Murray', 'AWY', 'forwards', {'shotsTotal': 3})]
        x = lanes([row(market='player_total_saves', player='Matt Murray', line=26.5)], getter(summary('2026-12-20T00:00Z', 'HOM', 'AWY', L)))[0]
        self.assertEqual((x['won'], x['actual']), (1, 25.0))

    def test_roster_down_waits_then_holds_and_never_grades(self):
        L = [('1', 'Jalen Green', 'HOM', 'statistics', self.PTS(8))]; r = row(sport='nba', market='player_points', player='Jalen Green', line=10.5)
        s = summary('2026-12-20T00:00Z', 'HOM', 'AWY', L)
        x = lanes([r], getter(s, False))[0]; self.assertIsNone(x.get('won')); self.assertNotIn('grade_hold', x); self.assertIn('waiting', x['grade_note'])
        x = lanes([x], getter(s, False), now=dt.datetime(2026, 12, 21, 12, tzinfo=dt.timezone.utc))[0]; self.assertIsNone(x.get('won')); self.assertTrue(x['grade_hold'])
        x = lanes([x], getter(s), now=dt.datetime(2026, 12, 21, 13, tzinfo=dt.timezone.utc))[0]; self.assertEqual(x['won'], 1); self.assertNotIn('grade_hold', x)

    def outage(self, slow, passes=1):
        """two finished games, rosters down; slow = each failed roster call takes 12 s, as props_live.get's retries do. -> rows, roster calls, log"""
        import contextlib, io
        from sharp import player_match as PM
        s = summary('2026-12-20T00:00Z', 'HOM', 'AWY', [('1', 'Jalen Green', 'HOM', 'statistics', self.PTS(8))]); calls = []; clock = [0.0]; out = io.StringIO()
        def get(u):
            if '/roster' in u:
                calls.append(u); clock[0] += 12 if slow else .2; return None
            return s
        R = [row(sport='nba', market='player_points', player='Jalen Green', line=10.5)]
        R += [dict(R[0], key='k2', espn='2'), dict(R[0], key='k3', espn='3')]
        with mock.patch.object(PM, 'time', mock.Mock(monotonic=lambda: clock[0])), contextlib.redirect_stdout(out):
            for i in range(passes): now = dt.datetime(2026, 12, 20, 12, i, tzinfo=dt.timezone.utc); R = lanes(R, get, now=now)
            # the same pass reaches the other graders with the same now (the 3-hour one through its own get): still no roster call
            with tempfile.TemporaryDirectory() as t, mock.patch.dict(os.environ, PROPS_3H_TEST='1'):
                p = os.path.join(t, 'a.jsonl'); open(p, 'w').write(json.dumps(dict(R[0], espn='9', market='player_threes', won=None)) + '\n')
                P3.run(None, get, 'x', now, None, path=p)
        return R, calls, out.getvalue()

    def test_roster_outage_is_asked_once_a_pass(self):
        R, calls, log = self.outage(True)
        self.assertEqual(len(calls), 1); self.assertEqual(log.count('no more rosters asked for in this pass'), 1)
        for x in R: self.assertIsNone(x.get('won')); self.assertNotIn('grade_hold', x); self.assertIn('waiting', x['grade_note'])
        self.assertIn('not readable', R[0]['grade_note']); self.assertIn('failed earlier in this pass', R[1]['grade_note'])
        self.assertEqual(len(self.outage(True, passes=2)[1]), 2)                                  # the next pass asks again, once

    def test_another_games_outage_never_holds_an_old_row(self):
        # game 1's roster fails slowly; game 2 is 50 hours old: it was never asked for, so it waits, and grades when ESPN is back
        from sharp import player_match as PM
        s = summary('2026-12-20T00:00Z', 'HOM', 'AWY', [('1', 'Jalen Green', 'HOM', 'statistics', self.PTS(8))]); clock = [0.0]; now = dt.datetime(2026, 12, 22, 2, 10, tzinfo=dt.timezone.utc)
        def down(u):
            if '/roster' not in u: return s
            clock[0] += 12
        R = [row(sport='nba', market='player_points', player='Jalen Green', line=10.5)]; R.append(dict(R[0], key='k2', espn='2'))
        with mock.patch.object(PM, 'time', mock.Mock(monotonic=lambda: clock[0])): R = lanes(R, down, now=now)
        self.assertTrue(R[0]['grade_hold']); self.assertNotIn('grade_hold', R[1]); self.assertIsNone(R[1].get('won'))
        self.assertEqual(lanes(R, getter(s), now=now + dt.timedelta(minutes=4))[1]['won'], 1)

    def test_one_team_without_a_roster_does_not_stop_the_pass(self):
        R, calls, log = self.outage(False)
        self.assertEqual(len(calls), 4); self.assertNotIn('no more rosters', log)                 # a quick 404: each game asks for itself (3 here, 1 in the 3-hour grader)

    def test_hand_settlement(self):
        from sharp import player_match as PM
        r, s = row(espn='401559748', start='2023-12-24T00:30:00Z', market='player_shots_on_goal', player='Sebastian Aho', line=1.5, grade_hold=True, grade_note='x'), FX['aho']['summary']
        late = dt.datetime(2024, 2, 1, tzinfo=dt.timezone.utc); calls = []
        x = lanes([r], getter(s, calls=calls), now=late)[0]; self.assertTrue(x['grade_hold']); self.assertEqual(calls, [])      # old holds cost nothing per pass
        with mock.patch.object(PM, 'fixes', return_value={'k1': '4272688'}):
            x = lanes([r], getter(s), now=late)[0]
        self.assertEqual((x['won'], x['actual'], x['graded_as']['team']), (0, 2.0, 'NYI'))


class OtherPaths(unittest.TestCase):
    """the same hold through the other three live graders"""
    L = [('1', 'Jalen Johnson', 'HOM', 'statistics', {'points': 8, 'threePointFieldGoalsMade-threePointFieldGoalsAttempted': '1-4'}), ('2', 'Jalen Johnson', 'AWY', 'statistics', {'points': 20, 'threePointFieldGoalsMade-threePointFieldGoalsAttempted': '4-9'})]
    S = summary('2026-12-20T00:00Z', 'HOM', 'AWY', L); NOW = dt.datetime(2026, 12, 20, 12, tzinfo=dt.timezone.utc)
    R = row(sport='nba', market='player_threes', player='Jalen Johnson', line=1.5)

    def check(self, x):
        self.assertIsNone(x.get('won')); self.assertTrue(x['grade_hold'])

    def test_1217(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'a.jsonl'); open(p, 'w').write(json.dumps(dict(self.R, lane='nba_threes_under_late')) + '\n')
            P17.run(None, getter(self.S), 'x', self.NOW, None, path=p, tags_path=os.path.join(t, 'b'), live_path=os.path.join(t, 'c'))
            self.check(load(p)[0])

    def test_3h(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'a.jsonl'); open(p, 'w').write(json.dumps(self.R) + '\n')
            with mock.patch.dict(os.environ, PROPS_3H_TEST='1'): P3.run(None, getter(self.S), 'x', self.NOW, None, path=p)
            self.check(load(p)[0])

    def test_props_live(self):
        from sharp import props_live as PL, props_precheck, props_recheck
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, 'a.jsonl'); open(p, 'w').write(json.dumps(dict(self.R, side='under')) + '\n')
            nop = lambda *a, **k: (0, {})
            with mock.patch.multiple(PL, PAPER=p, OUT=os.path.join(t, 'o.json'), KEY=None, NOW=self.NOW, get=getter(self.S)), mock.patch.object(PPL, 'run', nop), \
                    mock.patch.object(P17, 'run', nop), mock.patch.object(P3, 'run', nop), mock.patch.object(props_precheck, 'run', nop), mock.patch.object(props_recheck, 'flush', nop):
                PL.main()
            self.check(load(p)[0])

    def test_tracker_fills_settle_nothing_on_twins(self):
        from sharp import results_espn as RE, settle as S
        P = RE.parse_players('nba', self.S['boxscore']); self.assertNotIn('jalen johnson', P); self.assertEqual(P['_ambiguous'], ['jalen johnson'])
        P = RE.parse_players('nhl', FX['aho']['summary']['boxscore']); self.assertEqual(P['_ambiguous'], ['sebastian aho']); self.assertEqual(P['mathew barzal']['SOG'], 3)
        self.assertEqual(S.outcome('prop_SOG', 1.5, 'under', 'sebastian aho', dict(status='final', home_score=1, away_score=2, players=P)), 'void')

    def test_archive_and_research_lookup(self):
        from loggers.box_scores import parse
        from sharp.props_test import by_name
        P = parse(FX['aho']['summary']); self.assertIn('Sebastian Aho (CAR)', P); self.assertEqual(P['Sebastian Aho (NYI)']['defenses.shotsTotal'], '2')
        self.assertFalse([k for k in by_name(P) if k.startswith('sebastianaho')]); self.assertIn('mathewbarzal', by_name(P))
        self.assertNotIn('michaelcarter', by_name(parse(FX['carter']['summary'])))

    def test_watchdog_says_it(self):
        from sharp import props_watchdog as W
        r = W.evaluate(self.NOW, None, [], None, W.held([dict(self.R, grade_hold=True), dict(self.R, won=1, grade_hold=True)]))
        self.assertEqual(r['status'], 'warn'); self.assertIn('R5 hand grade: 1 prop rows', r['reasons'][0])


if __name__ == '__main__':
    unittest.main()

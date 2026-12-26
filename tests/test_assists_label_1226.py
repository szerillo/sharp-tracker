"""12/26 (Sean 12/24): NHL assists read "tracking, not bet" on the board, in the Detailed view and in the bet log, and never reach ACT NOW.
Split from tests/test_props_tool_1225.py so the label can ship alone. No network. Run: python3 -m unittest tests.test_assists_label_1226"""
import datetime as dt, json, os, shutil, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)


NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)
TRACK_JS = r"""
const AN = require(process.argv[2]); const I = JSON.parse(require('fs').readFileSync(0, 'utf8')); I.now = Date.parse(I.now); I.skipped = new Set();
const M = AN.build(I); const C = AN.context(I.PL, null, true);
const v = {}; for (const r of I.BL.rows) v[r.id] = AN.verdict(r, C, I.now).verdict;
const nb = {}; for (const o of Object.values(M.notbet)) for (const g of Object.values(o)) for (const x of g.rows) nb[x.id] = x.reason;
const why = {}; for (const r of I.BL.rows) why[r.id] = AN.verdict(r, C, I.now).why;
console.log(JSON.stringify({act: Object.values(M.act).flat().map(x => x.id), nb, v, why, words: AN.laneWords('nhl_assists_gap', null)}));
"""


@unittest.skipUnless(NODE, 'node not installed')
class TrackingNotBet(unittest.TestCase):
    """Sean 12/24: NHL assists stay visible on the board with the filters in place, labelled 'tracking, not bet', and never reach ACT NOW."""
    def test_assists_row_is_shown_labelled_and_never_in_act_now(self):
        lanes = dict(live=['nhl_assists_gap', 'nhl_saves_under_gap'], reset_from='2026-12-10T05:00:00Z')
        def prop(key, lane, market, **k):
            r = dict(id='pr:' + key, src='props', cat='lean C', rule=lane, lane=lane, sport='nhl', event_id='e1', game='Toronto Maple Leafs @ Detroit Red Wings',
                     start='2026-12-21T00:00:00Z', market=market, side='over', line=0.5, venue='FD', price=0.4, won=None, size=0.25, tags=[], board_status='bet',
                     board_why='', ctx={}); r.update(k); return r
        ka, ks, kx = 'pl:a|player_assists|A Skater|0.5', 'b|player_total_saves|B Goalie|25.5', 'pl:c|player_assists|C Skater|0.5'
        kn, kn2 = 'pl:n|player_assists|New Skater|0.5', 'n2|player_total_saves|New Goalie|24.5'      # flagged seconds ago: on props_live, not in the bet log yet
        rows = [prop(ka, 'nhl_assists_gap', 'prop_assists', board_status='paper', board_why='tracking, not bet (Sean 12/24)'),      # the bet log's call from Dec 26
                prop(ks, 'nhl_saves_under_gap', 'prop_total_saves', side='under', line=25.5),
                prop(kx, 'some_new_lane', 'prop_assists')]                       # a renamed lane cannot bring assists back as a bet
        pl = dict(lanes=dict(lanes, live=lanes['live'] + ['some_new_lane']),
                  rows=[dict(key=k, lane=(r or {}).get('lane'), live=True, tier='live', sport='nhl', start=(r or {}).get('start'), game=(r or {}).get('game'), player='P',
                             line=(r or {}).get('line'), side=(r or {}).get('side'),
                             market=k.split('|')[1], book='FD', price=2.5, size_u=0.25,
                             recheck=dict(t='2026-12-20T23:00:00Z', at='1:00', kind='recheck', state='pass', ok=True, ev=3.1), recheck_text='Edge rechecked 1:00: still 3.1%')
                        for k, r in ((ka, rows[0]), (ks, rows[1]), (kx, rows[2]), (kn, None), (kn2, None))])
        pl['rows'][2]['recheck'] = dict(t='2026-12-20T22:58:00Z', at='5:58', kind='recheck', state='gone', ok=False, ev=0.4)      # edge gone on one assists row
        for x in pl['rows'][3:]: x.update(lane='nhl_assists_gap' if x['key'] == kn else 'nhl_saves_under_gap', start='2026-12-21T00:00:00Z', game='A @ B',
                                          line=0.5 if x['key'] == kn else 24.5, side='over' if x['key'] == kn else 'under')
        js = os.path.join(tempfile.mkdtemp(), 'run.js'); self.addCleanup(shutil.rmtree, os.path.dirname(js), True)
        with open(js, 'w') as f: f.write(TRACK_JS)
        inp = json.dumps(dict(BL=dict(rows=rows, placed=dict(rows=[])), PL=pl, CV=None, PC=None, EX=[], now='2026-12-20T23:00:00Z'))
        import subprocess
        p = subprocess.run([NODE, js, os.path.join(ROOT, 'portal', 'act_now.js')], input=inp, capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr); o = json.loads(p.stdout)
        self.assertEqual(sorted(o['act']), sorted(['pr:' + ks, 'pr:' + kn2]), o)     # saves rows are still bets; no assists row is
        self.assertEqual((o['v']['pr:' + ka], o['v']['pr:' + kx], o['v']['pr:' + ks]), ('WATCHING', 'WATCHING', 'BET'))
        for k in (ka, kx, kn):
            self.assertIn('pr:' + k, o['nb']); self.assertTrue(o['nb']['pr:' + k].startswith('tracking, not bet'), o['nb'])      # still on the board, labelled
        self.assertIn('every filter passed', o['nb']['pr:' + ka]); self.assertIn('every filter passed', o['nb']['pr:' + kn])
        self.assertEqual(o['nb']['pr:' + kx], 'tracking, not bet; edge gone (recheck 5:58)')      # review r1: the label never hides a failed filter
        self.assertIn('tracking, not bet', o['words'])

    def test_detailed_view_asks_the_same_rule(self):
        # review r3: index.html plRow had its own 'any NHL row is a bet' test and showed assists as BET 0.25u, tier C
        with open(os.path.join(ROOT, 'index.html')) as f: page = f.read()
        self.assertIn("status: plTrack(r) ? ['gone', 'tracking, not bet']", page); self.assertIn("size: plLive(r) && !plTrack(r) ?", page)
        self.assertIn('ActNow.watchOnly({lane: r.lane, market: r.market, sport: r.sport, key: r.key})', page)
        self.assertIn('portal/act_now.js?v=1225', page)                      # new version tag, so browsers fetch the new file
        js = ("const AN = require(process.argv[1]); const f = r => AN.watchOnly({lane: r.lane, market: r.market, sport: r.sport, key: r.key});"
              "console.log(JSON.stringify([f({lane:'nhl_assists_gap',market:'player_assists',sport:'nhl',key:'pl:a|player_assists|X|0.5'}),"
              "f({market:'player_total_saves',sport:'nhl',key:'b|player_total_saves|G|25.5'}), f({lane:'nba_ast_under_b2b',market:'player_assists',sport:'nba',key:'p17:x|player_assists|Y|under'}),"
              "f({market:'player_threes',sport:'nba',key:'c|player_threes|Z|1.5'})]))")
        import subprocess
        p = subprocess.run([NODE, '-e', js, os.path.join(ROOT, 'portal', 'act_now.js')], capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(p.stdout), [True, False, False, False], p.stderr)


class BetLogTrackOnly(unittest.TestCase):
    """review r3: the bet log's own call. NHL assists rows starting from Dec 26 are 'paper' with 'tracking, not bet'; older rows and held bets keep theirs."""
    def setUp(self):
        from sharp import bet_log as B
        self.B = B; self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True)
        self.saved = (B.OUT, B.SD, B.NOW); B.OUT = os.path.join(self.d, 'bet_log.json'); B.SD = self.d
        B.NOW = dt.datetime(2026, 12, 26, 20, 0, tzinfo=dt.timezone.utc)
        self.addCleanup(lambda: setattr(B, 'OUT', self.saved[0]) or setattr(B, 'SD', self.saved[1]) or setattr(B, 'NOW', self.saved[2]))

    def row(self, **k):
        r = dict(id='pr:pl:a|player_assists|A Skater|0.5', src='props', cat='lean C', rule='nhl_assists_gap', lane='nhl_assists_gap', sport='nhl',
                 market='prop_assists', side='over', size=0.25, start='2026-12-27T00:00:00Z', tags=[]); r.update(k); return r

    def test_new_assists_rows_are_tracking_not_bet(self):
        rows = [self.row(), self.row(id='pr:b|player_total_saves|G|25.5', rule='nhl_saves_under_gap', lane='nhl_saves_under_gap', market='prop_total_saves'),
                self.row(id='pr:pl:c|player_assists|C|0.5', rule='renamed_lane', lane='renamed_lane'),
                self.row(id='pr:p17:nba_ast_under_b2b:x|player_assists|N|under', rule='nba_ast_under_b2b', lane='nba_ast_under_b2b', sport='nba', cat='paper P'),
                self.row(id='pr:pl:old|player_assists|O|0.5', start='2026-12-26T00:00:00Z')]            # Dec 25 evening ET: before the rule
        self.B.board_status(rows); got = [(r['board_status'], r['board_why']) for r in rows]
        self.assertEqual(got[0], ('paper', 'tracking, not bet (Sean 12/24)')); self.assertEqual(got[2], got[0])
        self.assertEqual(got[1][0], 'bet'); self.assertEqual(got[3], ('paper', 'paper or watch only: not a bet'))
        self.assertEqual(got[4][0], 'bet')                                    # started before Dec 26 ET: keeps its old call (frozen from the last build)

    def test_started_old_row_keeps_bet_and_a_held_fill_stays_bet(self):
        old = self.row(id='pr:pl:old|player_assists|O|0.5', start='2026-12-24T00:00:00Z')
        with open(self.B.OUT, 'w') as f: json.dump(dict(rows=[dict(id=old['id'], board_status='bet', board_why='')]), f)
        held = self.row(id='pr:pl:h|player_assists|H|0.5')
        orig = self.B.placed_positions; self.B.placed_positions = lambda: {held['id']: dict(venue='Novig', price=0.4, size=0.25, placed='2026-12-26', id='f1')}
        try: self.B.board_status([old, held])
        finally: self.B.placed_positions = orig
        self.assertEqual(old['board_status'], 'bet'); self.assertEqual(held['board_status'], 'bet'); self.assertIn('we hold this', held['board_why'])


if __name__ == '__main__':
    unittest.main()

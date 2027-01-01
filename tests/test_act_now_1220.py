"""12/20 (Sean): board action view (portal/act_now.js). Runs the page's own JS in node (skipped when node is missing). Checks the rec_filter
port (verdicts / hard flags), that only real-money rows reach ACT NOW, and that every other open row lands under NOT BETTING with a reason.
Run: python3 -m unittest tests.test_act_now_1220"""
import json, os, shutil, subprocess, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)
NOW = '2026-12-20T18:00:00Z'
LANES = dict(live=['nba_under_good_home_over', 'sharp A soccer', 'nba_threes_under_dog_b2b', 'vrest8_1h'], reset_from='2026-12-10T05:00:00Z')


def sysrow(i, **k):
    r = dict(id=f's:{i}', src='system', cat='system A', rule='nba_under_good_home_over', sport='nba', event_id=f'e{i}', game='SA @ NO',
             start='2026-12-21T00:00:00Z', market='total', side='under', line=225.5, venue='Novig', price=0.5025, won=None, size=0.25,
             tags=['no signal against'], board_status='bet', board_why='', ctx={})
    r.update(k); return r


ROWS = [
    sysrow(1),                                                                         # clean -> ACT NOW
    sysrow(2, tags=['Kalshi move against']),                                           # hard -> blocked
    sysrow(3, corr_opp=['s:abc']),                                                     # system on the other side -> blocked
    sysrow(4, holding=dict(venue='Novig', price=0.5, size=0.25)),                      # placed -> held
    sysrow(5, start='2026-12-20T17:00:00Z'),                                           # started -> gone
    sysrow(6, rule='nhl_bounce', cat='system B'),                                      # lane not live -> paper
    sysrow(7, board_status='dropped', board_why='Kalshi moved the other way'),         # board's own call -> blocked
    sysrow(8, opp=dict(n=2, usd=3233), tags=['bet back against']),                     # soft only -> ACT NOW with against-line
    sysrow(9, src='watch', cat='watch', rule='Kalshi move', size=0, board_status='paper'),
    sysrow(10, src='sharp', cat='sharp A', rule='a top-50 account', sport='soccer', bet='Will Crystal Palace FC win on 2026-12-20: Yes', lane_tier=None),
]
PL = dict(lanes=LANES, rows=[
    dict(key='p17:nba_threes_under_dog_b2b:x|player_threes|A Player|under', lane='nba_threes_under_dog_b2b', live=True, tier='live', sport='nba',
         start='2026-12-20T19:00:00Z', game='Utah Jazz @ Cleveland Cavaliers', player='A Player', line=2.5, side='under', market='player_threes', book='DK', price=2.15, size_u=0.5,
         recheck=dict(t='2026-12-20T18:00:00Z', at='1:00', kind='recheck', state='pass', ok=True, ev=3.1), recheck_text='Edge rechecked 1:00: still 3.1%'),   # 12/23 edge recheck
    dict(key='p17:nba_threes_under_dog_b2b:x|player_threes|B Player|under', lane='nba_threes_under_dog_b2b', live=False, scratched=True, scratch_why='Kalshi moved against',
         sport='nba', start='2026-12-20T19:00:00Z', game='Utah Jazz @ Cleveland Cavaliers', player='B Player', line=1.5, side='under', market='player_threes', book='DK', price=2.0),
])
EX = [dict(id=1, expert='expert_1', result='pending', status='published', play='Jazz +7.5', odds=-110, units=1, league_name='nba',
           starts_at='2026-12-21T00:00:00Z', created_at='2026-12-20T17:50:00.000Z', first_seen='2026-12-20T17:50:00+00:00', game=dict(teams=['Jazz', 'Cavaliers'])),
      dict(id=2, expert='expert_2', result='pending', status='published', play='Over 8.5 K', odds=120, units=1, league_name='mlb',
           starts_at='2026-12-21T00:00:00Z', created_at='2026-12-20T09:00:00.000Z', first_seen='2026-12-20T17:55:00+00:00', game=dict(teams=['A', 'B'])),
      dict(id=3, expert='expert_3', result='pending', status='published', play='x', odds=-110, starts_at='2026-12-21T00:00:00Z', first_seen='2026-12-20T17:55:00+00:00')]

JS = r"""
globalThis.TRACKER_PRIVATE = process.env.AN_PUBLIC ? undefined : {experts: {expert_1: 'Expert One', expert_2: 'Expert Two'}};
const AN = require(process.argv[2]); const I = JSON.parse(require('fs').readFileSync(0, 'utf8'));
I.now = Date.parse(I.now); I.skipped = new Set(I.skipped || []);
const M = AN.build(I); const C = AN.context(I.PL, null, true);
const v = {}; for (const r of I.BL.rows) v[r.id] = AN.verdict(r, C, I.now);
const nb = {}; for (const [f, o] of Object.entries(M.notbet)) for (const g of Object.values(o)) for (const x of g.rows) nb[x.id] = x.reason;
console.log(JSON.stringify({act: Object.fromEntries(Object.entries(M.act).map(([k, L]) => [k, L.map(x => ({id: x.id, cap: x.cap, soft: x.soft}))])),
  held: M.held.map(x => x.id), skipped: M.skipped.map(x => x.id), notbet: nb, v, n: M.n, cap: AN.expertCap(-110), pcap: AN.propCap(2.15, 'DK', 'nhl')}));
"""


@unittest.skipUnless(NODE, 'node not installed')
class ActNow(unittest.TestCase):
    def run_js(self, skipped=()):
        js = os.path.join(ROOT, 'tests', '_act_now_runner.js')
        with open(js, 'w') as f: f.write(JS)
        try:
            inp = json.dumps(dict(BL=dict(rows=ROWS, placed=dict(rows=[])), PL=PL, CV=None, PC=None, EX=EX, now=NOW, skipped=list(skipped)))
            p = subprocess.run([NODE, js, os.path.join(ROOT, 'portal', 'act_now.js')], input=inp, capture_output=True, text=True, timeout=60)
            self.assertEqual(p.returncode, 0, p.stderr)
            return json.loads(p.stdout)
        finally:
            os.remove(js)

    def test_only_real_money_rows_reach_act_now(self):
        o = self.run_js()
        self.assertEqual([x['id'] for x in o['act']['systems']], ['s:1', 's:8'])
        self.assertEqual([x['id'] for x in o['act']['sharp']], ['s:10'])
        self.assertEqual([x['id'] for x in o['act']['props']], ['pr:p17:nba_threes_under_dog_b2b:x|player_threes|A Player|under'])
        self.assertEqual([x['id'] for x in o['act']['experts']], ['x:1'])        # fresh; the second is 9 h old; the third is not tailed
        self.assertEqual(o['held'], ['s:4'])

    def test_every_other_open_row_has_a_reason(self):
        o = self.run_js()
        nb = o['notbet']
        self.assertIn('Kalshi moved the other way', nb['s:2'])
        self.assertIn('system or lean', nb['s:3'])
        self.assertIn('paper', nb['s:6'])
        self.assertIn('dropped by the board', nb['s:7'])
        self.assertIn('market watch', nb['s:9'])
        self.assertIn('scratched', nb['pr:p17:nba_threes_under_dog_b2b:x|player_threes|B Player|under'])
        self.assertIn('expert job', nb['x:2'])
        self.assertNotIn('s:5', nb); self.assertNotIn('s:5', o['held'])           # started: gone from the board
        self.assertEqual(o['v']['s:5']['verdict'], 'STARTED')

    def test_verdicts_match_rec_filter_rule(self):
        v = self.run_js()['v']
        self.assertEqual(v['s:1']['verdict'], 'BET'); self.assertEqual(v['s:2']['verdict'], 'BLOCKED'); self.assertEqual(v['s:4']['verdict'], 'HELD')
        self.assertEqual(v['s:6']['verdict'], 'PAPER'); self.assertEqual(v['s:7']['verdict'], 'BLOCKED'); self.assertEqual(v['s:8']['verdict'], 'BET')
        self.assertEqual(v['s:8']['soft'], ['2 sharp accounts on the other side ($3,233)', 'the line was bet back the other way'])

    def test_caps_follow_fill_rules(self):
        o = self.run_js()
        self.assertAlmostEqual(o['cap'], round(110 / 210 * 1.06, 4))                 # expert: 6% worse than his price (tail_rule.py)
        self.assertAlmostEqual(o['pcap'], int(round(1 / 2.15, 4) * 1.06 * 1e4) / 1e4)      # prop: book + 3 cents, 6% worse at most (Sean, Jan 1)
        self.assertEqual(o['act']['systems'][0]['cap'], 0.5325)                      # 12/29 (Sean): game rows: bet to = the flag price + 3 points (was the flag price itself)

    def test_placed_bet_hides_only_its_own_row(self):
        js = os.path.join(ROOT, 'tests', '_act_now_runner.js')
        with open(js, 'w') as f: f.write(JS)
        try:
            placed = [dict(match='other-id', event_id='e1', market='total', side='under', line=225.5, start='2026-12-21T00:00:00Z'),
                      dict(event_id='e8', market='total', side='under', line=225.5, start='2026-12-21T00:00:00Z')]   # no id: game|market|side|line
            inp = json.dumps(dict(BL=dict(rows=ROWS, placed=dict(rows=placed)), PL=PL, CV=None, PC=None, EX=EX, now=NOW))
            o = json.loads(subprocess.run([NODE, js, os.path.join(ROOT, 'portal', 'act_now.js')], input=inp, capture_output=True, text=True, timeout=60).stdout)
        finally:
            os.remove(js)
        self.assertEqual([x['id'] for x in o['act']['systems']], ['s:1'])      # s:1 stays (placed row is another bet); s:8 matched on all four
        self.assertIn('s:8', o['held'])

    def test_skip_moves_a_row_out_of_act_now_only(self):
        o = self.run_js(skipped=['s:1'])
        self.assertEqual([x['id'] for x in o['act']['systems']], ['s:8']); self.assertEqual(o['skipped'], ['s:1'])


class Page(unittest.TestCase):
    def test_page_loads_the_script_and_keeps_every_side_file(self):
        h = open(os.path.join(ROOT, 'index.html')).read()
        self.assertLess(h.index('portal/act_now.js'), h.index('const $ = s => document.querySelector(s);'))
        for f in ('data/state/bet_log.json', 'data/state/props_live.json', 'data/state/curve_live.json', 'data/state/system_fires.json', 'data/state/props_precheck.json'):
            self.assertIn(f"'{f}'", h)
        self.assertIn("if (_view === 'act') return viewBar + actBoard() + paperSignals();", h)
        self.assertIn('data-notbet="1"', h)

    def test_board_check_accepts_notbet_rows_and_requires_act_rows(self):
        b = open(os.path.join(ROOT, 'sharp', 'board_check.js')).read()
        self.assertIn("details[data-notbet]", b); self.assertIn('!actMissing.length', b)


if __name__ == '__main__':
    unittest.main()

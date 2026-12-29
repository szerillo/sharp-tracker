"""12/29 1:21 PM ET (Sean): first-set favourite live 0.25u; hot favourite live at GRAND SLAMS only, 0.1u; serve favourite, serve dog, hot dog paper.
ATP / WTA main draw only; an event nobody names = paper. Also the page's tennis block (index.html tennisFlags, run in node with portal/act_now.js).
Run: python3 -m unittest tests.test_tennis_lanes_1229"""
import json, os, re, shutil, subprocess, tempfile, unittest
from sharp import lane_tiers as LT
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)
AO = '2027-01-18T01:00:00Z'; RULES = ('tennis_fs_fav', 'tennis_hot_fav', 'tennis_serve_fav', 'tennis_serve_dog', 'tennis_hot_dog')


def ev(tn, rd='Round 1', tour='atp', source='espn', **k): return dict(dict(source=source, tour=tour, tournament=tn, round=rd, start=AO, home='A Alpha', away='B Beta'), **k)


def go(rule, e, lv='ATP main', start=AO, levels=None, events=None, **k):
    b = dict(dict(id=f'{rule}:1', src='tennis', cat='paper P', rule=rule, sport='tennis', event_id='1', start=start, price=0.6, won=None, size=0.25), **k)
    return LT.stamp_record(LT.apply(b, events if events is not None else ({'1': e} if e else {}), levels or dict(kalshi={'1': lv})))


def call(b): return b.get('lane_tier') or ('paper' if b['cat'] == 'paper P' else None), LT.size(b, 0.25) if b.get('lane_tier') == 'live' else None, bool(b.get('alert_off'))


class Lanes(unittest.TestCase):
    def test_every_lane_at_every_event_type(self):
        types = [('Australian Open', 'Round 1', 'ATP main', True, True), ('Australian Open', 'Round 1', 'WTA main', True, True), ('Roland Garros', 'Final', 'ATP main', True, True), ('Wimbledon', 'Round 2', 'WTA main', True, True),
                 ('US Open', 'Quarterfinal', 'ATP main', True, True), ('Brisbane International', 'Round 1', 'ATP main', True, False), ('ATP Finals', 'Round Robin', 'ATP main', True, False),
                 ('Australian Open', 'Qualifying 1st Round', 'ATP main', False, False), ('Australian Open', '', 'ATP main', False, False), ('US Open Juniors', 'Round 1', 'ATP main', False, False),
                 ('Some Challenger', 'Round 1', 'Challenger', False, False), ('United Cup', 'Group Stage', 'ATP main', False, False), ('Exhibition Six Kings Slam', 'Final', 'ATP main', False, False), (None, 'Round 1', 'ATP main', False, False)]
        for tn, rd, lv, main, slam in types:
            for rule in RULES:
                b = go(rule, ev(tn, rd), lv); want = ('live', 0.25) if rule == 'tennis_fs_fav' and main else ('live', 0.1) if rule == 'tennis_hot_fav' and slam else ('paper', None)
                self.assertEqual(call(b)[:2], want, (rule, tn, rd, lv)); self.assertEqual(b['cat'], 'tennis' if want[0] == 'live' else 'paper P')
                self.assertEqual(b['in_record'], want[0] == 'live', (rule, tn, rd)); self.assertEqual(call(b)[2], rule == 'tennis_hot_fav' and want[0] == 'paper')
                self.assertEqual(b['rec_lane'], 'tennis_hot_fav_slam' if want == ('live', 0.1) else rule)

    def test_slam_is_the_whole_name_and_every_name_agrees(self):
        for n, s in (('Australian Open', 'Australian Open'), ('ATP Australian Open - R1', 'Australian Open'), ('WTA French Open - QF', 'Roland Garros'), ('US  Open', 'US Open'), ('US Open Series', False), ('Australian Open Doubles', False),
                     ('Australian Open - Qualifiers', False), ('Mubadala Abu Dhabi Open', False), (None, None)):
            self.assertEqual(LT.slam_name(dict(event_id='1'), {'1': ev(n)}), s, n)
        two = {'1': ev('Australian Open', source='pinnacle'), '2': ev('Adelaide International')}
        self.assertEqual(LT.slam_name(dict(event_id='1'), two), False)                                                    # two records of one match disagree: paper
        self.assertEqual(go('tennis_hot_fav', None, events={'1': ev('ATP Australian Open - R1', '', source='pinnacle'), '2': ev('Australian Open')})['lane_tier'], 'live')

    def test_not_before_the_australian_open(self): self.assertEqual(go('tennis_hot_fav', ev('US Open'), start='2027-01-15T01:00:00Z')['lane_tier'], 'paper')

    def test_serve_favourite_switches_at_his_decision_and_leaves_the_record(self):
        e = ev('Brisbane International', start='2026-12-20T10:00:00Z'); old = go('tennis_serve_fav', e, start='2026-12-20T10:00:00Z'); new = go('tennis_serve_fav', ev('Brisbane International', start='2026-12-29T18:30:00Z'), start='2026-12-29T18:30:00Z')
        self.assertEqual((old['lane_tier'], new['lane_tier']), ('live', 'paper')); self.assertFalse(old['in_record'] or new['in_record']); self.assertIn('337', new['record_why'])

    def test_live_lanes(self): self.assertEqual(sorted(x for x in LT.LIVE_LANES if x.startswith('tennis')), ['tennis_fs_fav', 'tennis_hot_fav_slam'])

    def test_a_january_slam_bet_stays_in_the_record_after_the_inputs_roll_off(self):
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, 'data', 'tennis')); b = go('tennis_hot_fav', ev('Australian Open'))
            fs = go('tennis_fs_fav', ev('Australian Open')); fs.pop('slam'); LT.remember_levels(d, [fs])                   # an entry kept without the Slam name is completed
            self.assertEqual(LT.remember_levels(d, [b]), 1); self.assertEqual(LT.remember_levels(d, [b]), 0)
            late = go('tennis_hot_fav', None, levels=dict(kalshi={}, seen=LT.read_level_store(d)))
            self.assertEqual((late['lane_tier'], late['slam'], late['in_record']), ('live', 'Australian Open', True))


JS = r"""const I=JSON.parse(require('fs').readFileSync(0,'utf8')),A=require(I.act);const f=new Function(I.src+';return tennisFlags;')();
const PL={rows:[],lanes:I.lanes};console.log(JSON.stringify(f(I.rows,A,A.context(PL,{rows:[]},true),Date.parse(I.now))))"""


def SRC():
    s = open(os.path.join(ROOT, 'index.html')).read(); return ''.join(re.search(rf'// <{k}>\n(.*?)// </{k}>', s, re.S).group(1) for k in ('tennis-call', 'tennis-board'))


def PINGS_ON(): return 'heavy favorite' in open(os.path.join(ROOT, 'portal', 'act_now.js')).read()


@unittest.skipUnless(NODE, 'node not installed')
class Block(unittest.TestCase):
    def test_every_flag_shows_with_its_own_call(self):
        rows = []
        for i, (rule, tn, lv, price) in enumerate([('tennis_fs_fav', 'Brisbane International', 'ATP main', .6), ('tennis_hot_fav', 'Australian Open', 'WTA main', .7), ('tennis_hot_fav', 'Brisbane International', 'ATP main', .8), ('tennis_serve_fav', 'Australian Open', 'ATP main', .73),
                                                   ('tennis_serve_dog', 'Australian Open', 'ATP main', .45), ('tennis_hot_dog', 'Australian Open', 'WTA main', .4), ('tennis_fs_fav', None, 'ATP main', .6), ('tennis_fs_fav', 'X Challenger', 'Challenger', .6), ('tennis_fs_fav', 'Brisbane International', 'ATP main', .75)]):
            b = go(rule, ev(tn), lv, id=f'r{i}', price=price, side='home', market='ml', game='A Alpha vs B Beta', bet='A Alpha to win', fair_at_flag=price - .01); b['size'] = LT.size(b, .25); b['board_status'] = 'bet' if b.get('lane_tier') == 'live' else 'paper'; rows.append(b)
        src = SRC(); p = subprocess.run([NODE, '-e', JS], input=json.dumps(dict(src=src, act=os.path.join(ROOT, 'portal', 'act_now.js'), rows=rows, now='2027-01-17T20:00:00Z', lanes=dict(live=sorted(LT.LIVE_LANES), reset_from=LT.LANE_RESET_FROM))), capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr[-800:]); o = json.loads(p.stdout); by = {x['id']: x for x in o['rows']}
        self.assertEqual(o['lower'], 1); self.assertEqual(sorted(by), ['r0', 'r1', 'r2', 'r3', 'r4', 'r5', 'r6', 'r8'])
        pings_on = PINGS_ON()      # the page's copy of the pings rule ships in its own step
        self.assertEqual({k: x['state'] for k, x in by.items()}, dict(r0='LIVE' if pings_on else 'NO BET', r1='LIVE' if pings_on else 'NO BET', r2='PAPER', r3='PAPER', r4='PAPER', r5='PAPER', r6='PAPER', r8='PASS'))
        if pings_on: self.assertEqual((by['r0']['size'], by['r1']['size']), (.25, .1))
        self.assertEqual((by['r1']['tour'], by['r1']['slam'], by['r0']['slam'], by['r6']['slam']), ('WTA', 'Australian Open (Grand Slam)', 'not a Slam', 'Slam not confirmed'))
        self.assertEqual({k: x['mark'] for k, x in by.items() if x['mark']}, dict(r2='past -250', r3='past -250', r8='past -250'))

    def test_past_250_is_never_a_bet_in_any_view(self):
        """REVIEW.md MUST 1: a Slam hot favourite at -400, fair price beating it or not, before and after the start."""
        for fair, want in ((.78, False), (.8, False), (None, False), (.82, True)):
            b = go('tennis_hot_fav', ev('Australian Open'), id='th:1', price=.8, side='home', market='ml', game='A Alpha vs B Beta', bet='A Alpha to win', fair_at_flag=fair); b['size'] = LT.size(b, .25); b['board_status'] = 'bet'
            self.assertEqual((b['lane_tier'], b['size']), ('live', .1)); out = {}
            for when, now in (('pregame', '2027-01-17T20:00:00Z'), ('started', '2027-01-18T02:00:00Z')):
                js = JS.replace("return tennisFlags;", "return {f:tennisFlags,c:tennisCall,p:tennisPass};").replace('JSON.stringify(f(', 'JSON.stringify({c:f.c({main_draw:true,level_name:"ATP main"},"tennis_hot_fav",I.rows[0],I.lanes.live),p:f.p(I.rows[0]),b:f.f(').replace("Date.parse(I.now))))", "Date.parse(I.now))}))")
                r = subprocess.run([NODE, '-e', js], input=json.dumps(dict(src=SRC(), act=os.path.join(ROOT, 'portal', 'act_now.js'), rows=[b], now=now, lanes=dict(live=sorted(LT.LIVE_LANES), reset_from=LT.LANE_RESET_FROM))), capture_output=True, text=True, timeout=60)
                self.assertEqual(r.returncode, 0, r.stderr[-800:]); o = json.loads(r.stdout); x = o['b']['rows'][0]
                self.assertEqual((o['c']['live'], o['c']['size']), (want, .1 if want else None), (fair, when))
                if want: self.assertEqual(x['state'], 'LIVE' if when == 'started' or PINGS_ON() else 'NO BET')
                else: self.assertEqual((x['state'], x['pass'], x['size'], o['c']['text'], o['p']), ('PASS', 'PASS, past -250', None, 'PASS, past -250', 'PASS, past -250'), (fair, when))

    def test_every_view_uses_the_one_check(self):
        s = open(os.path.join(ROOT, 'index.html')).read(); self.assertEqual(s.count('function tennisPass('), 1); self.assertEqual(s.count('action: tAct(c), timing: r'), 4)
        self.assertIn("blPass(b) || b.size + 'u'", s); self.assertEqual(s.count('const blPass = '), 1)

    def test_public_and_plain(self):
        s = open(os.path.join(ROOT, 'index.html')).read(); b = s[s.index('// <tennis-board>'):s.index('</div></section>`;', s.index('function tennisBoard('))]
        for t in ('+4.0% on 37 tour bets this season, no older prices', '+3.0% at Slams, -5.5% elsewhere', '-3.8% on 337 bets outside the years it was found', '-0.5% on 1,072', '-7.6% on 2,067'): self.assertIn(t, b)
        self.assertNotRegex(b, r'\$\d'); self.assertNotIn('green', b); self.assertEqual(s.count('${tennisBoard('), 2)


if __name__ == '__main__': unittest.main()

"""12/29 (Kirk for Sean): the board's tennis rows say what each row's own lane status in the data says (index.html tennisCall). No lane
name decides live or paper on the page: Sean rules on the hot favourite and the serve dog before Jan 3, and the page must follow the data
the day he does. ATP / WTA main draw only. The function is cut out of index.html between its markers and run in node (skipped when
node is missing).
  live row   a first-set favourite at an ATP main draw whose bet-log row says board_status 'bet', 0.25u  -> a bet, with its units
  paper row  a serve dog at an ATP main draw whose bet-log row is a paper call                           -> paper, no units
Run: python3 -m unittest tests.test_tennis_board_text_1229"""
import json, os, re, shutil, subprocess, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)
PAGE = open(os.path.join(ROOT, 'index.html')).read()
MAIN = dict(main_draw=True, level_name='ATP main', event_id='e1'); CHALL = dict(main_draw=False, level_name='Challenger', event_id='e2'); UNK = dict(main_draw=False, level_name='Unknown', event_id='e3')
LANES = ['tennis_fs_fav', 'tennis_serve_fav']
LIVE = dict(price=0.6, id='t:e1', sport='tennis', rule='tennis_fs_fav', cat='tennis', lane_tier='live', size=0.25, board_status='bet', board_why='', tour_level='ATP main')
PAPER = dict(price=0.45, id='tv:e1:tennis_serve_dog', sport='tennis', rule='tennis_serve_dog', cat='paper P', lane_tier='paper', size=0.25, board_status='paper', board_why='paper or watch only: not a bet', tour_level='ATP main')
CASES = [
    ('live', MAIN, 'tennis_fs_fav', LIVE, LANES),
    ('paper', MAIN, 'tennis_serve_dog', PAPER, LANES),
    ('live_tier_b', MAIN, 'tennis_serve_dog', dict(PAPER, cat='system B', lane_tier='live', board_status='bet', size=0.5), LANES + ['tennis_serve_dog']),      # the day Sean makes a lane live: no page edit needed
    ('gone_paper', MAIN, 'tennis_fs_fav', dict(LIVE, cat='paper P', lane_tier='paper', board_status='paper'), ['tennis_serve_fav']),                          # the day a live lane goes to paper
    ('not_main', CHALL, 'tennis_fs_fav', dict(LIVE, id='t:e2'), LANES),                                                                                     # a bet call below the main draw still reads paper
    ('unverified', UNK, 'tennis_fs_fav', None, LANES),
    ('not_logged_live_lane', MAIN, 'tennis_fs_fav', None, LANES),
    ('not_logged_paper_lane', MAIN, 'tennis_hot_fav', None, LANES),
    ('held', MAIN, 'tennis_fs_fav', dict(LIVE, board_status='held', board_why='Kalshi moved the other way'), LANES),
    ('no_size', MAIN, 'tennis_fs_fav', dict(LIVE, size=0), LANES),
    ('retired', MAIN, 'tennis_fs_fav', dict(LIVE, lane_tier='retired'), LANES),
    ('no_lane_list', MAIN, 'tennis_fs_fav', None, None),
]
JS = "const I=JSON.parse(require('fs').readFileSync(0,'utf8'));const f=new Function(I.src+';return tennisCall;')();console.log(JSON.stringify(Object.fromEntries(I.cases.map(c=>[c[0],f(c[1],c[2],c[3],c[4])]))))"


@unittest.skipUnless(NODE, 'node not installed')
class TennisCall(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        m = re.search(r'// <tennis-call>\n(.*?)// </tennis-call>', PAGE, re.S); assert m, 'the tennisCall block is missing from index.html'
        with tempfile.TemporaryDirectory() as d:
            js = os.path.join(d, 'r.js'); open(js, 'w').write(JS)
            p = subprocess.run([NODE, js], input=json.dumps(dict(src=m.group(1), cases=CASES)), capture_output=True, text=True, timeout=60)
        assert p.returncode == 0, p.stderr[-800:]
        cls.o = json.loads(p.stdout)

    def test_a_live_row_is_a_bet_with_its_own_units(self):
        self.assertEqual(self.o['live'], dict(live=True, size=0.25, letter='C', text='live lane · 0.25u'))
        self.assertEqual(self.o['live_tier_b'], dict(live=True, size=0.5, letter='B', text='live lane · 0.5u'))

    def test_a_paper_row_is_paper(self):
        for k in ('paper', 'gone_paper', 'retired', 'not_logged_paper_lane', 'no_lane_list'):
            self.assertEqual(self.o[k], dict(live=False, size=None, letter='P', text='paper, no units'), k)

    def test_main_draw_only(self):
        self.assertEqual(self.o['not_main'], dict(live=False, size=None, letter='P', text='paper: Challenger (tennis is live at ATP/WTA main draw only)'))
        self.assertEqual(self.o['unverified']['text'], 'paper: level unverified (tennis is live at ATP/WTA main draw only)')

    def test_fail_closed_until_the_bet_log_calls_it_a_bet(self):
        self.assertEqual(self.o['not_logged_live_lane'], dict(live=False, size=None, letter='P', text='live lane · not sized yet (waiting for the bet log)'))
        self.assertEqual(self.o['held'], dict(live=False, size=None, letter='P', text='live lane · not a bet now (held: Kalshi moved the other way)'))
        self.assertFalse(self.o['no_size']['live'])


class Page(unittest.TestCase):
    def test_no_lane_name_or_page_switch_decides_live_or_paper(self):
        for gone in ('SDOG_LIVE', 'const TENNIS_PAUSED', "'Set 1 winner · tier C · paper, no units'", "'Match winner · settled favourite, tier C · paper'", "'Match winner · paper, no units'",
                     'serve dog is paper at every level', "unitText(UNIT * 0.25, b ? b.cost : p)"):
            self.assertNotIn(gone, PAGE, gone)
        block = re.search(r'// <tennis-call>\n(.*?)// </tennis-call>', PAGE, re.S).group(1)
        code = '\n'.join(l for l in block.split('\n') if not l.strip().startswith('//'))
        for name in ('tennis_fs_fav', 'tennis_serve_fav', 'tennis_serve_dog', 'tennis_hot_fav', 'tennis_hot_dog'): self.assertNotIn(name, code, name)

    def test_all_four_tennis_rows_ask_the_data(self):
        for call in ("tCall(r, 'tennis_fs_fav', `t:${r.event_id}`)", "tCall(r, 'tennis_hot_fav', `th:${r.event_id}`)", "tCall(r, 'tennis_hot_dog', `td:${r.event_id}`)", "tCall(r, rule, `tv:${r.event_id}:${rule}`)"):
            self.assertIn(call, PAGE, call)
        self.assertEqual(PAGE.count('tSize(c, '), 4); self.assertIn('BL.record_lanes.live', PAGE)


if __name__ == '__main__': unittest.main()

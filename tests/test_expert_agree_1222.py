"""12/22 (Sean: "highlight the system expert agreements more prominently"): portal/expert_agree.js, the EXPERT AGREES badge + paper summary.
Display only. Runs the page's own JS in node (skipped when node is missing). Also checks index.html wires it in (script tag, data file,
badge in both views, sort toggle) and that nothing in the badge path touches sizing or the bet text the board check reads.
Run: python3 -m unittest tests.test_expert_agree_1222"""
import json, os, re, shutil, subprocess, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)

XA = {'built': '2026-12-22T16:43:15Z', 'experts_fetched': '2026-12-22T13:30:42Z',
      'summary': {'combo': 'system_expert', 'instances': 40, 'graded': 40, 'w': 26, 'l': 14, 'p': 0, 'units': 9.37, 'roi_pct': 23.4,
                  'clv_avg_pts': 2.31, 'clv_90': [1.03, 3.58], 'clv_n': 22, 'since': '2026-12-07', 'bar_n': 100, 'bar': 'collecting',
                  'paper': True, 'counted_in_record': False},
      'rows': {
          's:live1': {'key': 'e1|total|under', 'live': True, 'game': 'SA @ NO', 'experts': ['Stuck \U0001F6A8', 'Collin Wilson'],
                      'picks': [{'expert': 'Stuck \U0001F6A8', 'play': 'Under 225.5', 'odds': -110, 'at': '2026-12-22T13:00:00Z'},
                                {'expert': 'Collin Wilson', 'play': 'Under 226', 'odds': -108, 'at': '2026-12-22T14:00:00Z'}]},
          'w:e1|total|move': {'key': 'e1|total|under', 'live': False, 'game': 'SA @ NO', 'experts': ['Collin Wilson'],
                              'picks': [{'expert': 'Collin Wilson', 'play': 'Under 226', 'odds': -108, 'at': '2026-12-22T14:00:00Z'}]},
          'w:e2|ml|big': {'key': 'e2|ml|home', 'live': False, 'game': 'TOR @ WSH', 'experts': ['Matt <b>Moore</b>'],
                          'picks': [{'expert': 'Matt <b>Moore</b>', 'play': 'WAS -110', 'odds': -110, 'at': '2026-12-22T09:00:00Z'}]}}}

JS = r"""
const XA = require(process.argv[2]); const D = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const I = XA.index(D);
const row = '<tr class="erow click" data-tier="A" data-mk="total" data-rank="0" data-t="1" data-ev="e1" data-side="under" data-sized="1">\n    <td class="c-when"><b>7:00</b></td>\n    <td class="c-bet"><span class="bet">Spurs/Pelicans under 225.5</span></td></tr>';
const other = row.replace('data-ev="e1"', 'data-ev="e9"');
const marked = XA.markRowHtml(I, row);
const order = XA.topFirst(['a', 'b', 'c', 'd'], x => x === 'c' || x === 'd', true);
console.log(JSON.stringify({
  byId: XA.forRow(I, {id: 's:live1'}).experts, byKeyLive: XA.forKey(I, 'e1', 'totals', 'under').live, byKeyMiss: XA.forKey(I, 'e1', 'total', 'over'),
  byRowFallback: !!XA.forRow(I, {id: 'nope', event_id: 'e2', market: 'h2h', side: 'home'}), none: XA.forRow(I, {id: 'x', event_id: 'e5', market: 'ml', side: 'home'}),
  badgeLive: XA.badge(XA.forRow(I, {id: 's:live1'})), badgeOther: XA.badge(XA.forRow(I, {id: 'w:e2|ml|big'})), badgeNull: XA.badge(null),
  summary: XA.summary(D), summaryNone: XA.summary(null), marked, markedTwice: XA.markRowHtml(I, marked) === marked, unmarked: XA.markRowHtml(I, other) === other,
  order, orderOff: XA.topFirst(['a', 'b', 'c', 'd'], x => x === 'c', false)}));
"""


@unittest.skipUnless(NODE, 'node not installed')
class ExpertAgreeJS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        js = os.path.join(ROOT, 'tests', '_expert_agree_runner.js')
        with open(js, 'w') as f: f.write(JS)
        try:
            p = subprocess.run([NODE, js, os.path.join(ROOT, 'portal', 'expert_agree.js')], input=json.dumps(XA), capture_output=True, text=True, timeout=60)
        finally:
            os.remove(js)
        assert p.returncode == 0, p.stderr
        cls.o = json.loads(p.stdout)

    def test_lookup_by_id_then_key(self):
        o = self.o
        self.assertEqual(o['byId'], ['Stuck \U0001F6A8', 'Collin Wilson'])
        self.assertTrue(o['byKeyLive'])                       # a key with a live row and a watch row resolves to the live one
        self.assertIsNone(o['byKeyMiss']); self.assertIsNone(o['none'])
        self.assertTrue(o['byRowFallback'])                   # unknown id falls back to game|market|side ('h2h' -> 'ml')

    def test_badge_words_icon_and_colorblind_classes(self):
        b = self.o['badgeLive']
        self.assertIn('EXPERT AGREES:', b); self.assertIn('Stuck, Collin Wilson', b)       # emoji stripped from the shown name
        self.assertIn('class="xa-ic"', b); self.assertIn('xa-live', b)                     # icon shape + label; live = solid blue
        self.assertIn('Under 225.5 -110', b); self.assertIn('Paper track only', b)
        self.assertIn('xa-other', self.o['badgeOther'])
        self.assertNotIn('<b>Moore', self.o['badgeOther']); self.assertIn('&lt;b&gt;Moore', self.o['badgeOther'])   # names are escaped
        self.assertEqual(self.o['badgeNull'], '')

    def test_summary_line(self):
        s = re.sub(r'\s+', ' ', self.o['summary'])
        for w in ('System + expert agreement (paper):', '26-14, +9.4u, +23.4%, CLV +2.3 pts', '90% range +1.03 to +3.58', '40 graded',
                  'collecting to 100 graded', 'not counted in the record', 'never changes what gets bet or the size', '3 open board rows'):
            self.assertIn(w, s)
        self.assertEqual(self.o['summaryNone'], '')

    def test_row_marking_keeps_bet_text(self):
        m = self.o['marked']
        self.assertIn('data-xarow="1"', m); self.assertIn('xa-row', m)
        self.assertRegex(m, r'<td class="c-bet"><div class="xa xa-live xa-compact"')         # first thing in the bet cell
        self.assertIn('<span class="bet">Spurs/Pelicans under 225.5</span>', m)              # board_check reads .bet: unchanged
        self.assertIn('data-sized="1"', m)
        self.assertTrue(self.o['markedTwice']); self.assertTrue(self.o['unmarked'])

    def test_top_first_is_stable(self):
        self.assertEqual(self.o['order'], ['c', 'd', 'a', 'b'])
        self.assertEqual(self.o['orderOff'], ['a', 'b', 'c', 'd'])


class Wiring(unittest.TestCase):
    H = open(os.path.join(ROOT, 'index.html')).read()

    def test_page_loads_module_and_data(self):
        self.assertIn('<script src="portal/expert_agree.js', self.H)
        # 12/23: nba_blend_paper.json, then nba_cal_paper.json (commit 14d1b4dc15, NBA cal paper lane) were appended after
        # expert_agree.json. The old exact-string check broke on every append; what matters is that the expert file sits at
        # the same position in SIDE as window._XA in the destructure, so check that alignment instead.
        import re
        side = re.search(r"const SIDE = \[(.*?)\];", self.H, re.S).group(1)
        files = re.findall(r"'([^']+)'", side)
        dest = re.search(r"\[([^\[\]]*window\._XA[^\[\]]*)\] = side;", self.H).group(1)
        names = [n.strip() for n in dest.split(',')]
        self.assertEqual(len(files), len(names), 'SIDE files and the side destructure must line up one to one')
        self.assertEqual(files.index('data/state/expert_agree.json'), names.index('window._XA'))
        for f, n in (('data/state/nba_blend_paper.json', 'window._NBB'), ('data/state/nba_cal_paper.json', 'window._NBC')):
            if f in files: self.assertEqual(files.index(f), names.index(n), f)

    def test_both_views_and_toggle(self):
        self.assertIn("body: () => xaTop()", self.H)                          # 12/23: summary + sort toggle live in Paper signals (bottom)
        self.assertNotIn("const viewBar = xaTop()", self.H)
        self.assertIn('ExpertAgree.badge(xaItem(x))', self.H)                 # Action view rows
        self.assertIn('ExpertAgree.markRowHtml(window._XAI, head)', self.H)   # Detailed view rows
        self.assertIn('Show them first', self.H); self.assertIn('Normal order', self.H)

    def test_display_only(self):
        js = open(os.path.join(ROOT, 'portal', 'expert_agree.js')).read()
        for w in ('fetch(', 'localStorage', '.size =', 'XMLHttpRequest', 'innerHTML'):
            self.assertNotIn(w, js)


if __name__ == '__main__':
    unittest.main()

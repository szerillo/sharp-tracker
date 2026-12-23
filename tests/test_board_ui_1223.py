# 12/23 (Sean): Today / All filter back on the Action view (default All, kept per device) and the agreement summary moved to
# "Paper signals we're watching" at the bottom (collapsed, one line). Wiring checks on index.html; display only.
import os, re, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class BoardUi1223(unittest.TestCase):
    H = open(os.path.join(ROOT, 'index.html')).read()

    def test_today_all_default_all_and_persisted(self):
        self.assertIn("const AN_WHEN_KEY = 'awc-an-when';", self.H)
        self.assertIn("v === 'today' ? 'today' : 'all'", self.H)                  # default All
        self.assertRegex(self.H, r"try \{ localStorage\.setItem\(AN_WHEN_KEY")    # storage blocked -> tab-only fallback
        self.assertIn("${err}${whenHtml}<div class=\"an-sum\"", self.H)

    def test_filter_covers_three_sections(self):
        body = self.H[self.H.index('function actBoard()'):self.H.index('function renderToday()')]
        for s in ("M.act[f] = M.act[f].filter(x => isToday(x.start))", "M.coming = M.coming.filter(c => isToday(c.g.start))",
                  "g.rows = g.rows.filter(x => isToday(x.start))"):
            self.assertIn(s, body)

    def test_paper_signals_at_bottom_of_both_views(self):
        self.assertIn("if (_view === 'act') return viewBar + actBoard() + paperSignals();", self.H)
        self.assertIn("on Market moves.</p>`) + paperSignals();", self.H)
        self.assertIn("Paper signals we're watching", self.H)
        self.assertIn("const PAPER_SIGNALS = [{id: 'xa'", self.H)
        self.assertIn('<details class="an-lane ps-item"', self.H)                 # collapsed one line, tap to expand
        self.assertNotIn('const viewBar = xaTop()', self.H)                         # no longer at the top
        self.assertIn('ExpertAgree.badge(xaItem(x))', self.H)                       # per-row badge kept


if __name__ == '__main__':
    unittest.main()

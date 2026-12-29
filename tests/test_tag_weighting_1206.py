"""12/6 (Sean via Kirk, from docs/research/JOINT_SIGNALS_2026-12-05.md):
  1. 'big money with' is a crowding caution: never a reason to bet or size up (shown as a label)
  2. 'sharp accts with' is shown, never a confirmation (page logic; see test_page_rules)
  3. 'sharp accts against' is merged into 'sharp flag against': one tag, counted once
Run: python3 -m unittest tests.test_tag_weighting_1206"""
import datetime as dt, json, os, re, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import bet_log as B
from sharp import sharp_live as SL

NOW = dt.datetime(2026, 12, 6, 20, 0, tzinfo=dt.timezone.utc)
LATER = '2026-12-07T01:00:00Z'


def bet(**k):
    r = dict(id='s:x', src='system', cat='system B', rule='nhl_pl_fav_gap', event_id='401', market='ml', side='home', start=LATER, flagged='2026-12-06T18:00:00Z',
             price=0.5, won=None)
    r.update(k); return r


def watch(rule, side, **k):
    return bet(id=f'w:{rule}:{side}', src='watch', cat='watch', rule=rule, side=side, flagged='2026-12-06T17:00:00Z', **k)


class BigMoneyWith(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory(); self.saved = (B.OUT, B.SD, B.NOW)
        B.OUT = os.path.join(self.d.name, 'bet_log.json'); B.SD = self.d.name; B.NOW = NOW

    def tearDown(self):
        B.OUT, B.SD, B.NOW = self.saved; self.d.cleanup()

    def test_big_money_never_grades_a_flag_up(self):
        for sp in ('nhl', 'nfl', 'soccer', 'cbb'):
            self.assertEqual(SL.grade(dict(sport=sp, n_accounts=2, money_with=True)), 'B')
            self.assertEqual(SL.grade(dict(sport=sp, n_accounts=2, money_with=True, proven=True)), 'A')    # A only from a proven account
        self.assertEqual(SL.grade(dict(sport='nba', n_accounts=1, money_with=True)), 'watch')

    def test_big_money_with_alone_never_makes_a_row_a_bet(self):
        # a big money watch row on its own: paper
        w = watch('big money', 'home'); w['size'] = B.size_units('watch', 'big money', 'nba', w['flagged'], w['start'])
        # sharp flags that big money is behind: no size from it (NBA B with money stays out of the live test, as it was when such a flag was A)
        rows = [w]
        for sp in ('nba', 'nhl', 'nfl', 'cbb', 'cfb'):
            r = bet(id=f'p:{sp}', src='sharp', cat='sharp B', sport=sp, money_with=True, tags=['big money with', 'no signal against'])
            r['size'] = B.size_units(r['cat'], sport=sp, flagged=r['flagged'], start=r['start'], money_with=True); rows.append(r)
        # a paper rule with big money on its side: still paper
        p = bet(id='s:p', cat='paper P', tags=['big money with']); p['size'] = 0.0; rows.append(p)
        B.board_status(rows)
        self.assertEqual({(r['id'], r['board_status']) for r in rows}, {(r['id'], 'paper') for r in rows})
        for r in rows: self.assertFalse(r.get('size'))

    def test_big_money_does_not_change_a_bets_size_or_status(self):
        for cat, sp in (('system A', 'nfl'), ('system B', 'nhl'), ('lean C', 'cbb'), ('sharp B', 'soccer')):
            a = B.size_units(cat, sport=sp, flagged='2026-12-06T18:00:00Z', start=LATER)
            b = B.size_units(cat, sport=sp, flagged='2026-12-06T18:00:00Z', start=LATER, money_with=True)
            self.assertEqual(a, b, cat)                                         # never sized up
        x = [bet(size=0.25, tags=['no signal against']), bet(id='s:y', size=0.25, tags=['big money with', 'no signal against'])]
        B.board_status(x)
        self.assertEqual([r['board_status'] for r in x], ['bet', 'bet'])          # same call with or without it

    def test_caution_label_from_tags(self):
        bets = [bet(id='s:1'), watch('big money', 'home'), bet(id='s:2', side='away', market='ml')]
        B.tag_bets(bets)
        s1, s2 = bets[0], bets[2]
        self.assertIn('big money with', s1['tags']); self.assertEqual(s1.get('caution'), ['big money with'])
        self.assertIn('big money against', s2['tags']); self.assertNotIn('caution', s2)


class MergedAgainst(unittest.TestCase):
    def test_accounts_against_and_flag_against_are_one_tag(self):
        sys_ = bet(id='s:1', opp=dict(n=3))                                       # sharp accounts on the other side
        flag = bet(id='p:1', src='sharp', cat='sharp B', side='away', won=1, price=0.5)   # and a sharp flag on the other side
        only_accts = bet(id='s:2', event_id='402', opp=dict(n=1))
        B.tag_bets([sys_, flag, only_accts])
        self.assertEqual(sys_['tags'].count('sharp flag against'), 1)
        self.assertNotIn('sharp accts against', sys_['tags'] + only_accts['tags'])
        self.assertIn('sharp flag against', only_accts['tags'])

    def test_counted_once_in_tag_stats_and_board_why(self):
        rows = [bet(id=f's:{i}', event_id=str(500 + i), cat='system A', opp=dict(n=1), won=i % 2, price=0.5) for i in range(4)]
        rows += [bet(id=f'p:{i}', src='sharp', cat='sharp B', event_id=str(500 + i), side='away', won=1 - i % 2, price=0.5) for i in range(4)]
        st = B.tag_bets(rows)
        self.assertEqual(st['systems and leans']['tags']['sharp flag against']['n'], 4)    # 4 positions, not 8
        self.assertNotIn('sharp accts against', st['systems and leans']['tags'])
        self.assertNotIn('sharp accts against', B.TAG_ORDER); self.assertNotIn('sharp accts against', B.SHOW_TAGS)


class PageRules(unittest.TestCase):
    """index.html: the same rules on the page (big money never ranks, grades or counts; accounts-with is not a confirmation)."""
    def setUp(self):
        with open(os.path.join(ROOT, 'index.html')) as f: self.s = f.read()

    def test_page_rules(self):
        s = self.s
        self.assertIn("fam.accounts = !mixed && (!(acct && acct.against) || !!loggedFlag) && flagged;", s)
        self.assertIn("const nfam = [fam.price, fam.accounts].filter(Boolean).length;", s)
        self.assertNotRegex(s, r"fam\.money\) \? 'A'|y\.fam\.money \? 1|r\.fam\.money \? 'big money'")
        self.assertIn("const NOT_CONFIRM = ['sharp accts with', 'big money with'];", s)
        self.assertIn("(mk.includes('big money with') ? CAUTION_BM : '')", s)
        self.assertRegex(s, r"r\.grade === 'B' && !\(r\.fl && r\.fl\.money_with\)")


if __name__ == '__main__':
    unittest.main()

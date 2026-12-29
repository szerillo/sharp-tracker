"""12/18 (Sean OK, research/process/SHARP_BACKFILL_2026-12-18.md): old Polymarket sharp flags get their game back.
1. bet_log reads market titles from the MERGED meta cache (archive parts + hot file), plus the gamma-API title file.
2. sharp_backfill.resolve: the flag log's own game id (36 h window; the flag's side must name a team; a total also needs the slug codes or
   the title to name both teams), then the slug's team codes (exactly one game, else 'ambiguous' and blank).
Run: python3 -m unittest tests.test_sharp_backfill_1218"""
import json
import os
import sys
import unittest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, ROOT)
from sharp import sharp_backfill as SB


def team(loc, name, abbr):
    return dict(location=loc, name=name, shortDisplayName=name, displayName=f'{loc} {name}', abbr=abbr)


MAGIC = team('Orlando', 'Magic', 'ORL'); WIZ = team('Washington', 'Wizards', 'WSH')
TOMMIES = team('St. Thomas-Minnesota', 'Tommies', 'STMN'); GOPHERS = team('Minnesota', 'Golden Gophers', 'MINN')
TRINE = team('Trine', 'Thunder', 'TRST'); MOST = team('Missouri State', 'Bears', 'MOST')
LIV = team('Liverpool', 'Liverpool', 'LIV'); CRY = team('Crystal Palace', 'Crystal Palace', 'CRY')


def game(ev, sport, start, A, H):
    return ev, dict(event_id=ev, sport=sport, start=start, away=A['abbr'], home=H['abbr'], away_team=A, home_team=H)


S = dict([game('1', 'nba', '2026-11-03T00:30Z', WIZ, MAGIC),
          game('2', 'cbb', '2026-11-07T01:00Z', TOMMIES, GOPHERS),
          game('3', 'cbb', '2026-11-07T01:00Z', TRINE, MOST),
          game('4', 'soccer', '2026-11-08T14:00Z', CRY, LIV),
          game('5', 'nba', '2026-11-05T00:00Z', WIZ, MAGIC)])        # a second WSH @ ORL inside 36 h of game 1 (makes the slug ambiguous)


class FlagSide(unittest.TestCase):
    def test_total(self):
        self.assertEqual(SB.flag_side(dict(mtype='total', side='Under', bet='Under 148.5'), TOMMIES, GOPHERS), 'under')
        self.assertEqual(SB.flag_side(dict(mtype='total', side='', bet='Over 220.5'), WIZ, MAGIC), 'over')

    def test_team(self):
        self.assertEqual(SB.flag_side(dict(mtype='ml', side='Magic', bet='Magic ML'), WIZ, MAGIC), 'home')
        self.assertEqual(SB.flag_side(dict(mtype='spread', side='Wizards', bet='Wizards +6.5'), WIZ, MAGIC), 'away')
        self.assertIsNone(SB.flag_side(dict(mtype='ml', side='Celtics', bet='Celtics ML'), WIZ, MAGIC))

    def test_soccer_yes_no(self):
        p = dict(mtype='ml', side='Yes', bet='Will Liverpool FC win on 2026-11-08: Yes')
        self.assertEqual(SB.flag_side(p, CRY, LIV), 'home')
        self.assertEqual(SB.flag_side(dict(p, side='No', bet='Will Liverpool FC win on 2026-11-08: No'), CRY, LIV), 'not_home')
        # a draw market names no single side: stays blank
        self.assertIsNone(SB.flag_side(dict(mtype='ml', side='No', bet='Will Crystal Palace vs. Liverpool end in a draw: No'), CRY, LIV))


class ByGameId(unittest.TestCase):
    def test_team_bet_with_game_id(self):
        r = {}
        p = dict(event_id='1', mtype='ml', side='Magic', bet='Magic ML', start='2026-11-03T00:30:00Z', slug='nba-was-orl-2026-11-02')
        self.assertEqual(SB.by_game_id(r, p, S), 'game id')
        self.assertEqual((r['event_id'], r['side_std'], r['sport']), ('1', 'home', 'nba'))

    def test_outside_36h_window(self):
        p = dict(event_id='1', mtype='ml', side='Magic', bet='Magic ML', start='2026-11-04T13:00:00Z')
        self.assertIsNone(SB.by_game_id({}, p, S))

    def test_game_id_not_on_schedule(self):
        self.assertIsNone(SB.by_game_id({}, dict(event_id='999', mtype='ml', side='Magic', bet='Magic ML', start='2026-11-03T00:30:00Z'), S))

    def test_team_bet_naming_neither_team(self):
        self.assertIsNone(SB.by_game_id({}, dict(event_id='1', mtype='ml', side='Celtics', bet='Celtics ML', start='2026-11-03T00:30:00Z'), S))

    def test_total_needs_both_teams(self):
        # the real 12/18 case: the flag log's game id pointed at Trine @ Missouri State; the title says St. Thomas vs. Minnesota
        p = dict(event_id='3', mtype='total', side='Under', bet='Under 148.5', start='2026-11-07T01:00:00Z', slug='cbb-stmn-minnst-2026-11-06')
        self.assertIsNone(SB.by_game_id({}, p, S, 'St. Thomas (MN) Tommies vs. Minnesota Golden Gophers'))
        self.assertIsNone(SB.by_game_id({}, p, S, ''))
        r = {}
        self.assertEqual(SB.by_game_id(r, dict(p, event_id='2'), S, 'St. Thomas (MN) Tommies vs. Minnesota Golden Gophers'), 'game id')
        self.assertEqual((r['event_id'], r['side_std']), ('2', 'under'))

    def test_total_ok_by_slug_codes(self):
        r = {}
        p = dict(event_id='1', mtype='total', side='Over', bet='Over 221.5', start='2026-11-03T00:30:00Z', slug='nba-was-orl-2026-11-02')
        self.assertEqual(SB.by_game_id(r, p, S), 'game id')     # 'was' = WSH by alias
        self.assertEqual(r['side_std'], 'over')


class BySlug(unittest.TestCase):
    def test_codes(self):
        self.assertEqual(SB.slug_codes('nba-was-orl-2026-11-02'), ('nba', 'was', 'orl'))
        self.assertEqual(SB.slug_codes('mls-stl-laf-2026-11-23-more-markets'), ('mls', 'stl', 'laf'))
        self.assertIsNone(SB.slug_codes('2026-soccer-brazil-srie-a-winner'))

    def test_unique_match(self):
        r = {}
        p = dict(mtype='ml', side='Liverpool', bet='Liverpool ML', start='2026-11-08T14:00:00Z', slug='epl-cry-liv-2026-11-08')
        self.assertEqual(SB.by_slug(r, p, S), 'slug')
        self.assertEqual((r['event_id'], r['side_std']), ('4', 'home'))

    def test_ambiguous_left_blank(self):
        r = {}
        p = dict(mtype='ml', side='Magic', bet='Magic ML', start='2026-11-04T00:30:00Z', slug='nba-was-orl-2026-11-03')
        self.assertEqual(SB.by_slug(r, p, S), 'ambiguous')
        self.assertNotIn('event_id', r)

    def test_resolve_order_and_no_override(self):
        r = dict(event_id='77', side_std='home')
        self.assertEqual(SB.resolve(r, dict(event_id='1'), S), 'title')
        self.assertEqual(r['event_id'], '77')
        r = dict(title='')
        p = dict(event_id='1', mtype='ml', side='Magic', bet='Magic ML', start='2026-11-03T00:30:00Z', slug='nba-was-orl-2026-11-02')
        self.assertEqual(SB.resolve(r, p, S, SB.index_by_sport(S)), 'game id')


class BetLogWiring(unittest.TestCase):
    def test_bet_log_reads_merged_meta_and_resolves(self):
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read()
        self.assertIn('meta = MS.load(SL.META)', src)                  # archive parts + hot file, not the hot file alone
        self.assertNotIn('meta = json.load(open(SL.META))', src)
        self.assertIn("if not row.get('event_id'): SB.resolve(row, p, S, S_BY)", src)
        self.assertIn('_sharp_meta_backfill.json', src)

    def test_board_job_checks_out_the_title_sources(self):
        # the 5-minute board job (board.yml) builds the same bet log as the 20-minute job: it needs the archive parts and the title file,
        # or the two builds disagree on ~320 old sharp flags every few minutes
        wf = open(os.path.join(ROOT, '.github', 'workflows', 'board.yml')).read()
        self.assertIn('/data/polymarket/_sharp_meta_parts/', wf)
        self.assertIn('/data/polymarket/_sharp_meta_backfill.json', wf)

    def test_backfill_title_file_shape(self):
        p = os.path.join(ROOT, 'data', 'polymarket', '_sharp_meta_backfill.json')
        if not os.path.exists(p): self.skipTest('title backfill file not checked out')
        D = json.load(open(p))
        self.assertGreater(len(D), 0)
        for k, v in D.items():
            self.assertTrue(k.startswith('0x')); self.assertTrue(v.get('title'))


class OnTodaysLedger(unittest.TestCase):
    """Integration on the checked-out ledger: almost every blank flag now resolves, nothing ambiguous, and each fallback agrees with the
    title match wherever both can place the same flag."""
    @classmethod
    def setUpClass(cls):
        need = [os.path.join(ROOT, 'data', 'state', f) for f in ('bet_log.json', 'sharp_paper.jsonl')] + [os.path.join(ROOT, 'data', 'nba', 'schedule.json')]
        if not all(os.path.exists(x) for x in need): raise unittest.SkipTest('ledger / schedules not checked out')
        from sharp import bet_log as BL, meta_store as MS
        import sharp.sharp_live as SL
        cls.S = BL.schedules(); cls.BY = SB.index_by_sport(cls.S)
        cls.M = MS.load(SL.META); cls.SL = SL
        cls.P = [json.loads(l) for l in open(need[1])]
        cls.rows = {b['id']: b for b in json.load(open(need[0]))['rows']}

    def test_agreement_with_title_matches(self):
        same = diff = 0
        for p in self.P:
            b = self.rows.get('p:' + p['cond'])
            if not b or not b.get('event_id'): continue
            for fn in (lambda r: SB.by_game_id(r, p, self.S, (self.M.get(p['cond']) or {}).get('title') or ''), lambda r: SB.by_slug(r, p, self.S, self.BY)):
                r = {}
                if fn(r) in ('game id', 'slug'):
                    if (r['event_id'], r['side_std']) == (str(b['event_id']), b['side']): same += 1
                    else: diff += 1
        self.assertGreater(same, 100)
        self.assertEqual(diff, 0)


if __name__ == '__main__':
    unittest.main()

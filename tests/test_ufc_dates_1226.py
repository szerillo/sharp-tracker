"""12/26: UFC results. ESPN files a card under its US date; a UFC total is rounds, not the 1/0 winner flags; the by-hand backfill only adds.
Run: python3 -m unittest tests.test_ufc_dates_1226"""
import datetime as dt, json, os, re, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import results_espn as RE, settle as S, signal_grade as SG
from sharp.research import mma_results_backfill as BF

NAMES = lambda n: dict(displayName=n)
def fight(i, winner='home', period=3, clock=300, done=True):
    return dict(id=i, date='x', status=dict(period=period, clock=clock, type=dict(name='STATUS_FINAL' if done else 'STATUS_SCHEDULED', completed=done)),
                competitors=[dict(order=1, winner=winner == 'home', athlete=NAMES('Al Home')), dict(order=2, winner=winner == 'away', athlete=NAMES('Bo Away'))])


class CardDate(unittest.TestCase):
    def pull(self, start, cards):
        """cards: {US date: [fights]} as ESPN answers. -> (result row, dates asked)"""
        d = tempfile.mkdtemp(); os.makedirs(os.path.join(d, 'data/mma')); asked = []
        json.dump({'9': dict(start=start)}, open(os.path.join(d, 'data/mma/schedule.json'), 'w'))
        def g(u): day = re.search(r'dates=(\d{8})', u).group(1); asked.append(day); return dict(events=[dict(competitions=cards[day])]) if day in cards else {}
        with mock.patch.object(RE, '__file__', os.path.join(d, 'sharp', 'results_espn.py')), mock.patch.object(RE, 'g', g): return RE.pull_fight('9'), asked

    def test_late_us_card(self):                       # 9 PM ET Saturday Dec 12 = 02:00 UTC Sunday
        r, _ = self.pull('2026-12-13T02:00Z', {'20261212': [fight('8'), fight('9', 'away')]})
        self.assertEqual((r['status'], r['home_score'], r['away_score']), ('final', 0, 1))

    def test_afternoon_card_abroad(self):              # 1 PM ET: same date both ways, one request as before
        r, asked = self.pull('2026-12-05T18:00Z', {'20261205': [fight('9')]})
        self.assertEqual((r['home_score'], asked), (1, ['20261205']))

    def test_early_morning_card_abroad(self):          # 3 AM ET Saturday: ESPN has it on Saturday, the day before is empty
        self.assertEqual(self.pull('2026-08-22T07:00Z', {'20260822': [fight('9')]})[0]['home_score'], 1)

    def test_card_crossing_midnight_et(self):          # fight listed 12:30 AM ET Sunday, on Saturday's card
        self.assertEqual(self.pull('2026-12-13T05:30Z', {'20261212': [fight('9')], '20261213': [fight('7')]})[0]['home_score'], 1)

    def test_not_over_or_not_on_a_card_stays_open(self):
        self.assertIsNone(self.pull('2026-12-13T02:00Z', {'20261212': [fight('9', done=False)]})[0]); self.assertIsNone(self.pull('2026-12-13T02:00Z', {})[0])

    def test_the_row_says_its_total_is_rounds(self):
        r, _ = self.pull('2026-12-13T02:00Z', {'20261212': [fight('9', period=2, clock=150)]}); self.assertEqual(S.game_total(r), 1.5)


class RoundTotals(unittest.TestCase):
    NEW = dict(event_id='9', status='final', home_score=1, away_score=0, sport='mma', total_in='rounds', players=dict(_rounds=3.0))

    def test_new_rows_use_rounds_older_rows_and_other_sports_do_not_move(self):
        self.assertEqual([S.game_total(r) for r in (self.NEW, dict(self.NEW, players=json.dumps(dict(_rounds=1.2))), dict(self.NEW, players={}))], [3.0, 1.2, None])
        self.assertEqual([S.game_total(r) for r in (dict(self.NEW, total_in=None), dict(home_score=20, away_score=17))], [1, 37])

    def test_signal_grade(self):
        g = lambda r, m, side, line=None: (lambda s: SG.grade(m, side, line, *s) if s else None)(SG.score(r, m))
        self.assertEqual((g(self.NEW, 'total', 'over', 2.5), g(self.NEW, 'total', 'under', 2.5), g(self.NEW, 'ml', 'home')), ('W', 'L', 'W'))
        self.assertEqual((g(dict(self.NEW, players={}), 'total', 'over', 2.5), g(None, 'ml', 'home'), g(dict(home_score=20, away_score=17), 'total', 'over', 36.5)), (None, None, 'W'))

    def test_bet_log_grades_ufc_totals_from_rounds(self):
        """The grading block of bet_log.main(), run as written, on the row and on our own fill."""
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read(); from sharp import bet_log as BL
        a = src.index('    RES = {}\n    rp = '); b = src.index('    # correlation (Sean, 11/2)', a); c = src.index('    placed = []; unjoined = []', b); e = src.index('    # 12/23 (Sean, [bets tab soccer grade])', c)
        code = '\n'.join(l[4:] for l in (src[a:b] + src[c:e]).split('\n'))
        def run(res, side):
            d = tempfile.mkdtemp(); f = dict(id='f', event_id='9', sport='mma', market='total', side=side, line=2.5, price=.5, size=.25)
            open(os.path.join(d, 'results.jsonl'), 'w').write(json.dumps(res) + '\n'); open(os.path.join(d, 'placed.jsonl'), 'w').write(json.dumps(f) + '\n')
            bets = [dict(id='w', event_id='9', sport='mma', market='total', side=side, line=2.5, won=None)]; ns = dict(vars(BL), SD=d, bets=bets); exec(code, ns); return bets[0]['won'], ns['placed'][0]['won']
        self.assertEqual((run(self.NEW, 'over'), run(self.NEW, 'under'), run(dict(self.NEW, players={}), 'over')), ((1, 1), (0, 0), (None, None)))
        self.assertEqual(run(dict(self.NEW, players=dict(_rounds=2.49)), 'over'), (0, 0))      # seconds short of the line is a loss, not a push (Pereira v Pavlovich, 1.49 on 1.5)


class Backfill(unittest.TestCase):
    def test_only_adds_missing_fights(self):
        d = tempfile.mkdtemp(); [os.makedirs(os.path.join(d, 'data', x)) for x in ('state', 'mma')]; p = os.path.join(d, 'data/state/results.jsonl'); old = '{"event_id": "1", "status": "final", "home_score": 1}\n{"event_id":"g","status":"postponed"}'
        open(p, 'w').write(old); json.dump({k: dict(start=s, away='A', home='B') for k, s in (('1', '2026-12-01T00:00Z'), ('2', '2026-12-13T02:00Z'), ('3', '2026-12-13T02:00Z'), ('4', '2026-12-26T08:00Z'))}, open(os.path.join(d, 'data/mma/schedule.json'), 'w'))
        asked = []; row = dict(event_id='2', status='final', home_score=0, away_score=1, players=dict(_rounds=3.0)); pull = lambda k: (asked.append(k), row if k == '2' else None)[1]; now = dt.datetime(2026, 12, 26, 9, tzinfo=dt.timezone.utc)
        BF.main(False, d, pull, now); self.assertEqual((open(p).read(), asked), (old, ['2', '3']))                     # dry run writes nothing
        BF.main(True, d, pull, now); t = open(p).read(); self.assertTrue(t.startswith(old + '\n')); self.assertEqual([json.loads(l)['event_id'] for l in t.splitlines()], ['1', 'g', '2'])
        BF.main(True, d, pull, now); self.assertEqual(open(p).read(), t)                                               # a second run adds nothing


if __name__ == '__main__':
    unittest.main()

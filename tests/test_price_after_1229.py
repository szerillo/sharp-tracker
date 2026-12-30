"""12/29: the book price exactly 5 minutes after a game-line flag (sharp/price_after.py), how it lands in a row's px (book_filter.with_after / carry),
and the one book selector on the tennis block and on rows labelled test. No network: the Odds API is a fake.
Run: python3 -m unittest tests.test_price_after_1229"""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)
from sharp import price_after as PA, book_filter as BF, nba_unders as NU
NODE = shutil.which('node') or (os.path.expanduser('~/.openclaw/tools/node/bin/node') if os.path.exists(os.path.expanduser('~/.openclaw/tools/node/bin/node')) else None)
PAGE = open(os.path.join(ROOT, 'index.html')).read()
T0 = PA.ts('2026-12-29T20:00:00Z'); F = '2026-12-29T20:00:00Z'; ST = '2026-12-30T00:00Z'
SCHED = {'1': ('nba', 'LA Clippers', 'Miami Heat', ST), '2': ('cbb', 'Duke Blue Devils', 'Wake Forest Demon Deacons', ST)}


def book(k, *markets): return dict(key=k, markets=[dict(key=m, outcomes=o) for m, o in markets])
O = lambda n, p, pt=None, d=None: dict(name=n, price=p, **({'point': pt} if pt is not None else {}), **({'description': d} if d else {}))
GAME = dict(id='g', commence_time='2026-12-30T00:10:00Z', home_team='Los Angeles Clippers', away_team='Miami Heat', bookmakers=[
    book('draftkings', ('h2h', [O('Los Angeles Clippers', 1.5), O('Miami Heat', 2.7)]), ('spreads', [O('Los Angeles Clippers', 1.91, -4.5), O('Miami Heat', 1.91, 4.5)]), ('totals', [O('Over', 1.9, 220.5), O('Under', 1.92, 220.5)])),
    book('fanduel', ('h2h', [O('Los Angeles Clippers', 1.55), O('Miami Heat', 2.6)]), ('spreads', [O('Los Angeles Clippers', 1.95, -5), O('Miami Heat', 1.87, 5)])),
    book('pinnacle', ('h2h', [O('Los Angeles Clippers', 1.6), O('Miami Heat', 2.5)]))])


def flag(market='ml', side='home', line=None, ev='1', t0=T0, **k): return dict(sport=None, event_id=ev, market=market, side=side, line=line, flagged=PA.iso(t0), start=ST, **k)


class Read(unittest.TestCase):
    def due(self, r, now=T0 + 60): return PA.due([r], SCHED, now)

    def test_which_flags_are_read(self):
        self.assertEqual(self.due(flag())[0]['sport'], 'nba')
        self.assertEqual(self.due(flag(), T0 + 601), [])                      # flagged by another job long ago: that job read it
        self.assertEqual(self.due(flag(), T0 - 5), [])
        self.assertEqual(self.due(flag(ev='99')), [])                         # not a game we can name (soccer, tennis, UFC)
        self.assertEqual(self.due(flag('prop_threes', 'under', 2.5)), [])
        self.assertEqual(self.due(dict(flag(), start='2026-12-29T20:04:00Z')), [])      # starts before the five minutes are up
        self.assertEqual(self.due(dict(flag('spread'), line=None)), [])

    def test_a_team_name_becomes_a_side(self):
        s = lambda pick, ev: [x['side'] for x in self.due(flag(side=None, ev=ev, pick=pick))]
        self.assertEqual(s('Miami Heat', '1'), ['away']); self.assertEqual(s('Duke', '2'), ['home']); self.assertEqual(s('Kansas', '2'), []); self.assertEqual(s('', '2'), [])

    def test_exact_side_and_number(self):
        q = lambda m, s, l=None: PA.quote(GAME, dict(flag(m, s, l)))
        self.assertEqual(q('ml', 'home'), {'DK': 0.6667, 'FD': 0.6452})        # Pinnacle is never a book you can bet
        self.assertEqual(q('spread', 'home', -4.5), {'DK': 0.5236})            # FanDuel hangs -5: not this bet
        self.assertEqual(q('spread', 'away', 4.5), {'DK': 0.5236}); self.assertEqual(q('spread', 'away', -4.5), {})
        self.assertEqual(q('total', 'under', 220.5), {'DK': 0.5208})
        tt = dict(GAME, bookmakers=[book('fanduel', ('team_totals', [O('Under', 2.0, 110.5, 'Miami Heat'), O('Under', 1.8, 110.5, 'Los Angeles Clippers')]))])
        self.assertEqual(PA.quote(tt, dict(flag('tt_away', 'under', 110.5))), {'FD': 0.5})

    def go(self, flags, fetch, now=T0 + 30, log=(), refresh=lambda: None):
        clock = [now]; slept = []
        def sleep(s): slept.append(s); clock[0] += s
        with tempfile.TemporaryDirectory() as d:
            lg = os.path.join(d, 'log.jsonl'); open(lg, 'w').writelines(json.dumps(x) + '\n' for x in log)
            rc = PA.run(PA.due(flags, SCHED, now), 'K', lambda: clock[0], sleep, fetch, refresh, lg, 'r1'); new = PA.jsonl(lg)[len(log):]
        return rc, [x for x in new if 'by' in x], [x['credits'] for x in new if x['key'].startswith('call|')], slept

    def test_one_call_a_sport_five_minutes_after(self):
        urls = []
        def fetch(u): urls.append(u); return [GAME], 3
        rc, out, calls, slept = self.go([flag(), flag('spread', 'home', -4.5), flag('total', 'under', 219.5)], fetch)
        self.assertEqual((rc, len(urls), calls, slept), (0, 1, [3], [270])); self.assertIn('basketball_nba/odds', urls[0]); self.assertIn('draftkings,fanduel,williamhill_us', urls[0])
        self.assertEqual([(x['lag_s'], x['by']) for x in out], [(300, {'DK': 0.6667, 'FD': 0.6452}), (300, {'DK': 0.5236}), (300, {})]); self.assertEqual(out[2]['read'], ['Caesars', 'DK', 'FD'])

    def test_every_call_counts(self):
        self.assertEqual(self.go([flag()], lambda u: ([], 3))[:3], (0, [], [3]))                       # no such game at the books
        def boom(u): raise RuntimeError('Odds API read failed: HTTP 500')
        self.assertEqual(self.go([flag()], boom)[:3], (1, [], [3]))                                    # failed: counted at its full price
        late = iter([T0 + 700] * 9); out, calls, bad = PA.pull(PA.due([flag()], SCHED, T0 + 1), 'K', lambda u: ([GAME], 3), lambda: next(late))
        self.assertEqual((out, [c['credits'] for c in calls], bad), ([], [3], []))                     # too late: not kept, counted

    def test_never_twice_and_never_past_the_day_stop(self):
        k = PA.key('1', 'ml', 'home', None, F); no = lambda u: self.fail('no read expected')
        self.assertEqual(self.go([flag()], no, log=[dict(key=k, t=F)])[:3], (0, [], []))
        self.assertEqual(self.go([flag()], no, log=[dict(key='call|x', t=F, credits=PA.DAY_CAP - 2)])[:3], (1, [], []))
        self.assertEqual(PA.run([{'key': 'junk'}, 'x'], 'K', lambda: T0, None, no, log=os.path.join(tempfile.gettempdir(), 'pa_none.jsonl')), 0)

    def test_the_first_read_makes_its_own_folder(self):
        with tempfile.TemporaryDirectory() as d:                              # 12/30: on GitHub data/state did not exist, so the first four reads were lost
            lg = os.path.join(d, 'data', 'state', 'price_after.jsonl')
            self.assertEqual(PA.run([], 'K', log=lg), 0); self.assertTrue(os.path.isdir(os.path.dirname(lg)))

    def test_the_key_is_never_in_an_error(self):
        with mock.patch('urllib.request.urlopen', side_effect=OSError('https://x?apiKey=SECRET')), mock.patch('time.sleep'):
            with self.assertRaises(RuntimeError) as e: PA.get('https://x?apiKey=SECRET')
        self.assertNotIn('SECRET', str(e.exception))


class NoFlagWaits(unittest.TestCase):
    """A flag is saved and pushed exactly as before the read existed: the flagging job starts it in the background and never looks back."""
    JOBS = {'tracker': ('fills', 'watch'), 'signals': ('fills', 'curve'), 'prices_fast': ('sharp',)}
    def yml(self, f): return open(os.path.join(ROOT, '.github', 'workflows', f + '.yml')).read()

    def test_the_flagging_jobs_only_start_it(self):
        for f, srcs in self.JOBS.items():
            y = self.yml(f); self.assertEqual(y.count('sharp/price_after.py'), len(srcs) + (f == 'prices_fast'), f)      # + its comment
            for s in srcs: self.assertIn(f'(python3 sharp/price_after.py ask {s} > /tmp/price_after_{s}.log 2>&1 &)', y)
            self.assertNotIn('price_after.jsonl', y); self.assertNotIn('PRICE_AFTER_KEY', y); self.assertIn('actions: write', y)
        y = self.yml('price_after'); self.assertNotIn('concurrency:', y); self.assertIn('PRICE_AFTER_KEY', y); self.assertNotIn('${{ inputs.flags }}', y.split('run: |')[1])

    def test_timing_a_hanging_read_costs_the_job_nothing(self):
        """The real line of the prices job, with a price_after that hangs for 20 seconds: the step that pushes the flag starts at once."""
        import time
        line = next(l for l in self.yml('prices_fast').splitlines() if 'sharp_live.py' in l).strip().replace('${{ matrix.group }}', 'trades') + '\n fi'
        with tempfile.TemporaryDirectory() as d:
            fake = os.path.join(d, 'python3'); mark = os.path.join(d, 'hung')
            open(fake, 'w').write(f'#!/bin/bash\ncase "$1" in *price_after.py) echo $$ > {mark}; exec sleep 20;; esac\n'); os.chmod(fake, 0o755)
            t = time.time(); p = subprocess.run(['bash', '-ec', line], env=dict(os.environ, PATH=d + ':' + os.environ['PATH']), capture_output=True, text=True, timeout=15); took = time.time() - t
            for _ in range(40):
                if os.path.exists(mark) and open(mark).read().strip(): break
                time.sleep(0.05)
            pid = int(open(mark).read()); os.kill(pid, 0); os.kill(pid, 9)      # it was still hanging when the job had moved on
        self.assertEqual(p.returncode, 0, p.stderr); self.assertLess(took, 3)

    def test_ask_sends_the_flags_and_writes_nothing(self):
        sent = []
        with mock.patch.object(PA, 'rows_of', lambda s: [flag()]), mock.patch.object(PA, 'schedules', lambda: SCHED), mock.patch.dict(os.environ, {'NTFY_TOPIC': ''}):
            self.assertEqual(PA.ask('sharp', 'T', 'o/r', sent.append, lambda: T0 + 9), 0)
            def boom(b): raise OSError('Bearer T')
            with mock.patch('builtins.print') as pr: self.assertEqual(PA.ask('sharp', 'T', 'o/r', boom, lambda: T0 + 9), 1)
            self.assertNotIn('Bearer', str(pr.call_args_list))
            self.assertEqual(PA.ask('sharp', 'T', 'o/r', sent.append, lambda: T0 + 900), 0)
        self.assertEqual(len(sent), 1); self.assertEqual(sent[0]['ref'], 'main'); L = json.loads(sent[0]['inputs']['flags']); self.assertEqual([x['key'] for x in L], [PA.key('1', 'ml', 'home', None, F)])


class FilteredRecord(unittest.TestCase):
    """Worked by hand. Flag .50 at DraftKings, bet-to .53. FanDuel .58 = past it: out. FanDuel .52 = in, a win pays .48/.52 -> +1.00 (favourite, to win 1)."""
    R = lambda self, fd: dict(price=0.5, venue='DK', won=1, flagged=F, px=dict(flag=dict(t=F, by={'DK': 0.5, 'FD': fd}, read=['DK', 'FD'])))

    def test_past_the_bet_to_is_left_out_like_on_the_board(self):
        o = BF.record([self.R(0.58), self.R(0.52), self.R(0.53)], ['FD']); self.assertEqual((o['graded'], o['past'], o['units']), (2, 1, 2.0))
        self.assertEqual(BF.quote(self.R(0.58), ['FD'])['block'], 'past the bet-to at your books'); self.assertEqual(BF.record([self.R(0.58)], ['DK'])['graded'], 1)

    @unittest.skipUnless(NODE, 'node not installed')
    def test_the_page_does_the_same(self):
        js = "const B=require(process.argv[1]),R=JSON.parse(process.argv[2]);console.log(JSON.stringify([B.view(R,['FD']).length,B.record(R,['FD']).past,B.leftOut(R,['FD']).past,B.view(R,B.ALL)===R]))"
        p = subprocess.run([NODE, '-e', js, os.path.join(ROOT, 'portal', 'book_filter.js'), json.dumps([self.R(0.58), self.R(0.52)])], capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(p.stdout), [1, 1, 1, True], p.stderr); self.assertIn("20 minutes up to the flag", PAGE); self.assertIn('BookFilter.counted(b, window._bf)', PAGE)

    def test_only_a_read_in_the_twenty_minutes_up_to_the_flag(self):
        for age, ok in ((0, True), (1200, True), (1201, False), (-1, False), (-60, False)):
            m = BF.moments({'FD': [(T0 - age, 0.5)], 'DK': [(T0, 0.51)]}, T0, T0 + 9000)['flag']; self.assertEqual('FD' in m['by'], ok, age); self.assertIn('FD', m['read'])


class IntoTheRow(unittest.TestCase):
    TAPE = dict(flag=dict(t='f', by={'DK': 0.5}, read=['DK', 'FD']), p5=dict(t='late', by={'DK': 0.55, 'FD': 0.5, 'Novig': 0.51}, read=['Caesars', 'DK', 'FD', 'Kalshi', 'Novig']))
    AFTER = dict(t='exact', by={'DK': 0.52}, read=['Caesars', 'DK', 'FD'])

    def test_the_exact_read_replaces_the_books_and_keeps_the_exchanges(self):
        x = BF.with_after(self.TAPE, self.AFTER)
        self.assertEqual(x['p5'], dict(t='exact', by={'Novig': 0.51, 'DK': 0.52}, read=['Caesars', 'DK', 'FD', 'Kalshi', 'Novig'])); self.assertEqual(x['flag'], self.TAPE['flag'])
        self.assertIs(BF.with_after(self.TAPE, None), self.TAPE); self.assertEqual(BF.with_after(None, self.AFTER)['p5']['by'], {'DK': 0.52})

    def test_a_build_without_the_tape_keeps_the_last_prices(self):
        self.assertEqual(BF.carry(self.TAPE, None), self.TAPE); self.assertIsNone(BF.carry(None, None))
        x = BF.carry(self.TAPE, {'p5': self.AFTER})
        self.assertEqual(x['flag'], self.TAPE['flag']); self.assertEqual(x['p5']['by'], {'Novig': 0.51, 'DK': 0.52})      # FanDuel was looked at and had no line

    def test_the_join_is_exact(self):
        self.assertEqual(PA.key('1', 'spread', 'home', -4.5, F), PA.key('1', 'spread', 'home', -4.5, F)); self.assertEqual(PA.key('1', 'total', 'over', 220, F), PA.key('1', 'total', 'over', 220.0, F))
        self.assertNotEqual(PA.key('1', 'spread', 'home', -4.5, F), PA.key('1', 'spread', 'home', -5, F))
        src = open(os.path.join(ROOT, 'sharp', 'bet_log.py')).read(); self.assertIn('BF.with_after(', src); self.assertIn("BF.carry(o['px'], b.get('px'))", src)


T_ROW = dict(id='t:1', sport='tennis', src='tennis', cat='tennis', rule='tennis_fs_fav', event_id='e', market='1s_ml', side='home', start='2026-12-31T00:00:00Z', venue='Novig', price=0.6, won=None, lane_tier='live', tour_level='ATP main', size=0.25, board_status='bet', bet='A set 1', game='A vs B')
P_ROW = dict(T_ROW, id='tv:1', rule='tennis_serve_dog', cat='paper P', lane_tier='paper', board_status='paper', price=0.45, venue='Kalshi')
TEST = dict(id='pbu:1', sport='nba', src='paper', cat='paper P', rule='nba_unders_bol', event_id='1', market='prop_points', side='under', line=20.5, start='2026-12-31T00:00:00Z', venue='FD', price=0.5, won=None, size=0, board_status='probe', board_why='test lane', bet='X under 20.5 points (test)', game='A @ B',
            px=dict(flag=dict(t=F, by={'FD': 0.5, 'Caesars': 0.52}, read=['Caesars', 'FD'])))
JS = """const I=JSON.parse(require('fs').readFileSync(0,'utf8'));const A=require(process.argv[2]),B=require(process.argv[3]);
const tf=new Function(I.src+';return tennisFlags;')(),tc=new Function(I.call+';return tennisCall;')(),now=Date.parse('2026-12-29T20:10:00Z'),out={};
for(const [n,ch] of Object.entries(I.sets)){const all=B.isAll(ch),rows=B.view(I.rows,ch),BL={rows,record_lanes:{live:['tennis_fs_fav']}};
 const M=A.build({BL,PL:{rows:[]},CV:{rows:[]},EX:[],now,skipped:new Set(),tennisPaused:true,books:all?null:ch});
 out[n]={tb:tf(rows,{verdict:r=>({verdict:r.board_status==='bet'?'BET':'PAPER'}),reasonWords:()=>''},{},now).rows.map(x=>[x.id,x.state,x.size,x.p,x.venue,x.off,x.books_off]),
  call:tc({main_draw:true,level_name:'ATP main'},'tennis_fs_fav',rows.find(r=>r.id==='t:1'),['tennis_fs_fav']).text,
  test:Object.values(M.notbet).flatMap(o=>Object.values(o)).flatMap(g=>g.rows).filter(x=>x.id==='pbu:1').map(x=>[x.price,x.venue,!!x.no_book,!!x.books_off,x.flag_venue||null]), acts:Object.values(M.act).flat().map(x=>x.id)};}
console.log(JSON.stringify(out))"""


@unittest.skipUnless(NODE, 'node not installed')
class Selector(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cut = lambda t: re.search(rf'// <{t}>\n(.*?)// </{t}>', PAGE, re.S).group(1)
        sets = dict(all=list(BF.ALL), fd=['FD'], czr=['Caesars'], exch=list(BF.EXCHANGES), none=[])
        with tempfile.TemporaryDirectory() as d:
            js = os.path.join(d, 'r.js'); open(js, 'w').write(JS)
            p = subprocess.run([NODE, js, os.path.join(ROOT, 'portal', 'act_now.js'), os.path.join(ROOT, 'portal', 'book_filter.js')], input=json.dumps(dict(src=cut('tennis-call') + cut('tennis-board'), call=cut('tennis-call'), rows=[T_ROW, P_ROW, TEST], sets=sets)), capture_output=True, text=True, timeout=60)
        assert p.returncode == 0, p.stderr[-900:]
        cls.o = json.loads(p.stdout)

    def test_every_book_on_is_the_block_as_built(self):
        self.assertEqual(self.o['all']['tb'], [['t:1', 'LIVE', 0.25, 0.6, 'Novig', '', False], ['tv:1', 'PAPER', None, 0.45, 'Kalshi', '', False]])
        self.assertEqual(self.o['all']['test'], [[0.5, 'FD', False, False, None]]); self.assertIn('0.25u', self.o['all']['call'])

    def test_fanduel_only(self):
        self.assertEqual(self.o['fd']['tb'], [['t:1', 'NO BET', None, 0.6, 'Novig', 'no price at your books', True], ['tv:1', 'PAPER', None, 0.45, 'Kalshi', 'no price at your books', False]])
        self.assertEqual(self.o['fd']['call'], 'PASS, no price recorded at your books'); self.assertEqual(self.o['fd']['test'], [[0.5, 'FD', False, False, 'FD']]); self.assertNotIn('t:1', self.o['fd']['acts'])

    def test_a_test_row_shows_the_readers_book_and_is_never_a_bet(self):
        self.assertEqual(self.o['czr']['test'], [[0.52, 'Caesars', False, False, 'FD']]); self.assertEqual(self.o['exch']['test'], [[0.5, 'FD', True, False, 'FD']])
        for k in self.o: self.assertNotIn('pbu:1', self.o[k]['acts'])

    def test_exchanges_only_and_nothing(self):
        self.assertEqual(self.o['exch']['tb'][0], ['t:1', 'LIVE', 0.25, 0.6, 'Novig', '', False]); self.assertTrue(all(x[5] for x in self.o['none']['tb'])); self.assertEqual(self.o['none']['acts'], [])

    def test_the_test_lane_stores_both_books(self):
        r = dict(key='pbu:1:x.points', state='confirmed', price2=2.0, event_id='1', game='A @ B', start=F, stat=next(iter(NU.STAT.values())), line=20.5, t2=F, book='FanDuel', player='X', quotes2={'betonlineag': [1.9, 1.9], 'fanduel': [1.8, 2.0], 'williamhill_us': [1.9, 1.92]})
        with mock.patch.object(NU, 'load', lambda p: {r['key']: r}): px = NU.bet_rows()[0]['px']
        self.assertEqual(px['flag'], dict(t=F, by={'FD': 0.5, 'Caesars': 0.5208}, read=['Caesars', 'FD']))


if __name__ == '__main__': unittest.main()

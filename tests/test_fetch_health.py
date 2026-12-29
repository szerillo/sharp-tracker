"""12/3: a blocked ESPN feed must fail the job and alert, while a normal empty slate must not (sharp/fetch_health.py).
Recorded responses are served from a local HTTP server; the real sitecustomize hook records them in a child process, as in Actions.
Run: python3 -m unittest tests.test_fetch_health"""
import http.server, json, os, subprocess, sys, tempfile, threading, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, 'sharp'))
from sharp import fetch_health as FH

FIXTURES = {   # path -> (status, content-type, body): what ESPN sends in each case
    '/blocked': (403, 'text/html', b'<html><body>Access Denied</body></html>'),
    '/challenge': (200, 'text/html', b'<html><title>Just a moment...</title></html>'),
    '/empty_slate': (200, 'application/json', json.dumps({'leagues': [{'id': '46'}], 'events': []}).encode()),   # an off-day scoreboard
    '/slate': (200, 'application/json', json.dumps({'events': [{'id': '401'}]}).encode()),
    '/zero': (200, 'application/json', b''),
}


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        st, ct, body = FIXTURES[self.path.split('?')[0]]
        self.send_response(st); self.send_header('Content-Type', ct); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass


CHILD = r'''
import json, sys, time, urllib.request
def g(u, tries=3):                         # the fetchers' own pattern: retry, then treat failure as "no data"
    for i in range(tries):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'x'}), timeout=5))
        except Exception: pass
    return {}
for u in sys.argv[1:]: g(u)
'''


class FetchHealth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        cls.base = f'http://127.0.0.1:{cls.srv.server_address[1]}'

    @classmethod
    def tearDownClass(cls): cls.srv.shutdown()

    def run_job(self, paths, job='tracker'):
        d = tempfile.mkdtemp(); log = os.path.join(d, 'log.jsonl')
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, 'tools', 'fetch_health'), FETCH_HEALTH_LOG=log, FETCH_HEALTH_EXTRA_HOSTS='127.0.0.1=ESPN')
        subprocess.run([sys.executable, '-c', CHILD] + [self.base + p for p in paths], env=env, check=True, timeout=60)
        with mock.patch.dict(os.environ, {'FETCH_HEALTH_LOG': log}):
            doc = FH.gate(job, path=log, now='2026-12-05T18:00:00Z', out_dir=d)
        return doc, self.check_rc(d, job), d

    def check_rc(self, d, job):
        with mock.patch.object(FH, 'SD', d), mock.patch.object(sys, 'argv', ['fetch_health', 'check', '--job', job]):
            return FH.main()

    def test_block_fails_the_job_and_alerts(self):
        doc, rc, d = self.run_job(['/blocked?dates=20261205'] * 3)          # 3 scoreboard pulls x 3 tries, all 403
        s = doc['sources']['ESPN']
        self.assertEqual((s['requests'], s['failed'], s['failing']), (9, 9, True))
        self.assertEqual(s['outcomes'], {'blocked': 9})
        self.assertEqual(rc, 1)                                             # the job's last step goes red
        lines = FH.audit_lines(d)
        self.assertTrue(lines and lines[0].startswith('ESPN data stale since 2026-12-05 18:00 UTC'), lines)
        # the board audit turns it into a red check and posts the phone alert (ntfy) on the first failing run
        import audit as AU
        _real_load = AU.load   # 12/10: the previous audit is the live board's; if it already lists a failing feed, no 'new' alert fires (test must not read live state)
        sent = []
        with mock.patch.object(AU, 'SD', d), mock.patch.object(AU, 'OUT', os.path.join(d, 'audit.json')), \
             mock.patch.dict(os.environ, {'NTFY_TOPIC': 'test-topic'}), \
             mock.patch.object(AU, 'load', side_effect=lambda p, default=None: default if p == 'data/state/audit.json' else _real_load(p, default)), \
             mock.patch.object(AU.urllib.request, 'urlopen', side_effect=lambda req, timeout=None: sent.append(req)), \
             mock.patch.dict(sys.modules, {'ledger_watch': __import__('types').SimpleNamespace(check=lambda: {})}):   # the audit's other writers stay out of the repo
            AU.main()
        out = json.load(open(os.path.join(d, 'audit.json')))
        feed = [c for c in out['checks'] if c['name'] == 'outside data feeds'][0]
        self.assertFalse(feed['ok']); self.assertEqual(feed['level'], 'error')
        self.assertTrue(any(b'ESPN data stale since' in (r.data or b'') for r in sent), 'no ntfy alert sent')

    def test_challenge_page_and_empty_body_count_as_failures(self):
        doc, rc, _ = self.run_job(['/challenge'] * 2 + ['/zero'] * 2)
        self.assertTrue(doc['sources']['ESPN']['failing']); self.assertEqual(rc, 1)
        self.assertEqual(doc['sources']['ESPN']['outcomes'], {'not_json': 6, 'empty': 6})

    def test_empty_slate_is_not_a_failure(self):
        doc, rc, d = self.run_job(['/empty_slate?dates=20261224'] * 6)      # an off-day: 200 + valid JSON with no events
        s = doc['sources']['ESPN']
        self.assertEqual((s['requests'], s['failed'], s['failing']), (6, 0, False))
        self.assertEqual(rc, 0); self.assertEqual(FH.audit_lines(d), [])

    def test_a_few_errors_in_a_normal_run_do_not_trip_it(self):
        doc, rc, _ = self.run_job(['/slate'] * 8 + ['/blocked'])            # 8 good pulls, one 403 retried 3 times: 3 of 11 failed
        self.assertFalse(doc['sources']['ESPN']['failing']); self.assertEqual(rc, 0)

    def test_recovery_clears_stale_since(self):
        _, _, d = self.run_job(['/blocked'] * 2)
        log = os.path.join(d, 'ok.jsonl')
        FH.write(dict(t=0, src='ESPN', status=200, out='ok'), log)
        doc = FH.gate('tracker', path=log, now='2026-12-05T19:00:00Z', out_dir=d)
        self.assertFalse(doc['sources']['ESPN']['failing']); self.assertIsNone(doc['sources']['ESPN']['stale_since'])

    def test_watched_hosts(self):
        self.assertEqual(FH.source('https://site.api.espn.com/apis/site/v2/sports/hockey/nhl/scoreboard?dates=1'), 'ESPN')
        self.assertEqual(FH.source('https://guest.api.arcadia.pinnacle.com/0.1/leagues/487/matchups'), 'Pinnacle')
        self.assertEqual(FH.source('https://api.actionnetwork.com/web/v2/scoreboard/nba'), 'Action Network')
        self.assertIsNone(FH.source('https://api.elections.kalshi.com/trade-api/v2/markets'))
        self.assertIsNone(FH.source('https://notespn.com/x'))

    def test_workflows_wire_the_gate(self):
        for wf in ('tracker.yml', 'signals.yml', 'prices.yml'):
            y = open(os.path.join(ROOT, '.github', 'workflows', wf)).read()
            self.assertIn('PYTHONPATH: ${{ github.workspace }}/tools/fetch_health', y, wf)
            self.assertIn('python3 -m sharp.fetch_health gate', y, wf)
            self.assertIn('python3 -m sharp.fetch_health check', y, wf)


if __name__ == '__main__':
    unittest.main()

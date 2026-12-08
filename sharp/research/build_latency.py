#!/usr/bin/env python3
"""Build latency from the existing Actions run history (12/8, branch fable-apply-1208). Measurement only: changes no schedule.

Fetches the last N completed runs of each workflow (GitHub REST API, public repo, no token needed), reads every job's step start / end
times, and prints p50 / p95 of: queue wait (run created -> job started), each step, the whole job, and the spacing between run starts.
Usage: python3 sharp/research/build_latency.py OUT_RAW.json N workflow.yml [workflow.yml ...]     (fetch, saves raw step times)
       python3 sharp/research/build_latency.py --from OUT_RAW.json OUT.json OUT.md                 (summarize a saved fetch; offline)"""
import collections, datetime as dt, json, sys, urllib.request

API = 'https://api.github.com/repos/szerillo/sharp-tracker/actions'


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'Accept': 'application/vnd.github+json', 'User-Agent': 'sharp-tracker'}), timeout=60) as r: return json.load(r)


def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00'))


def fetch(n, wfs):
    out = {}
    for wf in wfs:
        runs = []
        for page in range(1, 4):
            R = get(f'{API}/workflows/{wf}/runs?status=completed&per_page=100&page={page}')['workflow_runs']
            runs += [r for r in R if r['conclusion'] == 'success']
            if len(runs) >= n or not R: break
        rows = []
        for r in runs[:n]:
            for j in get(f"{API}/runs/{r['id']}/jobs")['jobs']:
                if not j.get('started_at') or not j.get('completed_at'): continue
                rows.append(dict(run=r['id'], created=r['created_at'], event=r['event'], job=j['name'], started=j['started_at'], completed=j['completed_at'],
                                 steps=[dict(name=s['name'], started=s.get('started_at'), completed=s.get('completed_at'), conclusion=s.get('conclusion')) for s in j.get('steps') or []]))
        out[wf] = rows
    return out


def q(v, p):
    v = sorted(v); return round(v[min(len(v) - 1, int(p * len(v)))], 2) if v else None


def summarize(raw):
    res = {}
    for wf, rows in raw.items():
        jobs = collections.defaultdict(list)
        for r in rows: jobs[r['job'].split(' (')[0]].append(r)
        for jn, R in jobs.items():
            st = collections.defaultdict(list)
            for r in R:
                for s in r['steps']:
                    if s['started'] and s['completed'] and s['conclusion'] in ('success', 'failure'):
                        st[s['name']].append((ts(s['completed']) - ts(s['started'])).total_seconds() / 60)
            wait = [(ts(r['started']) - ts(r['created'])).total_seconds() / 60 for r in R]
            tot = [(ts(r['completed']) - ts(r['started'])).total_seconds() / 60 for r in R]
            starts = sorted(ts(r['created']) for r in R); gap = [(b - a).total_seconds() / 60 for a, b in zip(starts, starts[1:])]
            res[f'{wf} / {jn}'] = dict(runs=len(R), first=min(r['created'] for r in R), last=max(r['created'] for r in R), queue_wait_p50=q(wait, .5), queue_wait_p95=q(wait, .95),
                                       job_p50=q(tot, .5), job_p95=q(tot, .95), run_spacing_p50=q(gap, .5), run_spacing_p95=q(gap, .95),
                                       steps=sorted(([k, len(v), q(v, .5), q(v, .95), round(sum(v) / len(v), 2)] for k, v in st.items()), key=lambda x: -(x[4] or 0)))
    return res


def md(res):
    L = []
    for k, s in res.items():
        L += [f"### {k}", '', f"{s['runs']} successful runs, {s['first']} to {s['last']}. Queue wait p50 {s['queue_wait_p50']} / p95 {s['queue_wait_p95']} min; "
              f"job p50 {s['job_p50']} / p95 {s['job_p95']} min; spacing between runs p50 {s['run_spacing_p50']} / p95 {s['run_spacing_p95']} min.", '',
              '| Step | Runs | p50 min | p95 min | Mean min |', '|---|---|---|---|---|']
        L += [f'| {n} | {c} | {a} | {b} | {m} |' for n, c, a, b, m in s['steps'][:12]] + ['']
    return '\n'.join(L)


if __name__ == '__main__':
    if sys.argv[1] == '--from':
        raw = json.load(open(sys.argv[2])); res = summarize(raw)
        json.dump(res, open(sys.argv[3], 'w'), indent=1, sort_keys=True); open(sys.argv[4], 'w').write(md(res) + '\n'); print(md(res))
    else:
        json.dump(fetch(int(sys.argv[2]), sys.argv[3:]), open(sys.argv[1], 'w'), sort_keys=True); print('saved', sys.argv[1])

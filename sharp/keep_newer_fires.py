#!/usr/bin/env python3
"""The tracker job owns data/state/system_fires.json and system_fired.json. Run after `git pull --rebase` in another job's commit step:
if main holds a newer tracker build than this job's copy, put main's files back and amend this job's commit, so a rebase with -X theirs
can never lay an older build over a newer one (11/14: the signals job did that 40 seconds after the 9:40 AM tracker run). Same rule as
the pre-commit guard: this job's small late-pass edits are redone on its next run.
Usage: python3 sharp/keep_newer_fires.py [ref]   (default origin/main)"""
import json, subprocess, sys
REF = sys.argv[1] if len(sys.argv) > 1 else 'origin/main'
SETS = [['data/state/system_fires.json', 'data/state/system_fired.json'],      # the first file of a set carries its build time
        ['data/state/bet_log.json', 'data/state/against_panel.json', 'data/state/lapsed_fills.json']]      # 12/28: the board job owns these (Dec 27, 8:28 PM: the signals job put an older board back)
def built(txt):
    try: return json.loads(txt).get('built') or ''
    except Exception: return ''
def show(path): return subprocess.run(['git', 'show', f'{REF}:{path}'], capture_output=True, text=True).stdout
def main():
    kept = []
    for F in SETS:
        try: local = open(F[0]).read()
        except Exception: local = ''
        remote = show(F[0])
        if built(remote) > built(local):
            print(f"[keep_newer_fires] {REF} has {F[0]} built {built(remote)}, this job has {built(local)}: keeping {REF}'s")
            kept += [f for f in F if show(f)]
    if not kept: return
    subprocess.run(['git', 'checkout', '-q', REF, '--'] + kept); subprocess.run(['git', 'add'] + kept)
    if subprocess.run(['git', 'diff', '--cached', '--quiet']).returncode != 0: subprocess.run(['git', 'commit', '-q', '--amend', '--no-edit'])
if __name__ == '__main__': main()

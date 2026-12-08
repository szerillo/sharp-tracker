"""Which no-vig closes research reads (12/8, branch fable-apply-1208).

bet_log's no-vig close is Pinnacle when Pinnacle has the market, else the Novig mid (Tape.novig_pin). On 12/8 41% of closes were Novig
mids, and they sit a median 3.25 pts off the Pinnacle closes file. Research scripts therefore read Pinnacle closes only, by default:
a row whose close is not Pinnacle keeps its result but loses nv_close / clv_nv / nv_src, so it is treated as having no close.
Pass --all-closes (or set RESEARCH_CLOSES=all) to use every close, as the 12/5 and 12/8 reports did."""
import os, sys

FLAG = '--all-closes'
CLOSE_FIELDS = ('nv_close', 'clv_nv', 'nv_src', 'close_source')


def all_closes(argv=None):
    """True when --all-closes was passed (the flag is removed from argv so positional arguments keep their places) or RESEARCH_CLOSES=all."""
    argv = sys.argv if argv is None else argv
    on = FLAG in argv
    while FLAG in argv: argv.remove(FLAG)
    return on or os.environ.get('RESEARCH_CLOSES') == 'all'


def source(r):
    """close_source as bet_log writes it from 12/8; derived from nv_src for rows built before that."""
    if r.get('close_source'): return r['close_source']
    if r.get('nv_close') is None: return None
    s = (r.get('nv_src') or '').lower()
    return 'pinnacle' if 'pinnacle' in s else 'novig_mid' if 'novig' in s else 'kalshi' if 'kalshi' in s else 'other' if s else None


def scrub(rows, use_all=False):
    """Rows for research: unchanged when use_all, else every non-Pinnacle close removed (copies; the input is not modified)."""
    if use_all: return rows
    out = []
    for r in rows:
        if r.get('nv_close') is None and r.get('clv_nv') is None: out.append(r); continue
        if source(r) == 'pinnacle': out.append(r); continue
        out.append({k: v for k, v in r.items() if k not in CLOSE_FIELDS})
    return out

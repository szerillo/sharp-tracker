"""How old a Pinnacle price really is (12/29, Sean via Kirk; workspace research/process/stale_pinnacle_1229).

Pinnacle's public address answers from a stored copy up to about 15 minutes old. The answer says how old in its `Age` header; nothing else
in it does (last-modified can say "now" on an old copy). Until 12/29 the loggers dropped the headers and stamped the read time.

  copy_age(headers)   seconds the copy had been stored when it was served. No Age header = 0 only when the cache says it went to the source for
                      this very request; anything else = None (unknown).
  at_ts(...)          the number saved on a tick as `age_s`: how old the price was at the tick's own `ts` (the run's start). A page read
                      later in the run than its copy was made is 0, never negative.

`ts` on a tick stays the read time: the move studies, the staleness windows and which rows flag all read it. The age decides one thing only:
whether a price may set a price limit (`limit_fair` on a bet_log row). Novig is held to the same 5 minutes: its public pages say they are stored for
15 seconds and served at most 15 more while a new one is fetched, so its age is the time since our read plus NOVIG_COPY_S (a little over, never under)."""
import datetime as dt

NOVIG_COPY_S = 30
MAX_S = 300                        # older than this, or unknown, never sets a price limit
FROM = '2026-12-30T15:31:00Z'      # flags from here carry limit_fair; set to the ship moment (INSTALL.md). Earlier flags are never touched
WENT_TO_SOURCE = ('MISS', 'EXPIRED', 'BYPASS', 'DYNAMIC')


def copy_age(headers):
    try:
        a = headers.get('Age')
        if a is None: return 0 if str(headers.get('CF-Cache-Status') or '').strip().upper() in WENT_TO_SOURCE else None
        a = int(str(a).strip()); return a if a >= 0 else None
    except Exception: return None


def at_ts(age, read_at, ts):
    """age = copy_age at read_at; ts = the moment stamped on the row. Both datetimes."""
    return None if age is None else max(0, round(age - (read_at - ts).total_seconds()))


def utc(): return dt.datetime.now(dt.timezone.utc)


def is_old(age_s): return age_s is None or not 0 <= age_s <= MAX_S


def limit_of(row):
    """The fair price a limit may use on a bet_log row: limit_fair's when the row carries it (its None means none), else fair_at_flag as before.
    Same rule in heavy_fav.fair_of on the Mac and limFair in index.html / portal/act_now.js."""
    lf = row.get('limit_fair')
    return lf.get('p') if isinstance(lf, dict) else row.get('fair_at_flag')

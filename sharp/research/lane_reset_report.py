#!/usr/bin/env python3
"""12/9 lane reset: the decision table. Every lane: before tier, after tier, n, ROI at our price, 95% CI, reason; the promote-list gate
(sharp/research/lane_stats.py promote_decision) for Sean's seven; the 'flag to Sean' list. sharp/lane_tiers.py LIVE_LANES must equal the
live set computed here (tests/test_lane_reset_1209.py checks it).

Records: every graded, not-excluded bet_log row of the lane, any category (paper and real together = the lane's paper record), ROI at our
price, flat 1u, 95% bootstrap CI resampling whole games. kalshi_nhl_flow is priced at the logged ask plus Kalshi fee where the row has one,
else the last trade plus the Kalshi taker fee (bet_log carries the last trade only). Real money = rows the board called 'bet' with units.
Sean's promote-list lanes also count the part 3 replay rows that carry a price. Tennis lanes are gated at the eligible tour levels (part 1).
Usage: python3 sharp/research/lane_reset_report.py BET_LOG SYSTEM_FIRES TENNIS_ROWS MISSED_FLAGS FLOW_PAPER NOW_ISO OUT.json OUT.md"""
import os, sys, json, collections, datetime as dt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(os.path.join(HERE, '..', '..')))
from sharp.research.lane_stats import record, fmt, promote_decision
from sharp import lane_tiers as LT

PROMOTE = [('NHL late Kalshi flow', 'kalshi_nhl_flow'), ('tennis 1st-set favourite', 'tennis_fs_fav'), ('tennis favourite vs bigger server', 'tennis_serve_fav'),
           ('NHL home bounce-back', 'nhl_bounce_home_ml'), ('NBA bad teams under', 'nba_badteams_under'), ('NBA 1H under vs over teams', 'nba_1h_under_hot_over'),
           ('fade the home dog (exchange)', 'xch_homedog_fade')]
ELIGIBLE_TENNIS = ('ATP main',)
REC_N = 10; REC_MID = -5.0      # 'recommend paper': a live lane with 10+ graded rows whose 95% CI midpoint is -5% or lower


def graded(L): return [r for r in L if r.get('won') in (0, 1, 0.5) and not r.get('excluded')]


def main(argv):
    blp, sfp, trp, mfp, flp, now_iso, oj, om = argv[:8]
    D = json.load(open(blp)); B = D['rows']; now = now_iso
    SF = {k: (v.get('evidence') or {}).get('tier') for k, v in json.load(open(sfp))['rules'].items()}
    TL = {r['id']: r for r in json.load(open(trp))}
    MF = json.load(open(mfp))['rules']
    FL = {}
    for l in open(flp):
        p = json.loads(l); FL[f"kf:{p['event_id']}:{p['market']}:{p.get('line')}"] = p.get('ask_fee') or round(p['price'] + 0.07 * p['price'] * (1 - p['price']), 4)
    G = collections.defaultdict(list)
    for b in B:
        l_ = LT.lane_of(b)
        if l_: G[l_].append(b)
    for k in SF: G.setdefault(k, [])
    since14 = (dt.datetime.fromisoformat(now.replace('Z', '+00:00')) - dt.timedelta(days=14)).strftime('%Y-%m-%dT%H:%M:%SZ')

    def before(lane, L):
        if SF.get(lane): return 'live' if SF[lane] in ('A', 'B', 'C') else 'paper', f"tier {SF[lane]} (system_fires)"
        if str(lane).startswith('tennis_'): return 'paper', 'all tennis auto-betting paused since 12/2 (bet_log TENNIS_PAUSED_FROM)'
        rec_ = [r for r in L if (r.get('start') or '') >= since14 and (r.get('size') or 0) > 0 and r.get('cat') in LT.LIVE_CATS and r.get('board_status') in ('bet', 'held', 'pass', 'wait')]
        return ('live', f"{len(rec_)} real-money board calls in the last 14 days") if rec_ else ('paper', 'no real-money board call in the last 14 days')

    def rows_for(lane, L):
        R = [dict(r) for r in graded(L)]
        if lane == 'kalshi_nhl_flow':
            for r in R: r['price'] = FL.get(r['id'], r['price'])
        return R

    lanes = []; promo = []
    for lane in sorted(G, key=str):
        L = G[lane]; R = rows_for(lane, L)
        bt, bwhy = before(lane, L)
        real = [r for r in R if r.get('board_status') == 'bet' and (r.get('size') or 0) > 0]
        rec = record(R, cluster='event_id'); rec_real = record(real, cluster='event_id')
        row = dict(lane=lane, before=bt, before_why=bwhy, record=rec, real=rec_real)
        if lane in dict((v, k) for k, v in PROMOTE):
            G_ = R
            if lane.startswith('tennis_'):
                G_ = [r for r in R if (TL.get(r['id']) or {}).get('level') in ELIGIBLE_TENNIS]; row['gated_on'] = 'ATP main rows only (the eligible tour level, part 1)'
            rp = [dict(price=m['price'], won=m['won'], event_id=m['event_id'], replay=True) for m in (MF.get(lane) or {}).get('missed_rows', []) if m.get('price') and m.get('won') is not None]
            if rp: row['replay_rows'] = len(rp)
            rg = record(G_ + rp, cluster='event_id'); rr = record([r for r in G_ if r in real], cluster='event_id')
            dec, why = promote_decision(rg, rr)
            row.update(gate_record=rg, gate_real=rr, decision=dec, decision_why=why)
            promo.append(dict(name=dict((v, k) for k, v in PROMOTE)[lane], lane=lane, paper=record([r for r in G_ if r not in real] + rp, cluster='event_id'), real=rr, gate=rg, decision=dec, why=why,
                              replay_rows=len(rp), gated_on=row.get('gated_on')))
            if dec == 'live': after, reason = 'live', 'promoted, 0.25u: ' + why + (' (ATP main only)' if lane.startswith('tennis_') else '')
            else: after, reason = bt, f'flag to Sean, keeps its pre-reset tier ({bt}): ' + why
        elif lane in LT.RETIRED: after, reason = 'retired', LT.RETIRED[lane]
        elif lane in LT.PAPER_ALWAYS: after, reason = 'paper', 'part 6: ' + LT.PAPER_ALWAYS[lane] + ' (every row relabelled)'
        elif str(lane).startswith('tennis_') and bt == 'live': after, reason = 'paper', 'tennis live only at ATP main (not this lane)'
        elif lane in LT.PROPS_SPLIT.values(): after, reason = bt, 'NHL props split: its own lane, keeps the live call of nhl_prop_under_gap'
        else: after, reason = bt, 'keeps its pre-reset tier'
        x = row.get('gate_record') or rec
        if after == 'live' and x.get('n', 0) >= REC_N and x.get('mid') is not None and x['mid'] <= REC_MID:
            row['recommend_paper'] = True; reason += '; recommend paper (CI mostly below 0)'
        row.update(after=after, reason=reason); lanes.append(row)
    live_set = sorted(r['lane'] for r in lanes if r['after'] == 'live')
    pre_live = sorted(r['lane'] for r in lanes if r['before'] == 'live')
    out = dict(built_from=D.get('built'), now=now, reset_from=LT.LANE_RESET_FROM, live_set=live_set, pre_reset_live=pre_live, lanes=lanes, promote=promo,
               recommend_paper=[r['lane'] for r in lanes if r.get('recommend_paper')])
    json.dump(out, open(oj, 'w'), indent=1, default=str)

    md = ['## Every lane: before and after', '',
          f"Records from bet_log built {D.get('built')}: every graded row of the lane (paper and real), ROI at our price, flat 1u, 95% CI by whole games. "
          f"After-tiers apply to games starting from {LT.LANE_RESET_FROM}.", '',
          '| Lane | Before | After | n | ROI | 95% CI | Reason |', '|---|---|---|---|---|---|---|']
    for r in sorted(lanes, key=lambda r: ({'live': 0, 'retired': 2}.get(r['after'], 1), {'live': 0}.get(r['before'], 1), str(r['lane']))):
        x = r.get('gate_record') or r['record']
        roi = '' if x.get('roi') is None else f"{x['roi']:+.1f}%"; ci = '' if not x.get('ci95') else f"{x['ci95'][0]:+.1f} to {x['ci95'][1]:+.1f}"
        md.append(f"| {r['lane']} | {r['before']} | **{r['after']}** | {x['n']} | {roi} | {ci} | {r['reason']} |")
    md += ['', f'## Recommend paper (live lanes, n >= {REC_N}, 95% CI midpoint {REC_MID:+.0f}% or lower): Sean\'s call, not changed', '',
           '| Lane | n | ROI | 95% CI |', '|---|---|---|---|']
    for r in lanes:
        if r.get('recommend_paper'):
            x = r.get('gate_record') or r['record']; md.append(f"| {r['lane']} | {x['n']} | {x['roi']:+.1f}% | {x['ci95'][0]:+.1f} to {x['ci95'][1]:+.1f} |")
    md += ['', '## Sean\'s promote list: the gate', '', '| Lane | Paper record | Real-money record | Replay rows | Decision |', '|---|---|---|---|---|']
    for p in promo:
        md.append(f"| {p['name']} (`{p['lane']}`){' ' + p['gated_on'] if p.get('gated_on') else ''} | {fmt(p['paper'])} | {fmt(p['real'])} | {p['replay_rows']} | **{p['decision']}**: {p['why']} |")
    md.append('')
    open(om, 'w').write('\n'.join(md) + '\n'); print('\n'.join(md))
    return out


if __name__ == '__main__':
    main(sys.argv[1:])

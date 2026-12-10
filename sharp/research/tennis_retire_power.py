#!/usr/bin/env python3
"""Power gate for the tennis retirement-risk flag (12/9, Kirk; prereg docs/research/TENNIS_RETIRE_PREREG_2026-12-09.md).
Pure arithmetic: reads NO data file and no outcomes. Question: with 30 flagged favorite rows, can the registered bar
(flagged ROI at least 8 pts below unflagged, one-sided p < 0.05) be met with reasonable power if the true gap is 8 pts?

Per-bet ROI spread for a favorite at implied probability p, graded flat to win 1u (risk p/(1-p)):
  units sd = sqrt(p/(1-p)) when the bet wins at exactly p; ROI sd = units sd / risk = sqrt((1-p)/p).
Best case for the test: the unflagged group is infinitely large (its ROI is known exactly), so SE = ROI sd / sqrt(n_flagged).
Power at true gap d = Phi(d/SE - z_0.95). Also prints the flagged n needed for 80% power at d = 8 pts.
Usage: python3 sharp/research/tennis_retire_power.py"""
import math

Z95, Z80 = 1.6448536, 0.8416212
GAP = 8.0            # registered bar, ROI points
N_FLAG = 30          # registered minimum flagged rows


def phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def rows():
    out = []
    for p in (0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90):
        sd = 100 * math.sqrt((1 - p) / p)                 # ROI sd per bet, points
        se = sd / math.sqrt(N_FLAG)
        out.append(dict(p=p, roi_sd=round(sd, 1), se=round(se, 1), observed_gap_needed=round(Z95 * se, 1),
                        power=round(100 * phi(GAP / se - Z95), 1), mde80=round((Z95 + Z80) * se, 1),
                        n_for_80=math.ceil(((Z95 + Z80) * sd / GAP) ** 2)))
    return out


if __name__ == '__main__':
    print(f"bar: flagged ROI >= {GAP} pts below unflagged, one-sided p < 0.05, n_flagged >= {N_FLAG}; unflagged group taken as infinite (best case)")
    print("fav price p | ROI sd/bet | SE at n=30 | gap needed for p<.05 | power if true gap 8 | gap detectable at 80% | flagged n for 80% power")
    for r in rows():
        print(f"  {r['p']:.2f}      | {r['roi_sd']:6.1f}     | {r['se']:5.1f}      | {r['observed_gap_needed']:5.1f}               | {r['power']:5.1f}%             | {r['mde80']:5.1f}                 | {r['n_for_80']}")

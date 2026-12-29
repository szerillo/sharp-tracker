"""Frozen scorer for the NBA props calibration layer (Dec 23). Pure-Python copy of predict() in the study's
workspace research/process/nba_calibration_1223/model.py; the fitted numbers come from coef_frozen.json (fit 2022-23 playoffs
through 2024-25 only; holdout gate 2025-26 PASS). MODEL_HASH = sha256 of that file, written on every paper row."""
import os, json, math, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
_raw = open(os.path.join(HERE, 'coef_frozen.json'), 'rb').read()
MODEL_HASH = hashlib.sha256(_raw).hexdigest()
M = json.loads(_raw)
STATS, FEATS, COEF, MU, SD = M['stats'], M['feats'], M['coef'], M['mu'], M['sd']


def p_cal(r):
    """calibrated P(over) for a build.py table row"""
    k = len(STATS); j = STATS.index(r['stat'])
    z = COEF[j] + COEF[k + j] * r['x0']
    for i, f in enumerate(FEATS): z += COEF[2 * k + i] * (float(r[f]) - MU[i]) / SD[i]
    return 1 / (1 + math.exp(-z))

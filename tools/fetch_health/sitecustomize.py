"""Loaded by every Python process of a job that sets PYTHONPATH=tools/fetch_health and FETCH_HEALTH_LOG (12/3, sharp/fetch_health.py).
Records each request to ESPN / Pinnacle / Action Network; changes nothing the fetchers see. Loaded from its file path, so the repo root is
never added to sys.path."""
import os
if os.environ.get('FETCH_HEALTH_LOG'):
    try:
        import importlib.util
        _p = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', 'sharp', 'fetch_health.py'))
        _s = importlib.util.spec_from_file_location('_fetch_health', _p); _m = importlib.util.module_from_spec(_s); _s.loader.exec_module(_m)
        _m.install()
    except Exception as _e:
        import sys; print(f'[fetch_health] not installed: {_e}', file=sys.stderr)

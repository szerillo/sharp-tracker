"""12/9 props data audit: the derivs logger's output names and the daily props archive workflow."""
import os, re, sys, unittest, importlib.util
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..')); sys.path.insert(0, ROOT)


def load_derivs():
    argv = sys.argv; sys.argv = ['oddsapi_derivs.py']
    try:
        spec = importlib.util.spec_from_file_location('oddsapi_derivs_t', os.path.join(ROOT, 'loggers', 'oddsapi_derivs.py'))
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
    finally: sys.argv = argv


class Suffix(unittest.TestCase):
    def test_old_names_unchanged(self):
        m = load_derivs()
        self.assertEqual(m.out_suffix(['--props']), '_props')
        self.assertEqual(m.out_suffix(['--props'], 60), '_props_t60m')
        self.assertEqual(m.out_suffix(['--full']), '_full')
        self.assertEqual(m.out_suffix(['--full'], 120), '_early120')
        self.assertEqual(m.out_suffix(['--curve'], 1440), '_curve_t1440m')

    def test_tag_gets_its_own_file(self):
        m = load_derivs()
        self.assertEqual(m.out_suffix(['--props', '--tag', 'core'], 60), '_props_core_t60m')
        self.assertEqual(m.out_suffix(['--props', '--tag', 'extra']), '_props_extra')


class Workflow(unittest.TestCase):
    def setUp(self):
        self.y = open(os.path.join(ROOT, '.github', 'workflows', 'props_archive.yml')).read()

    def test_floor_and_tags(self):
        self.assertIn('oddsapi_derivs.py $sp --props "$@" --newest-first --floor 12000000', self.y)      # every pull goes through one line
        self.assertIn('--tag core', self.y); self.assertIn('--tag extra', self.y)
        self.assertNotIn('--tag core --early', self.y.replace('--early 60 --tag core', ''))

    def test_market_lists_are_known_keys(self):
        m = load_derivs()
        known = set(','.join(m.PROPS.values()).split(','))
        for kind in ('core', 'extra'):
            for lst in re.findall(kind + r": ([a-z_,']+)", self.y):
                for k in lst.strip("'").split(','):
                    if not k: continue
                    self.assertRegex(k, r'^(player|batter|pitcher)_[a-z0-9_]+$')
                    if kind == 'core': self.assertIn(k, known, k)       # core = markets already in the T-15 archive (same grading)


if __name__ == '__main__':
    unittest.main()

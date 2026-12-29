"""12/26: the banner on the public page shows only the 'is this data current' checks. Run: python3 -m unittest tests.test_page_banner_1226"""
import os, re, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))


class Banner(unittest.TestCase):
    def test_only_data_checks_are_public(self):
        page, audit = (open(os.path.join(ROOT, f), encoding='utf-8').read() for f in ('index.html', 'sharp/audit.py'))
        rx = re.search(r'const PUB = n => /(.+?)/\.test\(n\);', page).group(1); self.assertIn('!c.ok && PUB(c.name)', page)
        self.assertEqual(len(re.findall(r'AU\.checks', page)), 1)          # the one place the page reads the checks
        names = re.findall(r"check\(f?'([^']+)'", audit); shown = [n for n in names if re.search(rx, n)]; self.assertGreater(len(names), 9)
        self.assertEqual(shown, ['fresh: {what}', 'sharp feed: Polymarket fills arriving', 'outside data feeds'])      # a new check stays off the page until someone adds it here


if __name__ == '__main__': unittest.main()

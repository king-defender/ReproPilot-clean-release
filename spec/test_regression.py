import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from regression import DEMO,run,render,outcome

class Regression(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.pack = Path(temp.name)/'demo'
        shutil.copytree(DEMO,self.pack)

    def edit(self,name,extra='\n'):
        with (self.pack/name).open('a') as f:
            f.write(extra)

    def test_focused(self):
        self.edit('login.html')
        r=run(self.pack,DEMO)
        self.assertEqual(r['counts'],{'planned':44,'skipped':36})
        self.assertTrue(all(row['status']=='planned' for row in r['journeys']))
        self.assertEqual(outcome(r),0)

    def test_shared(self):
        self.edit('login.html')
        self.edit('logic.js')
        self.assertEqual(run(self.pack,DEMO)['counts'],{'planned':80})

    def test_fallback(self):
        self.assertEqual(run(self.pack,DEMO)['scope'],'full')
        self.edit('new.html')
        self.assertEqual(run(self.pack,DEMO)['scope'],'full')
        self.assertEqual(run(self.pack,self.pack/'absent')['scope'],'full')

    def test_gaps(self):
        self.edit('product.md','\n- <script>alert(1)</script>\n')
        self.edit('journeys.md','\nMissing: X > Y => "Ready"\n')
        r=run(self.pack,DEMO)
        self.assertEqual(outcome(r),2)
        self.assertEqual(len(r['gaps']),2)
        html=render(r)
        self.assertNotIn('<script>',html)
        self.assertIn('&lt;script&gt;',html)
        self.assertIn('journeys.md:',html)
        self.assertIn('product.md:',html)

    def test_bad_pack(self):
        (self.pack/'project.toml').unlink()
        r=run(self.pack,DEMO,execute=True)
        self.assertEqual(outcome(r),2)
        self.assertEqual(r['counts'],{})

    def test_no_journeys(self):
        (self.pack/'journeys.md').write_text('')
        self.assertEqual(outcome(run(self.pack)),2)

    def test_missing_browser(self):
        self.edit('checkout.html')
        with patch('regression.sync_playwright',side_effect=RuntimeError):
            r=run(self.pack,DEMO,execute=True)
        self.assertEqual(r['counts'],{'blocked':44,'skipped':36})
        self.assertEqual(outcome(r),2)
        self.assertTrue(all(s['status']=='blocked' for j in r['journeys'] for s in j['steps']))

    def test_alias(self):
        config=self.pack/'project.toml'
        config.write_text(config.read_text().replace('login.html','./checkout.html'))
        baseline=self.pack.parent/'before'
        shutil.copytree(self.pack,baseline)
        self.edit('checkout.html')
        self.assertEqual(run(self.pack,baseline)['scope'],'full')

    def test_focused_reference_inventory(self):
        self.edit('checkout.html')
        for directory in ('frames','frames/journeys'):
            (self.pack/directory).mkdir(exist_ok=True)
        for row in run(self.pack,DEMO,visual=True)['cases']:
            if row['status']!='skipped':
                (self.pack/row['frame']).touch()
        for journey in run(self.pack,DEMO,visual=True)['journeys']:
            for step in journey['steps']:
                (self.pack/step['frame']).touch()
        baseline=self.pack.parent/"baseline"
        shutil.copytree(self.pack,baseline)
        self.edit("checkout.html")
        report=run(self.pack,baseline,visual=True)
        self.assertEqual(report['frames'],{'planned':36,'skipped':36})
        self.assertEqual(outcome(report),0)
        report['journey_frames']={'missing':1,'planned':15}
        self.assertEqual(outcome(report),3)
        report['journey_frames']={'skipped':1,'planned':15}
        self.assertEqual(outcome(report),3)

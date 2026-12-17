import shutil
import tempfile
import unittest
from pathlib import Path
from regression import DEMO,run,render,outcome
from qa_trace import normalize

class Trace(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pack=Path(tmp.name)/'copy'
        shutil.copytree(DEMO,self.pack)
        self.doc=self.pack/'product.md'

    def test_numbered(self):
        text=self.doc.read_text().replace('# Login','### Login').replace('L1: Email is required. Show','1. L1: When Email is blank, then show')
        self.doc.write_text(text)
        r=run(self.pack)
        self.assertEqual(outcome(r),0)
        self.assertEqual(r['trace']['Login']['mapped'],[2,3,4,5,6])
        self.assertEqual(r['cases'][0]['source'],text.splitlines()[1])
        self.assertEqual(r['cases'][0]['fields']['Email'],'')

    def test_unmapped(self):
        self.doc.write_text('No module\n'+self.doc.read_text()+'Too vague\n## <Other>\nUnknown\n')
        r=run(self.pack)
        self.assertEqual(outcome(r),2)
        self.assertEqual(r['trace']['']['unresolved'],[1])
        self.assertEqual(r['trace']['Checkout']['unresolved'],[13])
        self.assertEqual(r['trace']['<Other>']['unresolved'],[15])
        self.assertNotIn('<Other>',render(r))

    def test_ambiguous(self):
        self.doc.write_text(self.doc.read_text()+'On success, display "Other".\n')
        r=run(self.pack)
        self.assertEqual(outcome(r),2)
        self.assertEqual(r['trace']['Checkout']['unresolved'],[8,9,10,11,12])

    def test_frames(self):
        r=run(self.pack,visual=True)
        self.assertEqual(r['frames'],{'missing':72})
        self.assertEqual(r['counts'],{'planned':80})
        self.assertEqual(outcome(r),3)
        folder=self.pack/'frames'
        folder.mkdir()
        (folder/'L5-1-375.png').touch()
        (folder/'old.png').touch()
        r=run(self.pack,visual=True)
        self.assertEqual(outcome(r),2)
        self.assertEqual(r['trace']['Login']['frames'],{'planned':1,'missing':35})
        self.assertIn('frames/old.png',render(r))

    def test_exclusive(self):
        s='If Quantity is outside 1 to 10 exclusive, show "Error".'
        self.assertEqual(normalize(s),s)

    def test_summary(self):
        html=render(run(self.pack,visual=True))
        self.assertIn('Functional checks',html)
        self.assertIn('Standalone frames',html)
        self.assertIn('72 missing',html)
        self.assertIn('Planning and execution gaps',html)

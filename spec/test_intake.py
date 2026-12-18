import csv
import shutil
import tempfile
import unittest
from pathlib import Path
from intake import records
from regression import DEMO,run,outcome,render

class Intake(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pack=Path(tmp.name)/'pack'
        shutil.copytree(DEMO,self.pack)
        self.csv=self.pack/'product.csv'
        self.md=self.pack/'product.md'
        with self.csv.open('w',encoding='utf-8-sig',newline='') as f:
            writer=csv.writer(f)
            writer.writerow(['module','id','requirement'])
            for _,module,_,key,rule in records(DEMO):
                if rule is not None:
                    writer.writerow([module,key,rule])
        self.md.unlink()

    def test_parity(self):
        r=run(self.pack)
        self.assertEqual(outcome(r),0)
        self.assertEqual(r['product_source'],'product.csv')
        self.assertEqual(r['trace']['Checkout']['mapped'],[7,8,9,10])
        for a,b in zip(r['cases'],run(DEMO)['cases'],strict=True):
            for k in ('module','rule','id','fields','width','expected','kind'):
                self.assertEqual(a[k],b[k])

    def test_choice(self):
        self.md.touch()
        self.assertEqual(outcome(run(self.pack)),2)
        self.csv.unlink()
        self.md.unlink()
        self.assertEqual(outcome(run(self.pack)),2)

    def test_gap(self):
        with self.csv.open('a') as f:
            f.write('\nLogin,,<review me>\nLogin,L1,Duplicate\n')
        r=run(self.pack)
        self.assertEqual(r['trace']['Login']['unresolved'],[12,13])
        self.assertIn('product.csv:12',render(r))
        self.assertIn('&lt;review me&gt;',render(r))

    def test_malformed(self):
        for row in ('Wrong header','module,id,requirement\nLogin,ID','module,id,requirement\nLogin,,"broken',
                    'module,id,requirement\nLogin,,"first\nsecond"'):
            self.csv.write_text(row)
            r=run(self.pack,execute=True)
            self.assertEqual(outcome(r),2)
            self.assertEqual(r['counts'],{})

    def test_generated_key(self):
        with self.csv.open('a',newline='') as f:
            csv.writer(f).writerow(['Login','','When Code is blank, then show "Enter code".'])
        r=run(self.pack)
        self.assertEqual(outcome(r),0)
        self.assertEqual(len([c for c in r['cases'] if c['id'].startswith('auto-')]),4)

    def split(self,extra):
        docs=self.pack/'documents'
        docs.mkdir()
        self.csv.rename(docs/'base.csv')
        (docs/'extra.md').write_text(extra)

    def test_mixed(self):
        self.split('# Login\nL6: When Code is blank, then show "Enter code".')
        r=run(self.pack)
        self.assertEqual(outcome(r),0)
        self.assertEqual(len(r['cases']),76)
        self.assertIn('documents/extra.md:2',render(r))
        self.assertIn('documents/base.csv:2',r['trace']['Login']['mapped'])

    def test_collision(self):
        self.split('# Login\nL1: Something else')
        r=run(self.pack,execute=True)
        self.assertEqual(r['counts'],{})
        self.assertIn('Duplicate ID',r['gaps'][0]['reason'])

    def test_conflict(self):
        self.split('# Checkout\nX: Quantity must be between 1 and 20. Show "Wrong" otherwise.')
        r=run(self.pack,execute=True)
        self.assertEqual(r['counts'],{})
        self.assertIn('Conflicting rules',r['gaps'][0]['reason'])

    def test_duplicate_unmapped(self):
        self.split('# Unknown\nL1: Bad')
        self.assertEqual(run(self.pack,execute=True)['counts'],{})

    def test_gap_source(self):
        self.split('# Login\nZ: Missing feature')
        r=run(self.pack)
        self.assertEqual(r['gaps'][0]['source'],'Z: Missing feature')
        self.assertEqual(r['gaps'][0]['location'],'documents/extra.md:2')

import unittest
from project import DEMO,execute,expand,outcome

class Tests(unittest.TestCase):
    def test_plan(self):
        r=execute(DEMO,'plan')
        self.assertEqual(r['counts'],{'planned':18})
        self.assertEqual(len({c['id'] for c in r['cases']}),18)
        self.assertEqual(r['gaps'],[])
    def test_defect(self):
        r=execute(DEMO,'logic')
        self.assertEqual(outcome(r),1)
        self.assertEqual([c['fields']['Quantity'] for c in r['cases'] if c['status']=='fail'],['10'])
    def test_repair(self):
        self.assertEqual(execute(DEMO,'logic',True)['counts'],{'pass':18})
    def test_unknown(self):
        with self.assertRaises(ValueError):
            list(expand('Approve orders',{},'OK'))
    def test_change(self):
        rows=list(expand('Items must be between 3 and 15. Show "Error" otherwise.',{'Items':'4'},'OK'))
        self.assertEqual([r[2]['Items'] for r in rows],['2','3','15','16'])
    def test_missing(self):
        with self.assertRaises(ValueError):
            list(expand('Field is required. Show "Empty".',{},'OK'))

if __name__=='__main__':
    unittest.main()

import shutil, tempfile, unittest
from journey import plan
from project import DEMO,compile_pack
from pathlib import Path

class Planning(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder=Path(temp.name)/'fixture'
        shutil.copytree(DEMO,self.folder)

    def test_prose(self):
        doc=self.folder/'product.md'
        raw='- If Email is empty, display "Email required".'
        text=doc.read_text().replace(doc.read_text().splitlines()[1],raw).replace('L5: Valid input shows','* On success, display').replace("Signed in","Status: OK")
        doc.write_text(text)
        report,_=compile_pack(self.folder)
        self.assertFalse(report['gaps'])
        first=report['cases'][0]
        self.assertEqual((first['source'],first['fields']['Email']),(raw,''))
        doc.write_text('\n'+text+'Unknown requirement\n'+raw+'\n')
        changed,_=compile_pack(self.folder)
        self.assertEqual(first['id'],changed['cases'][0]['id'])
        self.assertEqual(len(changed['gaps']),2)

    def test_reference(self):
        doc=self.folder/'journeys.md'
        doc.write_text(doc.read_text().replace('C1-3','missing'))
        report,_=plan(self.folder)
        self.assertEqual(len(report['journeys']),4)
        self.assertEqual(report['gaps'][0][0],'journeys.md:1')

    def test_isolation(self):
        rows=plan(self.folder)[0]['journeys']
        rows[0]['steps'][0]['status']='fail'
        self.assertEqual(rows[1]['steps'][0]['status'],'planned')

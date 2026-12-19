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

    def test_missing_session_rule(self):
        path=self.folder/'project.toml'
        path.write_text(path.read_text().replace('L4-1 = "guest"','L4-1 = ""'))
        result,_=plan(self.folder)
        self.assertEqual(len(result['journeys']),4)
        self.assertIn('session mapping',result['gaps'][0][1])

    def test_legacy_pack(self):
        path=self.folder/'project.toml'
        path.write_text('\n'.join(l for l in path.read_text().splitlines() if not l.startswith('session_')))
        result,_=plan(self.folder)
        self.assertFalse(result['gaps'])
        self.assertEqual(len(result['journeys']),8)

    def test_booking(self):
        report,_=plan(DEMO.parent/'booking')
        self.assertFalse(report['gaps'])
        self.assertEqual(len(report['journeys']),4)
        for row in report['journeys']:
            self.assertEqual([s['module'] for s in row['steps']],['Route','Seat','Ticket'])

    def test_second_link(self):
        folder=self.folder.parent/'booking'
        shutil.copytree(DEMO.parent/'booking',folder)
        path=folder/'project.toml'
        first,second=path.read_text().split('[Seat]')
        for replacement in ('true','"  "','7'):
            path.write_text(first+'[Seat]'+second.replace('"Continue"',replacement))
            report,_=plan(folder)
            self.assertFalse(report['journeys'])
            self.assertIn('next_link',report['gaps'][0][1])

import shutil,tempfile,unittest
from pathlib import Path
from regression import DEMO,run,outcome,render

class JourneyFrames(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pack=Path(tmp.name)/'pack'
        shutil.copytree(DEMO,self.pack)

    def test_inventory(self):
        r=run(self.pack,visual=True)
        self.assertEqual(r['journey_frames'],{'missing':16})
        names=[s['frame'] for j in r['journeys'] for s in j['steps']]
        self.assertEqual(len(set(names)),16)
        self.assertIn('frames/journeys/Member-2-C1-3-375.png',names)
        self.assertIn('frames/journeys/Suspended-1-L4-1-375.png',render(r))
        self.assertEqual(r['trace']['Checkout']['journey_frames'],{'missing':8})
        self.assertIn('Journey step frames · missing 8',render(r))

    def test_orphan(self):
        root=self.pack/'frames'/'journeys'
        root.mkdir(parents=True)
        (root/'stale.png').touch()
        r=run(self.pack,visual=True)
        self.assertEqual(outcome(r),2)
        self.assertIn('frames/journeys/stale.png',render(r))

    def test_journey_only_review(self):
        r=run(self.pack,visual=True)
        r.update(mode='browser',counts={'pass':80},frames={'pass':72},journey_frames={'review':1,'pass':15})
        self.assertEqual(outcome(r),3)
        r['journey_frames']={'pass':16}
        self.assertEqual(outcome(r),0)

    def test_no_visual(self):
        r=run(self.pack)
        self.assertNotIn('journey_frames',r)
        self.assertNotIn('Journey step frames',render(r))

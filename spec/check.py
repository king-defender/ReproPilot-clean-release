import io, unittest
from PIL import Image
from run import ROOT, compare, plan

doc = (ROOT/'spec/requirements.md').read_text()

def png(width=3, altered=False):
    out = io.BytesIO()
    image = Image.new('RGB', (width,3))
    if altered:
        image.putpixel((1,1),(0,0,1))
    image.save(out,'PNG')
    out.seek(0)
    return out

class Checks(unittest.TestCase):
    def test_matrix(self):
        p = plan(doc)
        self.assertEqual(p['gaps'],[])
        self.assertEqual(len(p['cases']),26)
        self.assertEqual({c['status'] for c in p['cases']},{'planned'})
        self.assertEqual({c['kind'] for c in p['cases']},{'Functional','Conditional','Negative','Boundary'})
    def test_unknown(self):
        self.assertTrue(plan(doc+'An admin can approve orders')['gaps'])
    def test_no_context_leak(self):
        self.assertTrue(plan(doc+'# New\nFunctional: Click A => Show B')['gaps'])
    def test_local(self):
        self.assertFalse(plan(doc.replace('account.html','../account.html').split('# Reading')[0])['cases'])
    def test_equal(self):
        self.assertEqual(compare(png(),png().getvalue())['status'],'pass')
    def test_pixel(self):
        self.assertEqual(compare(png(),png(altered=True).getvalue())['changed_pixels'],1)
        self.assertEqual(compare(png(),png(altered=True).getvalue())['bounds'],(1,1,2,2))
    def test_dimensions(self):
        self.assertEqual(compare(png(),png(4).getvalue())['status'],'blocked')

unittest.main()

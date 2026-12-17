import unittest
from render_report import render


class ReportTests(unittest.TestCase):
    def setUp(self):
        steps = ['#show']
        base = dict(width=360, overflow=0, content='<script>bad()</script>')
        self.case = dict(page='demo.html', target='#list', width=360,
                         expected=base['content'], actions=steps)
        self.data = dict(original=['#extra'] + steps, reduced=steps,
                         direct=base, repaired=base.copy(), broken=dict(base, overflow=7))

    def test_report(self):
        html = render(self.data, self.case)
        self.assertIn('7 px overflow', html)
        self.assertIn('Click count · 2 to 1', html)
        self.assertNotIn('<script>', html)
        self.assertEqual(html.count('<img '), 3)

    def test_reject_inconsistent_controls(self):
        for key, field, value in [('broken', 'overflow', 0), ('direct', 'overflow', 1),
                                  ('repaired', 'width', 361), ('broken', 'content', 'other'),
                                  ('repaired', 'overflow', 1)]:
            with self.subTest(key=key, field=field):
                row = self.data[key]
                with self.assertRaises(ValueError):
                    render(dict(self.data, **{key: dict(row, **{field: value})}), self.case)

    def test_wrong_replay(self):
        with self.assertRaises(ValueError):
            render(self.data, dict(self.case, actions=[]))
        with self.assertRaises(ValueError):
            render(dict(self.data, original=[]), self.case)

    def test_pressed_mismatch_and_escaping(self):
        self.case['pressed'] = [['<button>', 'true']]
        for key in ('direct', 'broken', 'repaired'):
            self.data[key]['pressed'] = self.case['pressed']
        self.assertIn('&lt;button&gt; = true', render(self.data, self.case))
        self.data['broken']['pressed'] = []
        with self.assertRaises(ValueError):
            render(self.data, self.case)

    def test_same_text_different_toggle(self):
        from repro import comparable
        row = dict(self.data['direct'], pressed=[['teams', 'false']])
        self.assertTrue(comparable(row, self.case))
        self.case['pressed'] = [['teams', 'true']]
        self.assertFalse(comparable(row, self.case))
        self.assertFalse(comparable(None, self.case))
        self.assertTrue(comparable(dict(row, pressed=self.case['pressed']), self.case))

    def test_publish_rollback_and_integrity(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from render_report import exclusive, publish, refresh

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'recorded.json').write_text('keep')

            def prepare(label):
                stage = root / label
                stage.mkdir()
                for name in ('direct.png', 'broken.png', 'fixed.png'):
                    (stage / name).write_bytes(label.encode())
                (stage / 'result.json').write_text(json.dumps(self.data))
                (stage / 'regression.json').write_text(json.dumps(self.case))
                return stage

            def snapshot():
                return {f.name: f.read_bytes() for f in root.iterdir() if f.is_file()}

            publish(prepare('first'), root)
            before = snapshot()
            self.assertEqual(before['recorded.json'], b'keep')
            refresh(root)
            self.assertEqual(snapshot(), before)
            with exclusive(root), self.assertRaises(SystemExit):
                refresh(root)

            stage = prepare('second')
            replace = Path.replace

            def interrupt(path, target):
                if path == stage / 'broken.png':
                    raise KeyboardInterrupt()
                return replace(path, target)

            with patch.object(Path, 'replace', interrupt), self.assertRaises(KeyboardInterrupt):
                publish(stage, root)
            self.assertEqual(snapshot(), before)
            self.assertFalse((root / '.previous').exists())
            publish(prepare('third'), root)
            self.assertEqual((root / 'direct.png').read_bytes(), b'third')
            self.assertEqual((root / 'recorded.json').read_text(), 'keep')
            (root / 'direct.png').write_bytes(b'changed')
            with self.assertRaisesRegex(SystemExit, 'changed'):
                refresh(root)
            (root / 'manifest.json').unlink()
            with self.assertRaisesRegex(SystemExit, 'Missing manifest'):
                refresh(root)

    def test_click_sequences_and_width_types(self):
        for invalid in ('abc', [''], ['  '], [None], [42]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                render(dict(self.data, original=invalid, reduced=invalid),
                       dict(self.case, actions=invalid))
        with self.assertRaises(ValueError):
            render(dict(self.data, original='#show'), self.case)
        self.data['direct']['width'] = 360.0
        with self.assertRaises(ValueError):
            render(self.data, self.case)

    def test_selected_state_visible_without_expanding(self):
        self.case.update(pressed=[], selected=[['<saved>', 'true'], ['recent', 'false']])
        for key in ('direct', 'broken', 'repaired'):
            self.data[key].update(pressed=[], selected=self.case['selected'])
        html = render(self.data, self.case)
        self.assertIn('aria-selected · &lt;saved&gt; = true, recent = false',
                      html.split('<details>')[0])
        for key in ('direct', 'broken', 'repaired'):
            for invalid in (None, [], [['recent', 'true']]):
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    render(dict(self.data, **{key: dict(self.data[key], selected=invalid)}),
                           self.case)

    def test_refresh_recovery_messages_and_preservation(self):
        import json
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from render_report import FILES, fingerprint, refresh

        with TemporaryDirectory() as tmp:
            root = Path(tmp) / 'report'
            with self.assertRaisesRegex(SystemExit, 'No report'):
                refresh(root)
            self.assertFalse(root.exists())
            root.mkdir()
            for name in FILES:
                (root / name).write_bytes(b'placeholder')
            (root / 'result.json').write_text(json.dumps(self.data))
            (root / 'regression.json').write_text(json.dumps(self.case))
            manifest = root / 'manifest.json'
            original = json.dumps(fingerprint(root))
            index = root / 'index.html'
            index.write_text('previous')
            (root / 'recorded.json').write_text('keep')

            def check(message):
                with self.assertRaisesRegex(SystemExit, message):
                    refresh(root)
                self.assertEqual(index.read_text(), 'previous')
                self.assertEqual((root / 'recorded.json').read_text(), 'keep')
                self.assertFalse((root / '.publishing').exists())

            for bad in (b'{', b'\xff'):
                manifest.write_bytes(bad)
                check('Invalid manifest')
            manifest.write_text(original)
            backup = root / '.previous'
            backup.mkdir()
            check('interrupted')
            self.assertTrue(backup.exists())
            backup.rmdir()
            for name in FILES:
                item = root / name
                data = item.read_bytes()
                item.unlink()
                check('incomplete')
                item.write_bytes(data)
            refresh(root)
            self.assertIn('7 px overflow', index.read_text())

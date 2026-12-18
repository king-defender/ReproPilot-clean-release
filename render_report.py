"""Run python render_report.py after a successful python repro.py."""
import json
import shutil
from contextlib import contextmanager
from hashlib import sha256
from tempfile import TemporaryDirectory
from html import escape
from pathlib import Path


def render(data, case):
    width = case['width']
    actions = data['reduced']
    if actions != case['actions'] or type(width) is not int or width <= 0:
        raise ValueError('Regression does not match result')
    for steps in (actions, data['original']):
        if not isinstance(steps, list) or not all(
                isinstance(step, str) and step.strip() for step in steps):
            raise ValueError('Expected a list of nonempty click selectors')
    original = iter(data['original'])
    if not all(step in original for step in actions):
        raise ValueError('Reduced actions must preserve original order')

    cards = []
    for key, label, image in [('direct', 'Direct entry', 'direct'),
                              ('broken', 'After clicks', 'broken'),
                              ('repaired', 'After repair', 'fixed')]:
        row = data[key]
        px = row['overflow']
        if (row.get('selected') != case.get('selected')
                or row.get('pressed') != case.get('pressed')
                or type(row['width']) is not int or row['width'] != width or row['content'] != case['expected']
                or type(px) is not int or (px <= 0 if key == 'broken' else px != 0)):
            raise ValueError(f'Inconsistent control or measurement for {key}')
        cards.append(f"""<article class="{key}"><h2>{label}</h2>
          <strong>{px} px overflow</strong>
          <a href="{image}.png"><img src="{image}.png"
          alt="Open full screenshot for {label}"></a></article>""")

    def path(steps):
        return ' → '.join(f'<code>{escape(s)}</code>' for s in steps) or 'No clicks'

    state = 'Legacy export · button state unavailable'
    if 'pressed' in case:
        values = ', '.join(f'{key} = {value}' for key, value in case['pressed'])
        state = 'aria-pressed on controls with IDs · ' + (values or 'none found')
    if case.get('selected'):
        state += ' · aria-selected · ' + ', '.join(
            f'{key} = {value}' for key, value in case['selected'])
    notice = ''
    if 'viewport_override' in case:
        origin = case['viewport_override']
        w, h = origin['recorded']
        if (origin['replay'] != [390,720] or width != 390 or case['page'] != 'planner.html'
                or type(w) is not int or type(h) is not int):
            raise ValueError('Invalid viewport override')
        notice = f'<aside>Viewport override · Recorded {w} × {h} · Replayed 390 × 720. Measurements apply only to replay.</aside>'
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; img-src 'self' file:">
<title>ReproPilot | Overflow at {width} px</title>
<style>
body{{margin:auto;padding:4vw;max-width:1080px;background:#f4f6f4;color:#173932;
font:16px/1.55 system-ui;overflow-wrap:anywhere}}
section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr));gap:16px}}
article,aside{{background:white;padding:16px;border-radius:14px}}
h1,h2{{line-height:1.2;margin:12px 0}}h2{{font-size:18px}}
strong{{font-size:24px;color:#126547}}.broken strong{{color:#ac3419}}
img{{width:100%;margin-top:16px}}a{{color:#12577c}}code{{background:#e5eee9;padding:3px}}
aside,details{{margin:18px 0}}summary{{cursor:pointer}}
</style>
<main>ReproPilot / Offline comparison{notice}
<h1>Overflow at {width} CSS pixels</h1>
<p>{escape(case['page'])} · Target <code>{escape(case['target'])}</code></p>
<aside><b>Click count · {len(data["original"])} to {len(actions)}</b>
<p>{path(actions)}</p>
<p><b>Matched state</b> · {escape(state)}</p>
<details><summary>Original clicks and matched text</summary>
<p>{path(data['original'])}</p>{escape(case['expected'])}</details></aside>
<section>{''.join(cards)}</section>
<h2>Replay from the project folder</h2>
<p><code>python repro.py report/regression.json --check</code> expects exit 10.
Append <code>--fixed</code> for exit 0. Exit 2 indicates an invalid comparison.</p>
<p><a href="result.json">Measurements</a> · <a href="regression.json">Replay case</a></p>
<p>Matching uses width, target text and recorded pressed and selected states when available. The fixture supplies the repair.
These screenshots document one run at one width.</p></main></html>"""


FILES = ('direct.png', 'broken.png', 'fixed.png', 'result.json', 'regression.json')


def fingerprint(folder):
    return {name: sha256((folder / name).read_bytes()).hexdigest() for name in FILES}


@contextmanager
def exclusive(folder):
    lock = folder / '.publishing'
    try:
        lock.mkdir()
    except FileExistsError:
        raise SystemExit('Report busy or interrupted. See README for recovery.')
    try:
        yield
    finally:
        lock.rmdir()


def build(folder):
    return render(*(json.loads((folder / name).read_text(encoding='utf-8'))
                    for name in ('result.json', 'regression.json')))


def publish(stage, folder):
    """Only replace generated files. Leave recordings and unrelated files alone."""
    html = build(stage)
    (stage / 'manifest.json').write_text(json.dumps(fingerprint(stage), indent=2))
    (stage / 'index.html').write_text(html, encoding='utf-8')
    names = ('index.html', 'manifest.json', *FILES)
    with exclusive(folder):
        backup = folder / '.previous'
        backup.mkdir()
        installed = []
        try:
            # Remove the entry point first and install it last.
            for name in names:
                target = folder / name
                if target.exists():
                    if not target.is_file():
                        raise IsADirectoryError(target)
                    target.replace(backup / name)
            for name in reversed(names):
                (stage / name).replace(folder / name)
                installed.append(name)
        except BaseException:
            for name in reversed(installed):
                (folder / name).unlink(missing_ok=True)
            for name in reversed(names):
                if (backup / name).exists():
                    (backup / name).replace(folder / name)
            backup.rmdir()
            raise
        shutil.rmtree(backup)


def refresh(folder):
    if not folder.is_dir():
        raise SystemExit('No report folder. Run repro.py first.')
    with exclusive(folder):
        if (folder / '.previous').exists():
            raise SystemExit('Report replacement interrupted. See README for recovery.')
        manifest = folder / 'manifest.json'
        if not manifest.exists():
            raise SystemExit('Missing manifest. Run repro.py to regenerate this report.')
        try:
            expected = json.loads(manifest.read_text(encoding='utf-8'))
        except ValueError:
            raise SystemExit('Invalid manifest. Run repro.py again.') from None
        except OSError:
            raise SystemExit('Cannot read manifest. Check file permissions.') from None
        try:
            actual = fingerprint(folder)
        except OSError:
            raise SystemExit('Report incomplete or unreadable. Check files and rerun repro.py.') from None
        if actual != expected:
            raise SystemExit('Report files changed. Run repro.py again.')
        html = build(folder)
        with TemporaryDirectory(dir=folder) as temp:
            new = Path(temp) / 'index.html'
            new.write_text(html, encoding='utf-8')
            new.replace(folder / 'index.html')


if __name__ == '__main__':
    refresh(Path('report'))
    print('Open report/index.html')

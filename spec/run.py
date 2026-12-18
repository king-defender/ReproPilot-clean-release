"""Compile controlled Markdown into an offline QA matrix. Execution is opt-in."""
import argparse, json, os, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def plan(document):
    cases, gaps = [], []
    module = page = widths = None
    for line, raw in enumerate(document.splitlines(), 1):
        s = raw.strip()
        if not s:
            continue
        if s.startswith('# '):
            module, page, widths = s[2:], None, None
            continue
        if s.startswith('Page:'):
            page = s[5:].strip()
            if not re.fullmatch(r'[\w-]+\.html', page):
                page = None
                gaps.append([line, 'Expected a local HTML filename'])
            continue
        if s.startswith('Widths:'):
            widths = None
            values = [w.strip() for w in s[7:].split(',')]
            if all(re.fullmatch('[0-9]{3,4}', w) and 240 <= int(w) <= 3840 for w in values):
                widths = sorted(set(map(int, values)))
            else:
                gaps.append([line, 'Invalid widths'])
            continue
        rule = re.fullmatch(r'(Functional|Conditional|Negative|Boundary): (.+) => (Show|Selected) (.+)', s)
        if not (module and page and widths and rule):
            gaps.append([line, 'Missing context or unsupported requirement'])
            continue
        kind, flow, check, expected = rule.groups()
        steps = flow.split(' > ')
        if not all(re.fullmatch('Click .+|Fill .+ with .+', step) for step in steps):
            gaps.append([line, 'Unknown action'])
            continue
        for width in widths:
            cases.append(dict(module=module, line=line, page=page, width=width, kind=kind,
                              steps=steps, check=check, expected=expected, status='planned'))
    return dict(cases=cases, gaps=gaps)

def compare(reference, actual):
    from PIL import Image, ImageChops
    import io
    with Image.open(reference) as a, Image.open(io.BytesIO(actual)) as b:
        if a.format != "PNG" or getattr(a,"is_animated",False) or a.convert("RGBA").getchannel("A").getextrema() != (255,255):
            return dict(status="blocked", reason="Expected one opaque PNG")
        if a.size != b.size:
            return dict(status='blocked', reason='Frame dimensions differ')
        diff = ImageChops.difference(a.convert('RGB'), b.convert('RGB'))
        channels = diff.split()
        peak = ImageChops.lighter(ImageChops.lighter(*channels[:2]), channels[2])
        changed = sum(peak.histogram()[1:])
        return dict(status='review' if changed else 'pass', changed_pixels=changed, bounds=peak.getbbox())

def check_frame(ref, page):
    try:
        return compare(ref, page.screenshot()) if ref.is_file() else {'status':'missing'}
    except Exception as error:
        return dict(status='blocked', reason=type(error).__name__)

def exercise(browser, case, frames, fixed):
    path = (ROOT / case['page']).resolve()
    if path.parent != ROOT or not path.is_file():
        raise ValueError('Missing local fixture')
    page = browser.new_page(viewport=dict(width=case['width'], height=720), service_workers='block')
    try:
        page.set_default_timeout(2500)
        page.route('**/*', lambda route: route.continue_() if route.request.url.startswith('file:') else route.abort())
        errors = []
        page.on('pageerror', lambda err: errors.append(type(err).__name__))
        page.goto(path.as_uri() + ('?fixed' if fixed else ''))
        for step in case['steps']:
            if step.startswith('Click '):
                page.get_by_text(step[6:], exact=True).click()
            else:
                label, value = step[5:].split(' with ', 1)
                page.get_by_label(label, exact=True).fill(value)
        page.wait_for_function("""() => !document.querySelector('[aria-busy="true"]')""")
        page.evaluate('document.fonts.ready')
        if case['check'] == 'Selected':
            target = page.get_by_role('tab', selected=True)
        else:
            target = page.get_by_role('status')
        target.wait_for(state='visible')
        actual = target.inner_text().strip()
        overflow = page.evaluate('document.documentElement.scrollWidth - innerWidth')
        case.update(actual=actual, overflow_px=overflow, errors=errors,
                    status='pass' if actual == case['expected'] and overflow <= 0 and not errors else 'fail')
        if frames:
            ref = frames / f"{path.stem}-{case['line']}-{case['width']}.png"
            case['visual'] = check_frame(ref, page)
    finally:
        page.close()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('document', type=Path)
    parser.add_argument('--run', action='store_true')
    parser.add_argument('--frames', type=Path)
    parser.add_argument('--fixed', action='store_true')
    args = parser.parse_args()
    report = plan(args.document.read_text(encoding='utf8'))
    cases = report['cases']
    if args.run and cases:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
            for case in cases:
                try:
                    exercise(browser, case, args.frames, args.fixed)
                except Exception as err:
                    case.update(status='blocked', reason=type(err).__name__)
            browser.close()
    print(json.dumps(report, indent=2))
    if not cases or report['gaps'] or any(c['status']=='blocked' for c in cases):
        return 2
    if any(c['status']=='fail' for c in cases):
        return 1
    if any(c.get('visual',{}).get('status','pass') != 'pass' for c in cases):
        return 3
    return 0

if __name__ == '__main__':
    raise SystemExit(main())

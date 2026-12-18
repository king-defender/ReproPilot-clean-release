"""Translate a limited Chrome Recorder click flow without visiting recorded URLs."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit


def click_id(step, allowed):
    if (step.get('modifiers') or step.get('type') != 'click' or step.get('target', 'main') != 'main'
            or step.get('frame', []) != [] or step.get('button', 'primary') != 'primary'
            or step.get('assertedEvents', []) != [] or step.get('duration', 0) != 0
            or step.get('deviceType', 'mouse') != 'mouse'):
        raise ValueError('expected an unmodified main-page button click')
    selectors = step.get('selectors')
    if not isinstance(selectors, list):
        raise ValueError('missing selector list')
    ids = set()
    for selector in selectors:
        if isinstance(selector, list) and len(selector) == 1:
            selector = selector[0]
        if not isinstance(selector, str):
            raise ValueError('nested selector chains are unsupported')
        if selector.startswith('#'):
            ids.add(selector)
    if len(ids) != 1 or not ids <= allowed:
        raise ValueError('expected one unambiguous fixture button ID')
    return ids.pop()


def convert(flow, template):
    steps = flow.get('steps') if isinstance(flow, dict) else None
    if not isinstance(steps, list) or not all(isinstance(s, dict) for s in steps):
        raise ValueError('expected a Recorder steps array')
    index = 0
    if steps and steps[0].get('type') == 'setViewport':
        view = steps[0]
        if (view.get('width') != template['width'] or view.get('height') != 720 or view.get('isMobile')
                or view.get('hasTouch') or view.get('isLandscape')):
            raise ValueError('use the fixture width, 720 px height and desktop input')
        index += 1
    if index >= len(steps) or steps[index].get('type') != 'navigate':
        raise ValueError('expected initial navigation to the local fixture')
    nav = steps[index]
    url = nav.get('url')
    if not isinstance(url, str):
        raise ValueError('missing fixture URL')
    parsed = urlsplit(url)
    if (parsed.scheme != 'file' or parsed.netloc or parsed.query or parsed.fragment
            or not parsed.path.startswith('/')
            or unquote(parsed.path).split('/')[-1] != template['page']
            or nav.get('target', 'main') != 'main' or nav.get('frame', []) != []):
        raise ValueError('expected a local file URL for the selected fixture without query or hash')
    events = nav.get('assertedEvents', [])
    if not isinstance(events, list) or any(
        not isinstance(event, dict) or event.get('type') != 'navigation'
        or event.get('url', url) != url for event in events
    ):
        raise ValueError('unsupported navigation assertion')
    if not 1 <= len(steps) - index - 1 <= 50:
        raise ValueError('expected 1 to 50 clicks')
    actions = []
    for number, step in enumerate(steps[index + 1:], index + 2):
        try:
            actions.append(click_id(step, set(template['actions'])))
        except ValueError as exc:
            raise ValueError(f'Step {number}: {exc}') from exc
    return dict(template, actions=actions)


def planner_replay(raw, template):
    """Opt in to a different viewport without translating input events."""
    flow = json.loads(raw.decode('utf-8-sig'))
    steps = flow.get('steps') if isinstance(flow, dict) else None
    if (template.get('page') != 'planner.html' or template.get('width') != 390
            or not isinstance(steps, list) or not steps or not isinstance(steps[0], dict)
            or steps[0].get('type') != 'setViewport'):
        raise ValueError('expected Planner recording with explicit viewport')
    view = steps[0]
    if (any(type(view.get(k)) is not int or view[k] <= 0 for k in ('width','height'))
            or any(view.get(k) is not False for k in ('hasTouch','isMobile','isLandscape'))
            or type(view.get('deviceScaleFactor')) not in (int, float)
            or view.get('deviceScaleFactor') != 1):
        raise ValueError('expected desktop input at scale 1 with positive dimensions')
    adjusted = dict(view, width=390, height=720)
    case = convert(dict(flow, steps=[adjusted, *steps[1:]]), template)
    case['viewport_override'] = dict(recorded=[view['width'],view['height']],
                                     replay=[390,720], sha256=hashlib.sha256(raw).hexdigest())
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', choices=['planner.json', 'case.json', 'delivery.json'])
    parser.add_argument('recording', type=Path)
    parser.add_argument('--planner-390x720', action='store_true',
                        help='explicit desktop viewport override for Planner only')
    args = parser.parse_args()
    try:
        template = json.loads(Path(args.fixture).read_text(encoding='utf-8'))
        raw = args.recording.read_bytes()
        if args.planner_390x720:
            case = planner_replay(raw, template)
            print('Viewport override', case['viewport_override'])
        else:
            case = convert(json.loads(raw.decode('utf-8-sig')), template)
        output = Path('report/imported.json')
        output.parent.mkdir(exist_ok=True)
        with output.open('x', encoding='utf-8') as file:
            json.dump(case, file, indent=2)
    except FileExistsError:
        parser.error('Move report/imported.json before importing another flow.')
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Imported {len(case['actions'])} clicks. Run python repro.py report/imported.json")


if __name__ == '__main__':
    main()

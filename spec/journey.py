"""Two-module synthetic journeys on one page per isolated browser context."""
import argparse, json, os, re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from run import check_frame
from project import DEMO, compile_pack, submit

def state_rule(binding, case_id):
    if 'session_key' not in binding and 'session_values' not in binding:
        return None
    key = binding.get('session_key')
    values = binding.get('session_values')
    expected = values.get(case_id) if isinstance(values, dict) else None
    if not all(isinstance(v, str) and v.strip() for v in (key, expected)):
        raise ValueError('incomplete synthetic session mapping')
    return [key, expected]


def matches_state(page, rule):
    return page.evaluate('([key, value]) => sessionStorage.getItem(key) === value', rule)


def plan(folder):
    report, config = compile_pack(folder)
    index = {c['id']:c for c in report['cases']}
    rows, seen = [], set()
    for line, source in enumerate((folder/'journeys.md').read_text(encoding='utf8').splitlines(),1):
        if not source.strip():
            continue
        m = re.fullmatch(r'(\w+): ([\w-]+) > ([\w-]+) => "([^"]+)"',source)
        if not m or m[1] in seen or any(k not in index for k in m.group(2,3)):
            report['gaps'].append([f'journeys.md:{line}','check ID, syntax and case references'])
            continue
        seen.add(m[1])
        first, last = (index[k] for k in m.group(2,3))
        if first['module']==last['module'] or not config[first['module']].get('next_link'):
            report['gaps'].append([f'journeys.md:{line}','need distinct modules and next_link'])
            continue
        try:
            state_rule(config[first['module']], first['id'])
        except ValueError as exc:
            report['gaps'].append([f'journeys.md:{line}',str(exc)])
            continue
        for w in report['widths']:
            rows.append(dict(id=m[1],line=line,source=source,width=w,status='planned',
                             steps=[first.copy(),dict(last,expected=m[4])]))
    return dict(gaps=report['gaps'],journeys=rows),config

def frame_name(row, number):
    case=row['steps'][number-1]
    return f"frames/journeys/{row['id']}-{number}-{case['id']}-{row['width']}.png"

def follow(browser, folder, config, row, fixed, visual=False):
    page = browser.new_page(viewport=dict(width=row['width'],height=720),service_workers='block')
    try:
        page.set_default_timeout(2500)
        errors = []
        page.on('pageerror',lambda e:errors.append(type(e).__name__))
        page.route('**/*',lambda r:r.continue_() if r.request.url.startswith('file:') else r.abort())
        first, last = row['steps']
        start, end = [config[s['module']] for s in row['steps']]
        paths = [(folder/b['page']).resolve() for b in (start,end)]
        if any(p.parent!=folder or p.suffix!='.html' or not p.is_file() for p in paths):
            raise ValueError('invalid fixture')
        page.goto(paths[0].as_uri()+('?fixed' if fixed else ''))
        submit(page,start,first,errors)
        if visual:
            first['visual']=check_frame(folder/frame_name(row,1),page)
        first['errors'] = errors.copy()
        rule = state_rule(start, first['id'])
        if rule and first['status']=='pass':
            first['session_match'] = matches_state(page,rule)
            if not first['session_match']:
                first.update(status='fail',reason='session mismatch after submit')
        if first['status']=='fail':
            last.update(status='blocked',reason='prerequisite failed')
        else:
            page.get_by_role('link',name=start['next_link'],exact=True).click()
            page.wait_for_url(lambda url:urlsplit(url)._replace(query='',fragment='').geturl()==paths[1].as_uri())
            expected = start["next_fixed_query" if fixed else "next_query"]
            if urlsplit(page.url).query != expected:
                last.update(status="blocked",reason="destination query mismatch")
                row.update(status="fail",reason="navigation state lost")
                return
            if rule:
                last['session_match'] = matches_state(page,rule)
                if not last['session_match']:
                    last.update(status='blocked',reason='session mismatch on arrival')
                    row.update(status='fail',reason='navigation state lost')
                    return
            submit(page,end,last,errors)
            if visual:
                last['visual']=check_frame(folder/frame_name(row,2),page)
        row['status'] = 'fail' if any(s['status']=='fail' for s in row['steps']) else 'pass'
    finally:
        page.close()

def run(folder,fixed):
    report,config = plan(folder)
    report['fixed'] = fixed
    rows = report['journeys']
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
            for row in rows:
                try:
                    follow(browser,folder,config,row,fixed)
                except Exception as e:
                    row.update(status='blocked',reason=type(e).__name__)
            browser.close()
    except Exception as e:
        report['gaps'].append(['runner',type(e).__name__])
    for row in rows:
        for item in [row,*row['steps']]:
            if item['status']=='planned':
                item['status']='blocked'
    report['counts']=dict(Counter(r['status'] for r in rows))
    report['step_counts']=dict(Counter(s['status'] for r in rows for s in r['steps']))
    return report

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path,nargs='?',default=DEMO)
    parser.add_argument('--fixed',action='store_true')
    args=parser.parse_args()
    r=run(args.folder.resolve(),args.fixed)
    print(json.dumps(r,indent=2))
    if not r['journeys'] or r['gaps'] or r['counts'].get('blocked'):
        raise SystemExit(2)
    raise SystemExit(int('fail' in r['counts']))

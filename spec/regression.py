"""Conservative page-level selection for trusted, independent static fixtures."""
import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from html import escape
from journey import plan, follow, sync_playwright
from project import DEMO, compile_pack, visit

def inventory(root):
    files = {}
    for path in root.rglob('*'):
        if path.is_symlink():
            raise ValueError('unsupported symlink')
        if path.is_file():
            files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files

def selection(folder, baseline, config, gaps):
    if gaps or baseline is None:
        return None, [], 'planning gaps' if gaps else 'full run requested'
    try:
        old, new = inventory(baseline), inventory(folder)
    except (OSError, ValueError):
        return None, [], 'cannot compare trees'
    changes = sorted(k for k in old.keys() | new.keys() if old.get(k)!=new.get(k))
    if not changes or old.keys()!=new.keys():
        return None, changes, 'no change or file set changed'
    pages = {b['page'] for b in config.values()}
    if any('/' in k or not k.endswith('.html') or k not in pages for k in changes):
        return None, changes, 'shared or unknown change'
    return {m for m,b in config.items() if b['page'] in changes}, changes, 'mapped page edit'

def diagnostic(folder, loc, message):
    file = 'product.md'
    if isinstance(loc,str) and loc.startswith('journeys.md:'):
        file, number = loc.split(':')
        loc = int(number)
    if isinstance(loc,int):
        source = (folder/file).read_text(encoding='utf8').splitlines()[loc-1]
        return dict(location=f'{file}:{loc}',source=source,reason=message)
    return dict(location=str(loc),reason=message)

def prepare(folder, baseline=None):
    project, config = compile_pack(folder)
    journeys, _ = plan(folder)
    gaps = [diagnostic(folder,*g) for g in journeys['gaps']]
    if not journeys['journeys']:
        gaps.append(dict(location='journeys.md',reason='provide at least one valid journey'))
    modules, changes, reason = selection(folder,baseline,config,gaps)
    rows = []
    for c in project['cases']:
        for width in project['widths']:
            row = dict(c,width=width)
            if modules is not None and c['module'] not in modules:
                row.update(status='skipped',reason='unchanged standalone page')
            rows.append(row)
    return dict(scope='full' if modules is None else 'focused',changes=changes,
                reason=reason,gaps=gaps,cases=rows,journeys=journeys['journeys']),config

def exercise(folder,config,report):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
        report['chromium'] = browser.version
        for group in ('cases','journeys'):
            for row in report[group]:
                if row['status']=='skipped':
                    continue
                try:
                    if group=='cases':
                        visit(browser,folder,config,row,report['fixed'],False)
                    else:
                        follow(browser,folder,config,row,report['fixed'])
                except Exception as exc:
                    row.update(status='blocked',reason=type(exc).__name__)
        browser.close()

def run(folder,baseline=None,fixed=False,execute=False):
    folder = folder.resolve()
    try:
        report,config = prepare(folder,baseline)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
        report = dict(scope='unavailable',changes=[],reason='invalid pack',cases=[],journeys=[],
                      gaps=[dict(location='project inputs',reason=str(exc)[:200])])
    report.update(fixed=fixed,mode='browser' if execute else 'plan')
    rows = report['cases']+report['journeys']
    if execute and rows:
        try:
            exercise(folder,config,report)
        except Exception as exc:
            report['gaps'].append(dict(location='runner',reason=type(exc).__name__))
        for row in rows:
            for item in [row,*row.get('steps',[])]:
                if item['status']=='planned':
                    item.update(status='blocked',reason='execution unavailable')
    report['counts'] = dict(Counter(r['status'] for r in rows))
    return report

def outcome(report):
    if report['gaps'] or report['counts'].get('blocked') or not report['cases']:
        return 2
    return int('fail' in report['counts'])

def render(report):
    def e(value):
        return escape(str(value))
    parts = ['<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
             '<title>ReproPilot regression</title><style>body{font:16px/1.55 system-ui;color:#19324a;margin:4% auto;padding:0 4%;max-width:1080px}table{width:100%;border-collapse:collapse}td,th{text-align:left;padding:.55em;border-bottom:1px solid #ccd9df;overflow-wrap:anywhere}strong{color:#933412}section{overflow:auto}p{overflow-wrap:anywhere}</style>',
             '<h1>ReproPilot · '+e(report['mode'])+'</h1>',
             f"<p>{e(report['scope'])} · {e(report['reason'])} · fixed flag {e(report['fixed'])}</p>",
             '<p>Changed files detected · '+e(', '.join(report['changes']) or 'none listed')+'</p>',
             '<p>'+' · '.join(f"{k} {report['counts'].get(k,0)}" for k in ('pass','fail','blocked','skipped','planned'))+'</p>',
             '<p>Journeys count once. Skipped checks remain unverified. No visual comparison.</p>',
             f"<h2>Gaps ({len(report['gaps'])})</h2>"]
    for gap in report['gaps']:
        parts.append(f"<p><strong>{e(gap['location'])}</strong> · {e(gap['reason'])} · {e(gap.get('source',''))}</p>")
    for group in ('cases','journeys'):
        parts.append('<h2>'+group.title()+'</h2><section><table><tr><th>Check<th>Width<th>Status<th>Source<th>Evidence</tr>')
        for r in sorted(report[group],key=lambda r:r['status'] not in ('fail','blocked')):
            details = [r.get('reason','')]
            for s in r.get('steps',[r]):
                details.append(f"{s['module']} {s['id']} · {s['status']} · expected {s['expected']} · observed {s.get('actual','—')} · overflow {s.get('overflow_px','—')} · errors {s.get('errors',[])} "+s.get('reason',''))
            cells = [r['id'],r['width'],r['status'],f"{r['line']} · {r['source']}",' / '.join(filter(None,details))]
            parts.append('<tr>'+''.join('<td>'+e(v)+'</td>' for v in cells)+'</tr>')
        parts.append('</table></section>')
    return '\n'.join(parts)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path,nargs='?',default=DEMO)
    parser.add_argument('--baseline',type=Path)
    parser.add_argument('--fixed',action='store_true')
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--html',type=Path)
    args=parser.parse_args()
    result=run(args.folder,args.baseline,args.fixed,args.execute)
    if args.html:
        with args.html.open('x',encoding='utf8') as f:
            f.write(render(result))
    print(json.dumps(result,indent=2))
    raise SystemExit(outcome(result))

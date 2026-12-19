"""Conservative page-level selection for trusted, independent static fixtures."""
import argparse
import hashlib
import json
import os
from collections import Counter
from pathlib import Path
from html import escape
from qa_trace import trace
from intake import source_name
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
    for binding in config.values():
        page = binding.get("page")
        if not isinstance(page,str) or page not in new or "/" in page or not page.endswith(".html"):
            return None, changes, "noncanonical or missing page"
    pages = {b['page'] for b in config.values()}
    if any('/' in k or not k.endswith('.html') or k not in pages for k in changes):
        return None, changes, 'shared or unknown change'
    return {m for m,b in config.items() if b['page'] in changes}, changes, 'mapped page edit'

def diagnostic(folder, loc, message):
    file = source_name(folder)
    if isinstance(loc,str) and loc.startswith(('journeys.md:', 'documents/')):
        file, number = loc.rsplit(':',1)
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
                        visit(browser,folder,config,row,report['fixed'],report['visual_requested'])
                    else:
                        follow(browser,folder,config,row,report['fixed'],report['visual_requested'])
                except Exception as exc:
                    row.update(status='blocked',reason=type(exc).__name__)
        browser.close()

def run(folder,baseline=None,fixed=False,execute=False,visual=False):
    folder = folder.resolve()
    try:
        report,config = prepare(folder,baseline)
    except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError) as exc:
        report = dict(scope='unavailable',changes=[],reason='invalid pack',cases=[],journeys=[],
                      gaps=[dict(location='project inputs',reason=str(exc)[:200])])
    report.update(visual_requested=visual,fixed=fixed,mode='browser' if execute else 'plan')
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
    if report['scope']!='unavailable':
        trace(folder,report,config)
    return report

def outcome(report):
    if report['gaps'] or report['counts'].get('blocked') or not report['cases']:
        return 2
    if 'fail' in report['counts']:
        return 1
    allowed={'planned'} if report['mode']=='plan' else {'pass'}
    states=set(report.get('frames',{}))
    if report.get('scope')=='focused':
        states.discard('skipped')
    states.update(report.get('journey_frames',{}))
    return 3 if states-allowed else 0

def render(report):
    def e(value):
        return escape(str(value))
    styles = """
    *{box-sizing:border-box}body{font:16px/1.5 system-ui;color:#183343;background:#f5f8fa;
    margin:auto;padding:32px 4%;max-width:1230px}h1,h2{line-height:1.2;letter-spacing:-.03em}
    h1{margin:8px 0 14px}h2{font-size:21px;margin-top:30px}small{font-weight:700;
    letter-spacing:.1em;color:#176967}table{width:100%;border-collapse:collapse;background:white}
    td,th{text-align:left;padding:12px;border-bottom:1px solid #dbe4ea;vertical-align:top}
    th{background:#183343;color:white}td,p{overflow-wrap:anywhere}strong,.fail,.blocked{color:#a32b14}
    .pass{color:#14695c}.skipped,.planned{color:#4d6170}aside{display:flex;gap:8px;flex-wrap:wrap}
    aside div{padding:10px 16px;flex:1;background:white;border:1px solid #dbe4ea;border-radius:9px}
    b{display:block;font-size:24px}td:nth-child(3){font-weight:700}td:nth-child(4){width:28%}
    @media(max-width:800px){body{padding-top:18px}h1{font-size:25px}table,tbody,tr{display:block}
    table{background:transparent}tr:first-child{display:none}tr{margin-bottom:14px;background:white;
    border-radius:10px;padding:10px}td,td:nth-child(4){width:100%;padding:6px;display:block}
    td:before{content:attr(data-label);display:block;color:#4d6170;font-size:12px;font-weight:600}
    aside div{padding:8px 12px}b{font-size:20px}}
    """
    parts = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">',
             '<title>ReproPilot regression</title><style>'+styles+'</style>',
             '<small>REPROPILOT / '+e(report['mode'].upper())+'</small>',
             '<h1>'+e(report['scope'].capitalize())+' regression '+('plan' if report['mode']=='plan' else 'results')+'</h1>',
             f"<p>{e(report['reason'].capitalize())} · {'Fixed flag enabled' if report['fixed'] else 'Default fixture mode'}</p>",
             '<p>Changed files detected · '+e(', '.join(report['changes']) or 'none listed')+'</p>',
             '<h2>Functional checks</h2>',
             '<aside>'+''.join(f"<div class='{k}'><b>{report['counts'].get(k,0)}</b>{k.title()}</div>" for k in ('pass','fail','blocked','skipped','planned'))+'</aside>',
             '<p>Journeys count once. Skipped checks remain unverified.</p>',
             ]
    if report.get('visual_requested'):
        for key,title in (('frames','Standalone frames'),('journey_frames','Journey step frames')):
            counts=report.get(key,{})
            parts.append('<h2>'+title+'</h2>')
            parts.append('<p>'+ ' · '.join(f"{counts.get(k,0)} {k}" for k in
                ('pass','review','blocked','missing','planned','skipped'))+'</p>')
            if not counts or set(counts)-{'pass'}:
                parts.append('<strong>Visual checks incomplete or awaiting review</strong>')
    parts.append(f"<h2>Planning and execution gaps ({len(report['gaps'])})</h2>")
    for gap in report['gaps']:
        parts.append(f"<p><strong>{e(gap['location'])}</strong> · {e(gap['reason'])} · {e(gap.get('source',''))}</p>")
    parts.append('<h2>Product requirements · '+e(report.get('product_source','unavailable'))+'</h2>')
    parts.append('<p>Mapped lines have generated cases. Check execution status separately.</p>')
    for module,info in report.get('trace',{}).items():
        frames=' · '.join(f'{k} {v}' for k,v in info['frames'].items()) or 'none requested or available'
        steps=' · '.join(f'{k} {v}' for k,v in info.get('journey_frames',{}).items()) or 'none requested or available'
        summary=f'<br>Journey step frames · {e(steps)}' if report.get('visual_requested') else ''
        parts.append(f"<p><b>{e(module or 'Unassigned')}</b>Mapped lines {e(info['mapped'])} · Unresolved lines {e(info['unresolved'])}<br>Standalone frames · {e(frames)}{summary}</p>")
    for group in ('cases','journeys'):
        parts.append('<h2>'+group.title()+'</h2><section><table><tr><th>Check<th>Width<th>Status<th>Source<th>Evidence</tr>')
        for r in sorted(report[group],key=lambda r:r['status'] not in ('fail','blocked')):
            details = [r.get('reason','')]
            for s in r.get('steps',[r]):
                details.append(f"{s['module']} {s['id']} · {s['status']} · expected {s['expected']} · observed {s.get('actual','—')} · overflow {s.get('overflow_px','—')} · errors {s.get('errors',[])} "+s.get('reason',''))
                if s.get('session_match'):
                    details.append('Session matched after submit' if s is r['steps'][0] else 'Session matched on arrival')
                if s.get('outgoing_session_match'):
                    details.append('Session matched after submit')
                if 'frame' in s:
                    v=s['visual']
                    details.append(s['frame']+' · '+v['status']+' '+v.get('reason',''))
                    if 'changed_pixels' in v:
                        details.append(str(v['changed_pixels'])+' changed pixels')
                    if v.get('bounds'):
                        details.append('Changed region [left, top, right, bottom) '+str(v['bounds']))
            cells = [r['id'],r['width'],r['status'],f"{r['line']} · {r['source']}",' / '.join(filter(None,details))]
            labels = ('Check','Width','Status','Source','Evidence')
            parts.append('<tr>'+''.join(f'<td data-label="{label}" class="{e(r["status"]) if label=="Status" else ""}">'+e(v)+'</td>' for label,v in zip(labels,cells))+'</tr>')
        parts.append('</table></section>')
    return '\n'.join(parts)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path,nargs='?',default=DEMO)
    parser.add_argument('--baseline',type=Path)
    parser.add_argument('--fixed',action='store_true')
    parser.add_argument('--execute',action='store_true')
    parser.add_argument('--visual',action='store_true')
    parser.add_argument('--html',type=Path)
    args=parser.parse_args()
    result=run(args.folder,args.baseline,args.fixed,args.execute,args.visual)
    if args.html:
        with args.html.open('x',encoding='utf8') as f:
            f.write(render(result))
    print(json.dumps(result,indent=2))
    raise SystemExit(outcome(result))

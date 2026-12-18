from qa_trace import normalize
from intake import records
import hashlib
"""Compile supported product rules into cases. Never run code from an input pack in logic mode."""
import argparse, csv, json, os, re, subprocess, tomllib
from collections import Counter
from pathlib import Path
from run import ROOT, check_frame

DEMO = ROOT / 'projects/demo'

def expand(rule, defaults, success):
    def row(kind, expected, **values):
        if any(k not in defaults and not isinstance(v, bool) for k,v in values.items()):
            raise ValueError('missing example field')
        return kind, expected, defaults | values

    if m := re.fullmatch(r'Valid input shows "([^"]+)"\.',rule):
        yield row('functional',m[1])
    elif m := re.fullmatch(r'(\w+) is required\. Show "([^"]+)"\.',rule):
        yield row('negative',m[2],**{m[1]:''})
    elif m := re.fullmatch(r'Reject (invalid Email|non-numeric \w+) with "([^"]+)"\.',rule):
        yield row('negative',m[2],**{m[1].split()[-1]:'invalid'})
    elif m := re.fullmatch(r'When (\w+) is checked, (?:(\w+) is required\. Show|show) "([^"]+)"\.',rule):
        blank = {m[2]:''} if m[2] else {}
        for enabled in (True,False):
            yield row('conditional',m[3] if enabled else success,**(blank | {m[1]:enabled}))
        if blank:
            yield row('conditional',success,**{m[1]:True})
    else:
        chars = re.fullmatch(r'(\w+) must contain (\d+) to (\d+) characters\. Show "([^"]+)" outside this range\.',rule)
        m = chars or re.fullmatch(r'(\w+) must be between (\d+) and (\d+)\. Show "([^"]+)" otherwise\.',rule)
        if not m:
            raise ValueError('unsupported rule')
        lo,hi = int(m[2]),int(m[3])
        if lo > hi or (chars and (hi > 1024 or lo < 1)):
            raise ValueError('unsupported range')
        for n in sorted({lo-1,lo,hi,hi+1}):
            yield row('boundary',success if lo <= n <= hi else m[4],**{m[1]:'1'*n if chars else str(n)})

def compile_pack(folder):
    config = tomllib.loads((folder/'project.toml').read_text(encoding='utf8'))
    widths = config.pop('widths')
    if not widths or any(type(w)!=int or not 240<=w<=3840 for w in widths):
        raise ValueError('Invalid widths')
    defaults = {name:{} for name in config}
    with (folder/'examples.csv').open(encoding='utf8',newline='') as f:
        for r in csv.DictReader(f):
            fields = defaults[r['module']]
            if r['field'] in fields:
                raise ValueError('Duplicate example field')
            fields[r['field']] = r['value']
    sources = {}
    rules, gaps, cases, seen = [], [], [], set()
    identities, constraints = {}, {}
    for line,module,original,key,rule in records(folder):
        if rule is None:
            if module not in config:
                gaps.append([line,'unmapped module'])
            continue
        if not key:
            digest = hashlib.sha256(f'{module}/{rule}'.encode()).hexdigest()[:12]
            key = f'auto-{digest}'
        if isinstance(line,str):
            if key in identities:
                raise ValueError(f'Duplicate ID {key} at {identities[key]} and {line}')
            identities[key]=line
            normalized=normalize(rule)
            prefix=normalized.partition('"')[0].strip()
            slot=(module,re.sub(r' (must contain|must be between) .*',r' \1',prefix))
            if '"' in normalized and slot in constraints:
                previous,location=constraints[slot]
                if previous!=normalized:
                    raise ValueError(f'Conflicting rules at {location} and {line}')
            constraints[slot]=(normalized,line)
        if not re.fullmatch('[A-Za-z0-9_-]+',key) or key in seen or module not in config or not rule:
            gaps.append([line,'check module, unique ID and requirement'])
            continue
        seen.add(key)
        sources[key] = original
        rules.append((line,module,key,normalize(rule)))
    for name in config:
        successes = [m[1] for _,mod,_,rule in rules if mod==name and
                      (m:=re.fullmatch(r'Valid input shows "([^"]+)"\.',rule))]
        if len(successes)!=1:
            gaps.append([name,'need exactly one valid input result'])
            continue
        for line,mod,key,rule in rules:
            if mod != name:
                continue
            try:
                rows = list(expand(rule,defaults[name],successes[0]))
            except ValueError as error:
                gaps.append([line,str(error)])
                continue
            for i,(kind,expected,fields) in enumerate(rows,1):
                cases.append(dict(id=f'{key}-{i}',module=name,line=line,source=sources[key],rule=rule,
                                  kind=kind,expected=expected,fields=fields,status='planned'))
    return dict(gaps=gaps,cases=cases,widths=sorted(set(widths))),config

def logic(cases,fixed):
    cmd = ['node',str(DEMO/'check.cjs')] + (['--fixed'] if fixed else [])
    result = subprocess.run(cmd,input=json.dumps(cases),text=True,capture_output=True,check=True,timeout=10)
    for c,actual in zip(cases,json.loads(result.stdout),strict=True):
        c.update(actual=actual,status='pass' if actual==c['expected'] else 'fail')

def submit(page,binding,c,errors):
    for field,value in c['fields'].items():
        locator = page.get_by_label(binding.get('labels',{}).get(field,field),exact=True)
        if isinstance(value,bool):
            locator.set_checked(value)
        else:
            locator.fill(value)
    page.get_by_role('button',name=binding['button'],exact=True).click()
    page.wait_for_function("""() => !document.querySelector('[aria-busy="true"]')""")
    target = page.get_by_role('status')
    target.wait_for(state='visible')
    page.evaluate('document.fonts.ready')
    actual = target.inner_text().strip()
    overflow = page.evaluate('document.documentElement.scrollWidth-innerWidth')
    c.update(actual=actual,overflow_px=overflow,errors=errors,
             status='pass' if actual==c['expected'] and overflow<=0 and not errors else 'fail')

def visit(browser,folder,config,c,fixed,visual):
    binding = config[c['module']]
    path = (folder/binding['page']).resolve()
    if path.parent!=folder or not path.is_file() or path.suffix!='.html':
        raise ValueError('invalid fixture')
    page = browser.new_page(viewport={'width':c['width'],'height':720},service_workers='block')
    try:
        page.set_default_timeout(2500)
        page.route('**/*',lambda route: route.continue_() if route.request.url.startswith('file:') else route.abort())
        errors = []
        page.on('pageerror',lambda e: errors.append(type(e).__name__))
        page.goto(path.as_uri()+('?fixed' if fixed else ''))
        submit(page,binding,c,errors)
        if visual:
            ref = folder/'frames'/f"{c['id']}-{c['width']}.png"
            c['visual'] = check_frame(ref,page)
    finally:
        page.close()

def execute(folder,mode,fixed=False,visual=False):
    folder = folder.resolve()
    report,config = compile_pack(folder)
    cases = report['cases']
    report.update(mode=mode,fixed=fixed,visual_requested=visual)
    if mode=='browser':
        cases = report['cases'] = [dict(c,width=w) for c in cases for w in report['widths']]
    try:
        if mode=='logic':
            if folder!=DEMO.resolve():
                raise ValueError('demo logic only')
            logic(cases,fixed)
        elif mode=='browser':
            from playwright.sync_api import sync_playwright
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
                for c in cases:
                    try:
                        visit(browser,folder,config,c,fixed,visual)
                    except Exception as e:
                        c.update(status='blocked',reason=type(e).__name__)
                browser.close()
    except Exception as e:
        report['gaps'].append(['runner',type(e).__name__+': '+str(e).splitlines()[0][:180]])
        for c in cases:
            if c['status']=='planned':
                c.update(status='blocked')
    report['counts'] = dict(Counter(c['status'] for c in cases))
    report['modules'] = {name:dict(Counter(c['status'] for c in cases if c['module']==name))
                         for name in config}
    return report

def outcome(r):
    if not r['cases'] or r['gaps'] or r['counts'].get('blocked'):
        return 2
    if r['counts'].get('fail'):
        return 1
    if r['visual_requested'] and any(c.get('visual',{}).get('status')!='pass' for c in r['cases']):
        return 3
    return 0

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path,nargs='?',default=DEMO)
    parser.add_argument('--mode',choices=['plan','logic','browser'],default='plan')
    parser.add_argument('--fixed',action='store_true')
    parser.add_argument('--visual',action='store_true')
    args=parser.parse_args()
    if args.visual and args.mode!='browser':
        parser.error('Visual checks need browser mode')
    r=execute(args.folder,args.mode,args.fixed,args.visual)
    print(json.dumps(r,indent=2))
    raise SystemExit(outcome(r))

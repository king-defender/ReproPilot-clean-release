"""Trace product lines and standalone screenshots without reading external links."""
import re
from collections import Counter

def heading(line):
    match = re.fullmatch(r'#{1,6}\s+(.+)',line.strip())
    return match[1].strip() if match else None

def normalize(rule):
    patterns = [
        (r'If (\w+) is empty, display ', r'\1 is required. Show '),
        (r'On success, display ', 'Valid input shows '),
        (r'When the form is submitted successfully, then show ', 'Valid input shows '),
        (r'When (\w+) is blank, then show ', r'\1 is required. Show '),
        (r'If (\w+) is selected and (\w+) is blank, show ', r'When \1 is checked, \2 is required. Show '),
        (r'If (\w+) is selected, show ', r'When \1 is checked, show '),
    ]
    for pattern, replacement in patterns:
        if re.match(pattern,rule):
            return re.sub(pattern,replacement,rule)
    m = re.fullmatch(r'If (\w+) is outside (\d+) to (\d+) inclusive, show ("[^"]+")\.',rule)
    if m:
        return f'{m[1]} must be between {m[2]} and {m[3]}. Show {m[4]} otherwise.'
    return rule

def trace(folder,report,config):
    rows=report['cases']
    covered={r['line'] for r in rows}
    modules={m:dict(mapped=[],unresolved=[],frames={}) for m in config}
    current=""
    for number,line in enumerate((folder/'product.md').read_text(encoding='utf8').splitlines(),1):
        if not line.strip():
            continue
        title=heading(line)
        if title is not None:
            current=title
            modules.setdefault(current,dict(mapped=[],unresolved=[],frames={}))
            continue
        info=modules.setdefault(current,dict(mapped=[],unresolved=[],frames={}))
        info['mapped' if number in covered else 'unresolved'].append(number)
    report['trace']=modules
    if not report['visual_requested']:
        return
    expected=set()
    for row in rows:
        name=f"{row['id']}-{row['width']}.png"
        expected.add(name)
        row['frame']='frames/'+name
        if row['status'] in ('skipped','blocked'):
            row['visual']=dict(status=row['status'])
        elif 'visual' not in row:
            row['visual']=dict(status='planned' if (folder/row['frame']).is_file() else 'missing')
    report['frames']=dict(Counter(r['visual']['status'] for r in rows))
    for module,info in modules.items():
        info['frames']=dict(Counter(r['visual']['status'] for r in rows if r['module']==module))
    for file in sorted((folder/'frames').glob('*.png')):
        if file.name not in expected:
            report['gaps'].append(dict(location='frames/'+file.name,reason='no matching case and width'))

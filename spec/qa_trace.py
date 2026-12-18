"""Trace product lines and standalone screenshots without reading external links."""
import re
from collections import Counter

from intake import records, source_name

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
    report['product_source']=source_name(folder)
    for number,current,_,_,rule in records(folder):
        info=modules.setdefault(current,dict(mapped=[],unresolved=[],frames={}))
        if rule is None:
            continue
        info['mapped' if number in covered else 'unresolved'].append(number)
    report['trace']=modules
    if not report['visual_requested']:
        return
    def inventory(items, directory, key):
        expected=set()
        for item,filename in items:
            expected.add(filename)
            item['frame']=filename
            if item['status'] in ('skipped','blocked'):
                item['visual']=dict(status=item['status'])
            elif 'visual' not in item:
                state='planned' if (folder/filename).is_file() else 'missing'
                if report['mode']=='browser':
                    state='blocked'
                item['visual']=dict(status=state)
        report[key]=dict(Counter(item['visual']['status'] for item,_ in items))
        for file in sorted((folder/directory).glob('*.png')):
            name=file.relative_to(folder).as_posix()
            if name not in expected:
                report['gaps'].append(dict(location=name,reason='no matching case and width'))

    from journey import frame_name
    inventory([(r,f"frames/{r['id']}-{r['width']}.png") for r in rows],'frames','frames')
    steps=[(step,frame_name(j,n)) for j in report['journeys'] for n,step in enumerate(j['steps'],1)]
    inventory(steps,'frames/journeys','journey_frames')
    for module,info in modules.items():
        info['frames']=dict(Counter(r['visual']['status'] for r in rows if r['module']==module))
        info['journey_frames']=dict(Counter(s['visual']['status'] for s,_ in steps if s['module']==module))

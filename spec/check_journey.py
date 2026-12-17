"""Run against the trusted demo only."""
import os
from journey import plan, follow, DEMO, sync_playwright

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
    for fault in ('prerequisite','query','link'):
        report,config=plan(DEMO)
        row=report['journeys'][0]
        first,last=row['steps']
        if fault=='prerequisite':
            first['expected']='Impossible'
        elif fault=='query':
            config['Login']['next_fixed_query']='journey'
        else:
            config['Login']['next_link']='Missing'
        try:
            follow(browser,DEMO.resolve(),config,row,True)
        except Exception as e:
            assert fault=='link' and type(e).__name__=='TimeoutError'
            print(fault,type(e).__name__)
        else:
            assert fault!='link' and row['status']=='fail' and last['status']=='blocked'
            assert last['reason']==('prerequisite failed' if fault=='prerequisite' else 'destination query mismatch')
            print(fault,last['reason'])
    browser.close()

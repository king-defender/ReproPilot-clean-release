"""Check that plausible guest text cannot hide missing or wrong session state."""
import os
import shutil
import tempfile
from pathlib import Path
from journey import DEMO, follow, plan, sync_playwright

def check(browser, root, phase, fault, widths=(375,)):
    folder = root / (phase + fault)
    shutil.copytree(DEMO, folder)
    page = folder / ('login.html' if phase == 'submit' else 'checkout.html')
    script = "sessionStorage.removeItem('demoRole')" if fault == 'lost' else (
        "sessionStorage.setItem('demoRole', 'unexpected')")
    if phase == 'submit':
        script = f"document.querySelector('button').addEventListener('click', () => {script})"
    with page.open('a', encoding='utf8') as output:
        output.write(f'<script>{script}</script>')
    report, config = plan(folder)
    assert not report['gaps']
    selected = [j for j in report['journeys'] if j["width"] in widths]
    assert {j['id'] for j in selected} == {'Suspended','Member'}
    for row in selected:
        follow(browser, folder, config, row, True)
        first, last = row['steps']
        assert row['status']=='fail' and last['status']=='blocked'
        assert 'actual' not in last
        assert first['session_match'] == (phase=='arrival')
        if phase=='arrival':
            assert last['session_match'] is False
        else:
            assert first['status']=='fail'
        print(row["width"], row["id"], phase, fault, 'detected before checkout submission')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
        browser=p.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
        for phase in ('submit','arrival'):
            for fault in ('lost','wrong'):
                check(browser, Path(tmp).resolve(), phase, fault)
        browser.close()

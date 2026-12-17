"""Offline regression for delayed status and corrupt reference frames."""
import os
from tempfile import TemporaryDirectory
from pathlib import Path
from playwright.sync_api import sync_playwright
from project import visit
from run import exercise, ROOT

with TemporaryDirectory() as directory, sync_playwright() as p:
    folder = Path(directory)
    (folder/'form.html').write_text('''<button>Go</button><p role="status">OK</p>
    <script>document.querySelector('button').onclick=()=>{
      const result=document.querySelector('p')
      result.setAttribute('aria-busy','true')
      setTimeout(()=>{result.textContent='Wrong';result.removeAttribute('aria-busy')},300)
    }</script>''')
    (folder/'frames').mkdir()
    (folder/'frames/X-375.png').write_bytes(b'corrupt')
    (folder/'tabs-12-375.png').write_bytes(b'corrupt')
    browser=p.chromium.launch(executable_path=os.getenv('CHROME_BIN'))
    row=dict(id='X',module='Form',fields={},width=375,expected='OK')
    visit(browser,folder,{'Form':dict(page='form.html',button='Go')},row,False,True)
    assert row['actual']=='Wrong' and row['status']=='fail' and row['visual']['status']=='blocked', row
    tab=dict(page='tabs.html',line=12,width=375,steps=['Click Saved'],check='Selected',expected='Saved')
    exercise(browser,tab,folder,False)
    assert tab['status']=='fail' and tab['visual']['status']=='blocked', tab
    print(browser.version,row,tab)
    browser.close()

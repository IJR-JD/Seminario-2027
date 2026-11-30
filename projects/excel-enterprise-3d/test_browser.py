# Optional: pip install playwright; playwright install chromium
# Set CHROMIUM to a local browser executable, if needed.
import io, os, threading, tempfile
from pathlib import Path
from http.server import ThreadingHTTPServer
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright, expect
from server import Handler

http=ThreadingHTTPServer(('127.0.0.1',0),Handler)
threading.Thread(target=http.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{http.server_port}'
try:
    with tempfile.TemporaryDirectory() as td, sync_playwright() as p:
        args={'headless':True,'args':['--no-sandbox','--enable-unsafe-swiftshader']}
        if os.environ.get('CHROMIUM'):args['executable_path']=os.environ['CHROMIUM']
        browser=p.chromium.launch(**args)
        pages=[browser.new_page(accept_downloads=True) for _ in range(2)]
        for page in pages:
            page.goto(url);expect(page.locator('#produced')).to_have_text('60')
            page.locator('#room').fill('BROWSER');page.locator('#join').click();expect(page.locator('#sync')).to_have_text('BROWSER · REV 0')
        a,b=pages
        for page,role,edits in [(a,'Operations',{'B2':5,'B3':'=B2*2'}),(b,'Sales',{'B3':90})]:
            page.locator('#role').select_option(role)
            with page.expect_download() as d:page.locator('#download').click()
            path=Path(td)/(role+'.xlsx');d.value.save_as(str(path))
            w=load_workbook(path)
            for cell,val in edits.items():w.active[cell]=val
            w.save(path);w.close()
            page.locator('#file').set_input_files(str(path));page.locator('#apply').click()
            expect(page.locator('#message')).to_contain_text('Cambios aceptados')
        for page in pages:
            expect(page.locator('#sync')).to_have_text('BROWSER · REV 2')
            expect(page.locator('#produced')).to_have_text('100');expect(page.locator('#sold')).to_have_text('90');expect(page.locator('#stock')).to_have_text('10')
        print('PASS browser: two independent sessions, downloaded XLSX edited and uploaded, synchronized KPI and revisions')
        # This is not a graphics pass unless the actual Three.js scene loaded.
        if a.locator('#scene canvas').count():
            expect(a.locator('#scene')).to_have_attribute('data-machines','5');expect(a.locator('#scene')).to_have_attribute('data-workers','10');expect(a.locator('#scene')).to_have_attribute('data-crates','1');expect(a.locator('#scene')).to_have_attribute('data-trucks','5')
            expect(b.locator('#scene')).to_have_attribute('data-revision','2');print('PASS Three.js scene state')
        else:
            print('BLOCKED Three.js/WebGL: '+a.locator('#graphics-error').text_content())
        browser.close()
finally:http.shutdown();http.server_close()

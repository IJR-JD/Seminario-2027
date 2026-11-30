"""Browser acceptance test for static GitHub Pages edition."""
import os, threading, tempfile
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from openpyxl import load_workbook
from playwright.sync_api import sync_playwright, expect
root=Path(__file__).resolve().parents[2]
http=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=http.serve_forever,daemon=True).start()
url=f'http://127.0.0.1:{http.server_port}/projects/excel-enterprise-3d/'
try:
    with tempfile.TemporaryDirectory() as td,sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox','--enable-unsafe-swiftshader'])
        ctx=browser.new_context(accept_downloads=True)
        a,b=ctx.new_page(),ctx.new_page()
        for page in [a,b]:
            page.goto(url);expect(page.locator('#produced')).to_have_text('60',timeout=30000)
            expect(page.locator('#network-status')).to_contain_text('Local practice')
        with a.expect_download(timeout=45000) as d:a.locator('#download').click()
        path=Path(td)/'Operations.xlsx';d.value.save_as(str(path))
        w=load_workbook(path);w.active['B2']=5;w.active['B3']='=B2*2';w.save(path);w.close()
        a.locator('#file').set_input_files(str(path));a.locator('#apply').click()
        expect(a.locator('#message')).to_contain_text('Cambios aceptados',timeout=30000)
        for page in [a,b]:
            expect(page.locator('#produced')).to_have_text('100')
            expect(page.locator('#scene')).to_have_attribute('data-machines','5',timeout=45000)
            expect(page.locator('#scene')).to_have_attribute('data-workers','10')
            expect(page.locator('#scene canvas')).to_have_count(1)
        print('PASS static Pages: actual XLSX formula, two tabs, 3D scene updated')
        browser.close()
finally:http.shutdown();http.server_close()

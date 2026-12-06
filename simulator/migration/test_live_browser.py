from pathlib import Path
from playwright.sync_api import sync_playwright
import numpy as np
HERE=Path(__file__).resolve().parent
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    for width,height in [(1440,1000),(390,844)]:
        page=b.new_page(viewport={'width':width,'height':height},accept_downloads=True);err=[];page.on('pageerror',lambda e:err.append(str(e)))
        page.set_content((HERE/'migration-preview.html').read_text(),wait_until='domcontentloaded');page.wait_for_function('typeof flowDiagnostics==="function" && flowDiagnostics().rendered>0')
        page.locator('#custom-region').select_option('Gaul_Germany');page.locator('#custom-supply').fill('60');page.locator('#custom-demand').fill('115');page.locator('#custom-run').click();page.wait_for_function('document.querySelector("#scenario").value==="custom-static"',timeout=120000)
        assert '6,865.37' in page.locator('#metricstrip').inner_text();assert len(page.evaluate('flowDiagnostics().exactFlow'))==2208
        with page.expect_download() as download:page.locator('#download-frame').click()
        assert download.value.suggested_filename=='annona-custom-static-ssp-1.csv'
        page.locator('#custom-kind').select_option('dynamic');page.locator('#custom-region').select_option('Iberia');page.locator('#custom-supply').fill('50');page.locator('#custom-demand').fill('125');page.locator('#custom-run').click();page.wait_for_function('document.querySelector("#scenario").value==="custom-dynamic"',timeout=120000)
        assert page.locator('#period').get_attribute('max')=='12';page.locator('#period').fill('6');assert 'Period 6 of 12' in page.locator('#period-label').inner_text();assert 'live, user-defined' in page.locator('#mode-note').inner_text();page.locator('#method').select_option('lagged_lp');assert 'SSP' in page.locator('#mode-label').inner_text()
        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1');assert not err,err;assert page.locator('#top-routes tr').count()>0
        page.screenshot(path=str(HERE/f'live-shock-{width}.png'),full_page=True);print(f'PASS {width}px: embedded Web Worker, SSP/OGD scenario, playback, analytics, CSV export, no page errors',flush=True);page.close()
    b.close()

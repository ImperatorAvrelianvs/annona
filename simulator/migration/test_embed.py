"""Test the actual wrapper's resize code via same-origin srcdoc, since local HTTP navigation is blocked here."""
from pathlib import Path
from html import escape
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[2]
site=ROOT/'website/projects/annona'
qmd=(site/'index.qmd').read_text()
markup=qmd.split('```{=html}\n',1)[1].split('\n```',1)[0]
assert (site/'atlas.html').read_bytes()==(ROOT/'simulator/migration/migration-preview.html').read_bytes()
markup=markup.replace('src="atlas.html"', 'srcdoc="'+escape((site/'atlas.html').read_text(),quote=True)+'"',1)
page_html='<!doctype html><html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="margin:0">'+markup+'</body></html>'
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    for width in (1440,390):
        page=b.new_page(viewport={'width':width,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.set_content(page_html,wait_until='domcontentloaded')
        frame=page.frame_locator('#annona-atlas');frame.locator('#atlas').wait_for()
        page.wait_for_function('document.querySelector("iframe").contentWindow.flowDiagnostics?.().rendered>0',timeout=30000)
        page.wait_for_function('Math.abs(document.querySelector("iframe").clientHeight-document.querySelector("iframe").contentDocument.body.scrollHeight)<=2',timeout=30000)
        frame.locator('[data-mode="bf"]').click();frame.locator('#show-route').click()
        assert 'Costs agree' in frame.locator('#route-result').inner_text();assert not errors,errors
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        print(f'PASS {width}px: same-origin srcdoc embedded atlas loads, resizes, routes and interacts without horizontal overflow',flush=True);page.close()
    b.close()

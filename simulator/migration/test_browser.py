"""Test offline v0.2 component against the frozen numerical backend."""
from pathlib import Path
import itertools, json, time
import numpy as np,pandas as pd
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]
pg=pd.read_csv(ROOT/'results/pgd_convergence.csv');pg=pg[pg.method=='Calibrated step'];st=pd.read_csv(ROOT/'results/static_flows.csv');dyn=np.load(ROOT/'results/dynamic_flows.npz');bf=pd.read_csv(ROOT/'results/bellman_ford.csv')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    for width,height in [(1440,1050),(390,844)]:
        page=browser.new_page(viewport={'width':width,'height':height},device_scale_factor=1);errors=[];requests=[]
        page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda req:requests.append(req.url) if req.url.startswith(('http://','https://')) else None)
        page.set_content((HERE/'migration-preview.html').read_text(),wait_until='domcontentloaded');page.wait_for_function("typeof atlasDiagnostics==='function' && atlasDiagnostics().source==='embedded-wikimedia' && atlasDiagnostics().visible===677 && flowDiagnostics().rendered>0",timeout=30000)
        def state():return page.evaluate('flowDiagnostics()')
        def mode(name):page.locator(f'[data-mode="{name}"]').click()
        def frame(n):page.locator('#period').fill(str(n));page.wait_for_function(f'flowDiagnostics().period==={n}')
        f=state();assert f['kind']=='grain' and np.allclose(f['exactFlow'],st.ssp_kt,atol=1e-8);assert f['maxWidth']<=2.4;assert f['matchedRendered']>0
        page.wait_for_function(f'flowDiagnostics().elapsed>{f["elapsed"]+.1}');assert state()['period']==1
        page.screenshot(path=str(HERE/f'ssp-{width}.png'),full_page=True)
        mode('bf');assert state()['kind']=='information' and state()['round']==0 and state()['reachable']==1 and state()['rendered']==0
        frame(7);assert state()['round']==6 and state()['reachable']==int(bf[(bf.source=='Roma')&(bf['round']==6)].reachable.iloc[0]);assert len(state()['improvingMessages'])>0 and not any(state()['exactFlow']);page.screenshot(path=str(HERE/f'bf-{width}.png'),full_page=True)
        # Every source and destination selectable; the BF route is independent of the allocation arrays.
        assert page.locator('#method option').count()==677 and page.locator('#destination option').count()==677
        sites=pd.read_csv(ROOT/'data/settlements.csv')
        def sid(name):return str(int(sites[sites.display_name==name].iloc[0].id))
        def route_to_end():
            k=int(page.locator('#period').get_attribute('max'));frame(k);return state()
        for source in ['Roma','Alexandria']:
            page.locator('#method').select_option(sid(source));page.locator('#destination').select_option(sid('Alexandria' if source=='Roma' else 'Roma'));f=route_to_end();assert f['reachable']==677 and f['improvingMessages']==[]
            frozen=pd.read_csv(ROOT/f'results/bellman_ford_{source}_distances.csv').iloc[-1].to_numpy();assert np.allclose(f['distances'],frozen)
            assert f['route']['edges'] and f['highlightedPath']==f['route']['edges'] and np.isclose(f['route']['cost'],f['referenceCost']) and not any(f['exactFlow'])
            assert f['demoQuantity']==10 and f['demoPathLength']>0
            page.wait_for_function('flowDiagnostics().particleCount>0')
            assert 'Costs agree' in page.locator('#route-result').inner_text()
        # Western cross-regional route (no change to static optimizer).
        page.locator('#method').select_option(sid('Emporiae'));page.locator('#destination').select_option(sid('Narbo'));f=route_to_end();assert np.isclose(f['route']['cost'],0.088)
        page.locator('#demo-tonnes').fill('999999999');assert state()['demoQuantity']==0 and page.locator('#demo-tonnes').get_attribute('aria-invalid')=='true'
        page.locator('#demo-tonnes').fill('10000');assert state()['demoQuantity']==10
        page.locator('#demo-enabled').uncheck();assert state()['demoQuantity']==0 and state()['highlightedPath'];page.locator('#demo-enabled').check()
        page.locator('#destination').select_option(sid('Emporiae'));assert not state()['highlightedPath'] and state()['demoQuantity']==0
        # Map picking uses explicitly armed origin/destination buttons.
        page.locator('#pick-destination').click();r=page.evaluate(f"atlasDiagnostics().markers.find(p=>p.id==={sid('Roma')})");page.locator('#atlas').click(position={'x':r['x'],'y':r['y']});assert page.locator('#destination').input_value()==sid('Roma')
        f=state();assert f['highlightedPath'] and f['demoQuantity']==10
        page.locator('#method').select_option(sid('Roma'));page.locator('#destination').select_option(sid('Alexandria'));page.locator('#show-route').click();assert state()['highlightedPath'];page.screenshot(path=str(HERE/f'bf-route-{width}.png'),full_page=True)
        mode('pgd');assert state()['kind']=='grain' and state()['round']==1 and not any(state()['exactFlow']);k=int(page.locator('#period').get_attribute('max'));assert k==len(pg);frame(k);assert state()['round']==200000 and np.allclose(state()['exactFlow'],st.pgd_kt,atol=1e-8);assert f"{100*pg.iloc[-1].relative_gap:.2f}%" in page.locator('#metricstrip').inner_text();page.screenshot(path=str(HERE/f'pgd-{width}.png'),full_page=True)
        frame(15);assert state()['round']==int(pg.iloc[14]['round']);assert state()['maxWidth']<=2.4;assert np.any(state()['exactFlow']);page.locator('#speed').select_option('550');page.locator('#play-period').click();page.wait_for_function('flowDiagnostics().period>15');page.locator('#play-period').click();assert not state()['playing']
        mode('ogd');page.locator('#scenario').select_option('shock');frame(24);assert np.allclose(state()['exactFlow'],dyn['shock_ogd_realized_kt'][23],atol=1e-8);assert 'Cumulative regret' in page.locator('#metricstrip').inner_text();page.screenshot(path=str(HERE/f'ogd-{width}.png'),full_page=True)
        for meth in ('oracle','lagged_lp','fixed'):
            page.locator('#method').select_option(meth);frame(24);assert np.allclose(state()['exactFlow'],dyn[f'shock_{meth}'+('_realized' if meth!='oracle' else '')+'_kt'][23],atol=1e-8)
        page.locator('#city').select_option(label='Alexandria · Egypt');page.locator('#focus').click();page.wait_for_function('atlasDiagnostics().zoom>=2.5');page.locator('#fit').click();page.wait_for_function('atlasDiagnostics().visible===677 && atlasDiagnostics().zoom===1');page.locator('#only-city').check();assert state()['rendered']<30;page.locator('#only-city').uncheck()
        # Routing sites should remain accessible, without fictional population or consumption.
        page.locator('#city').select_option(value='50327');assert 'Roma' in page.locator('#name').inner_text()
        idx=page.evaluate("JSON.parse(document.getElementById('data').textContent).nodes.find(n=>!n.economic).id");page.locator('#city').select_option(value=str(idx));assert 'no assigned economy' in page.locator('#region').inner_text();assert 'Not modelled' in page.locator('#stats').inner_text()
        mode('ssp');assert np.allclose(state()['exactFlow'],st.ssp_kt,atol=1e-8);assert state()['kind']=='grain';assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1');assert not errors,errors;assert not requests,requests
        d=page.evaluate('atlasDiagnostics()');assert not any(a['x']<b['x']+b['w'] and a['x']+a['w']>b['x'] and a['y']<b['y']+b['h'] and a['y']+a['h']>b['y'] for a,b in itertools.combinations(d['labels'],2));assert state()['particleCount']<=1400
        print(f"PASS {width}px: 677 vertices, {len(d['labels'])} non-overlapping labels; all four modes and frozen flow arrays; playback; arbitrary BF endpoints, map picking, route recovery, demo particles and bottleneck rejection; routing roles; offline; no JS errors/overflow",flush=True);page.close()
    page=browser.new_page(viewport={'width':1200,'height':900},reduced_motion='reduce');page.set_content((HERE/'migration-preview.html').read_text(),wait_until='domcontentloaded');page.wait_for_function('typeof flowDiagnostics === "function" && flowDiagnostics().rendered>0');assert not page.evaluate('flowDiagnostics().motion');page.locator('[data-mode="bf"]').click();page.locator('#period').fill('5');assert not page.evaluate('flowDiagnostics().motion');print('PASS reduced motion in both visual grammars',flush=True);browser.close()

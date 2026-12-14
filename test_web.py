from playwright.sync_api import sync_playwright
import json, shutil, threading, tempfile, os, sys
from pathlib import Path
import time
import air_web
from contextlib import contextmanager
@contextmanager
def sandbox():
    with tempfile.TemporaryDirectory() as tmp:
        directory=Path(tmp)
        air_web.TAKES=directory
        server=air_web.ThreadingHTTPServer(('127.0.0.1',0),air_web.Handler)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        try:yield 'http://127.0.0.1:'+str(server.server_port)
        finally:
            server.shutdown()
            air_web.readers.shutdown(wait=True)
            air_web.pool.shutdown(wait=True)
            server.server_close()
with sync_playwright() as p, sandbox() as local:
    b=p.chromium.launch(channel="chrome",headless=True,args=['--use-fake-device-for-media-stream'])
    page=b.new_page(viewport={"width":1440,"height":900},permissions=['camera'])
    page.set_default_timeout(16000)
    page.on('pageerror',lambda err:print('ERROR',err,flush=True))
    page.on('console',lambda m:print('console',m.text[:220],flush=True) if m.type=='error' else None)
    def check_controls():
        errors=page.evaluate("""() => {
          const ids='camera alternate mode action cancel undo clear restore history play speed time download help reread'.split(' ');
          ids.push(document.querySelector('#record').hidden?'screen':'record');
          return ids.filter(id=>{
            const el=document.getElementById(id);
            const b=el.getBoundingClientRect();
            return !b.width || b.left<0 || b.bottom>innerHeight+1 || b.right>innerWidth+1 || b.top<0 ||
             el.scrollWidth>el.clientWidth+2 && el.tagName!=='SELECT';
          });
        }""")
        assert not errors,(page.viewport_size,errors)
    page.goto(local)
    page.wait_for_selector('#prompt')
    for w,h in [(1420,781),(1280,640),(1024,600),(820,600),(390,844),(360,640),(768,420),(1440,900)]:
        page.set_viewport_size(dict(width=w,height=h))
        check_controls()
    page.set_viewport_size({'width':1420,'height':781})
    assert page.locator('#mode').input_value()=='auto'
    assert not page.is_checked('#manual')
    check_controls()
    page.click('#alternate')
    page.select_option('#mode','fast')
    page.locator('#ink').focus()
    box=page.locator('#ink').bounding_box()
    x,y=box['x']+box['width']/2,box['y']+box['height']/2
    def stroke(pts):
        page.mouse.move(*pts[0]);page.mouse.down()
        for pt in pts[1:]:page.mouse.move(*pt,steps=10)
        page.mouse.up()
    stroke([(x-100,y+100),(x,y-100),(x+100,y+100)])
    stroke([(x-50,y),(x+50,y)])
    check_controls()
    if '--camera' in sys.argv:
        for _ in range(2):
            page.click('#camera')
            page.wait_for_selector('#live.on',timeout=35000)
            check_controls()
            assert page.inner_text('#stroke')=='2 strokes'
            assert 'Pause' in page.inner_text('#camera')
            page.click('#camera')
            assert 'Resume' in page.inner_text('#camera')
            assert page.inner_text('#stroke')=='2 strokes'
            check_controls()
        page.click('#camera')
        page.wait_for_selector('#live.on')
        page.evaluate("""() => {
          Object.defineProperty(document,'hidden',{configurable:true,value:true})
          document.dispatchEvent(new Event('visibilitychange'))
          delete document.hidden
        }""")
        assert 'Resume' in page.inner_text('#camera')
        assert page.inner_text('#stroke')=='2 strokes'
        check_controls()
        page.click('#camera')
        page.wait_for_selector('#live.on')
        page.keyboard.press('Escape')
        assert 'Resume' in page.inner_text('#camera')
        assert page.inner_text('#stroke')=='2 strokes'
        print('Camera pause/resume preserved both strokes',flush=True)
    page.keyboard.press('z');assert page.inner_text('#stroke')=='1 stroke'
    page.keyboard.press('r');assert page.inner_text('#stroke')=='2 strokes'
    page.click('#undo');assert page.inner_text('#stroke')=='1 stroke'
    page.click('#restore');assert page.inner_text('#stroke')=='2 strokes'
    page.click('#clear');page.click('#restore')
    page.click('#action')
    page.wait_for_selector('#guess:text-is("A")',timeout=45000)
    page.wait_for_selector('#download[href]',timeout=45000)
    with page.expect_download() as down:page.click('#download')
    assert down.value.path().stat().st_size>10000
    print('Auto recognition, restore and movie passed',flush=True)
    page.click('#history')
    page.click('#list button:first-child')
    page.wait_for_selector('#play:enabled')
    page.wait_for_timeout(450)
    print('Studio',page.locator('#guess').inner_text(),flush=True)
    page.click('#play')
    page.wait_for_timeout(500)
    assert page.locator('#time').input_value()!='0'
    page.set_viewport_size({'width':390,'height':844})
    assert page.evaluate('document.documentElement.scrollWidth')<=390
    print('replay and mobile pass',flush=True)
    page.set_viewport_size({'width':1420,'height':781})
    page.select_option('#mode','auto')
    page.click('#alternate')
    stroke([(x-100,y),(x+90,y)])
    page.keyboard.press('Enter')
    page.wait_for_selector('.take:nth-child(2)',state='attached',timeout=35000)
    page.wait_for_selector('#name.saved')
    page.wait_for_selector('#guessTitle:text-is("Local guess")',timeout=30000)
    print('Automatic finish passed',page.inner_text('#guess'),flush=True)
    check_controls()
    original=page.inner_text('#guess')
    page.click('#reread')
    page.wait_for_selector('#reread:text-is("Show first")',timeout=100000)
    page.wait_for_selector('#download[href*="/second/movie"]',timeout=60000)
    alternate=page.inner_text('#guess')
    page.click('#reread')
    assert page.inner_text('#guess')==original
    assert '/second/' not in page.get_attribute('#download','href')
    page.click('#reread')
    assert page.inner_text('#guess')==alternate
    assert '/second/' in page.get_attribute('#download','href')
    print('Both reading and export selections passed',flush=True)
    print(page.evaluate("""async()=>{const {Gate,model}=await import('/hand.mjs');const gate=new Gate();const events=[];for(let t=0;t<7000;t+=40){const event=gate.update(t,t<2200?'Undo':t<3000?'':'Clear all');if(event)events.push(event)};const m=await model();return [events,!!m]}"""),flush=True)
    if '--camera' in sys.argv:
        page.click('#camera')
        page.wait_for_selector('#live.on',timeout=35000)
        print('camera',page.inner_text('#status'),flush=True)
        page.click('#camera')
        print('stopped',page.inner_text('#status'),flush=True)
        page.click('#cancel')
        js=Path('web/hand.mjs').read_text(encoding='utf-8')
        def mock(route):
            route.fulfill(body=js.replace('export function points(detector,video,t){','export function points(detector,video,t){return window.demoHand||null;'),content_type='text/javascript')
        page.route('**/hand.mjs',mock)
        page.reload()
        page.wait_for_selector('#play:enabled')
        page.click('#camera')
        page.wait_for_selector('#live.on')
        def hand(count,offset=0):
            p=[[400,500],[350,460],[310,440],[275,415],[245,385]]
            for j in range(4):
                x=340+j*40
                dx=round((j-1.5)*20)
                p.extend([[x,390],[x,340],[x+dx,305],[x+dx*2,260]] if j<count else [[x,390],[x,350],[x,380],[x,418]])
            page.evaluate("h=>window.demoHand=h",[[x+offset,y] for x,y in p])
        hand(1)
        page.wait_for_selector('#status:text-is("Drawing")')
        assert page.inner_text('#stroke')=='1 stroke'
        hand(1,30)
        page.wait_for_timeout(180)
        hand(0)
        page.wait_for_selector('#status:text-is("Pen lifted")')
        hand(0,210)
        page.wait_for_timeout(230)
        hand(1,210)
        page.wait_for_selector('#status:text-is("Drawing")')
        assert page.inner_text('#stroke')=='2 strokes'
        hand(2,210)
        page.wait_for_selector('#stroke:text-is("1 stroke")')
        hand(4)
        page.wait_for_timeout(2400)
        assert page.inner_text('#stroke')=='1 stroke'
        hand(0)
        page.wait_for_timeout(750)
        hand(4)
        page.wait_for_selector('#stroke:text-is("0 strokes")')
        hand(0)
        page.click('#restore')
        page.check('#manual')
        hand(1)
        page.wait_for_timeout(350)
        assert page.inner_text('#stroke')=='1 stroke'
        page.keyboard.down('Space')
        page.wait_for_selector('#stroke:text-is("2 strokes")')
        page.keyboard.up('Space')
        page.click('#camera')
        print('Hands-free drawing, loose fist, V, palm, restore and optional Space passed',flush=True)
    b.close()

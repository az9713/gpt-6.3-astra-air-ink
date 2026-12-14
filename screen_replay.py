"""Capture only Air ink's presentation tab at deterministic replay times."""
import sys, math, subprocess, os, json
from pathlib import Path
from playwright.sync_api import sync_playwright

def capture(folder,port=8786):
    folder=Path(folder).resolve()
    if not (folder/'guess.txt').is_file():raise ValueError("The take still needs a reading")
    take=folder.parent.name if folder.name=='second' else folder.name
    version='second' if folder.name=='second' else 'first'
    url=f'http://127.0.0.1:{port}/?present={take}&reading={version}'
    fps=24
    tmp=folder/'screen-building.mp4'
    out=folder/'Air ink - screen replay.mp4'
    args=['ffmpeg','-y','-v','error','-f','image2pipe','-framerate',str(fps),'-vcodec','mjpeg','-i','-','-an','-c:v','libx264','-threads','3','-preset','veryfast','-crf','15','-pix_fmt','yuv420p','-movflags','+faststart',str(tmp)]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome',headless=True)
        page=browser.new_page(viewport={'width':1280,'height':720},device_scale_factor=1)
        page.set_default_timeout(45000)
        page.goto(url,timeout=60000)
        page.wait_for_selector('body[data-ready="yes"]')
        end=float(page.locator('#time').get_attribute('max'))
        print('Capturing',folder.name,end,flush=True)
        assert page.locator('#takes').is_hidden() and page.locator('#action').is_hidden()
        def frame(t):
            page.evaluate("""t=>{
                const bar=document.getElementById('time');
                bar.value=t;
                bar.dispatchEvent(new Event('input'));
            }""",t)
            return page.screenshot(type='jpeg',quality=95)
        steps=math.ceil(end*fps)
        with subprocess.Popen(args,stdin=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as encoder:
            try:
                for n in range(steps+1):
                    jpg=frame(min(end,n/fps))
                    if n==0 or n==steps//2 or n==steps:
                        print('Frame',n,'of',steps,flush=True)
                    for _ in range(12 if not n else 1):
                        encoder.stdin.write(jpg)
                guess=page.locator('#guess').inner_text()
                if guess!=(folder/'guess.txt').read_text(encoding='utf-8-sig').strip():
                    raise ValueError('Guess did not appear at the end')
                for _ in range(fps*5):encoder.stdin.write(jpg)
            finally:encoder.stdin.close()
            if encoder.wait():raise RuntimeError('FFmpeg failed')
        browser.close()
    os.replace(tmp,out)
    print(out,flush=True)
if __name__=='__main__':capture(sys.argv[1],int(sys.argv[2]) if len(sys.argv)>2 else 8786)

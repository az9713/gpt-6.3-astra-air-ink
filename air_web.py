"""Loopback-only Air ink studio. No camera or audio upload endpoint."""
import datetime, json, math, os, re, secrets, shutil, sys, threading, urllib.parse, webbrowser, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parent
WEB=ROOT/'web'
TAKES=Path(os.environ.get('AIR_INK_TAKES',ROOT/'takes')).resolve()
TAKES.mkdir(exist_ok=True)
ID=r'\d{8}-\d{6}-\d{6}'
TOKEN=secrets.token_urlsafe(32)
jobs={}
pool=ThreadPoolExecutor(max_workers=1)
readers=ThreadPoolExecutor(max_workers=1)
types={'.html':'text/html; charset=utf-8','.mjs':'text/javascript','.js':'text/javascript','.css':'text/css','.wasm':'application/wasm','.png':'image/png','.mp4':'video/mp4','.json':'application/json','.svg':'image/svg+xml'}
outputs={'ink':'ink.png','movie':'Air ink.mp4','motion':'motion.json','screen':'Air ink - screen replay.mp4'}
recordings={}
job_lock=threading.Lock()
def screen_job(folder,port):
    try:
        from screen_replay import capture
        capture(folder,port)
    except Exception:
        import traceback
        traceback.print_exc()
        recordings[folder]='error'
    else:
        recordings.pop(folder,None)

def reading_info(folder):
    guess=folder/'guess.txt'
    source=folder/'source.txt'
    return dict(screen='ready' if (folder/outputs['screen']).exists() else recordings.get(folder,''),
        guess=guess.read_text(encoding='utf-8-sig').strip() if guess.exists() else '',
        source=source.read_text() if source.exists() else 'Codex',
        video=(folder/'Air ink.mp4').is_file(),state=jobs.get(folder,'ready' if guess.exists() else 'blind'))

def summary(folder):
    second=folder/'second'
    alt=reading_info(second) if (second/'guess.txt').is_file() or second in jobs else None
    return dict(id=folder.name,second=alt,**reading_info(folder))

def second_reading(original):
    folder=original/'second'
    try:
        from ink_reader import reread
        strokes=[]
        for _,_,index,pt in json.loads((original/'motion.json').read_text()):
            if pt is not None:
                if index==len(strokes):strokes.append([])
                strokes[index].append(pt)
        guess=reread(strokes)
        folder.mkdir(exist_ok=True)
        for filename in ['motion.json','ink.png']:
            shutil.copyfile(original/filename,folder/filename)
        (folder/'source.txt').write_text('Second reading')
        (folder/'guess.tmp').write_text(guess,encoding='utf-8')
        (folder/'guess.tmp').replace(folder/'guess.txt')
        jobs[folder]='rendering'
        pool.submit(make_video,folder,guess)
    except Exception:
        import traceback
        traceback.print_exc()
        jobs[folder]='failed'

def validate(rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=20000:raise ValueError
    def point(xy):
        return isinstance(xy,list) and len(xy)==2 and all(type(v) is int and abs(v)<=3000 for v in xy)
    strokes=[]
    last=0
    for t,p,k,tip in rows:
        if type(t) not in (int,float) or not last<=t<=320:raise ValueError
        last=t
        if p is not None and (not isinstance(p,list) or len(p)!=21 or not all(point(pt) for pt in p)):raise ValueError
        if type(k) is not int or k<0 or k>=200 or k not in (len(strokes)-1,len(strokes)):raise ValueError
        if tip is not None:
            if not point(tip) or not (32<=tip[0]<832 and 88<=tip[1]<688):raise ValueError
            if k==len(strokes):strokes.append([])
            strokes[k].append(tip)
        elif k>=len(strokes):raise ValueError
    if not strokes or rows[-1][3] is None:raise ValueError
    return strokes

def make_video(folder,guess):
    try:
        from replay import render
        render(folder,guess)
    except Exception:
        import traceback
        traceback.print_exc()
        jobs[folder]='failed'
    else:jobs.pop(folder,None)

def produce(folder,strokes,mode,fallback):
    jobs[folder]='reading'
    try:
        if mode=='fast':
            guess=fallback or 'Unclear'
            source='Shape match'
        else:
            from ink_reader import read
            guess=read(strokes)
            source='Handwriting'
    except Exception:
        import traceback
        traceback.print_exc()
        source='Reader unavailable'
        guess='Unclear'
    try:
        (folder/'source.txt').write_text(source)
        (folder/'guess.txt').write_text(guess,encoding='utf-8')
        jobs[folder]='rendering'
        pool.submit(make_video,folder,guess)
    except Exception:
        jobs[folder]='failed'
        raise

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*_):pass
    def send(self,data,status=200,mime='application/json',extra=None):
        if not isinstance(data,bytes):data=json.dumps(data).encode()
        self.send_response(status)
        headers={'Content-Type':mime,'Content-Length':str(len(data)),'Cache-Control':'no-store',
            'X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer','Cross-Origin-Resource-Policy':'same-origin',
            'Permissions-Policy':'camera=(self), microphone=()',
            'Content-Security-Policy':"default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self'; img-src 'self' data:; media-src 'self' blob:; connect-src 'self'; worker-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}
        for k,v in (headers| (extra or {})).items():self.send_header(k,v)
        self.end_headers()
        try:self.wfile.write(data)
        except ConnectionError:pass
    def trusted(self):
        return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}' and self.headers.get('Sec-Fetch-Site','none') in ('same-origin','none')
    def do_GET(self):
        if not self.trusted():return self.send({},403)
        path=urllib.parse.urlsplit(self.path).path
        if path=='/health':return self.send({'app':'air-ink-web'})
        if path=='/api/takes':
            return self.send(dict(token=TOKEN,takes=[summary(f) for f in sorted(TAKES.iterdir(),reverse=True) if re.fullmatch(ID,f.name) and (f/'motion.json').is_file()]))
        match=re.fullmatch('/take/('+ID+')/(second/)?(ink|movie|motion|screen)',path)
        if match:
            folder=TAKES/match[1]
            if match[2]:folder=folder/'second'
            target=folder/outputs[match[3]]
        elif path=='/hand_landmarker.task':target=ROOT/'hand_landmarker.task'
        else:
            target=(WEB/('index.html' if path=='/' else path[1:])).resolve()
            if not target.is_relative_to(WEB):return self.send({},404)
        if not target.is_file():return self.send({},404)
        data=target.read_bytes()
        if target.suffix=='.mp4':
            variant='second-' if match[2] else ''
            return self.send(data,200,'video/mp4',{'Content-Disposition':f'attachment; filename="Air-ink-{variant}{match[3]}-{match[1]}.mp4"'})
        self.send(data,200,types.get(target.suffix,'application/octet-stream'))
    def do_POST(self):
        if not self.trusted() or self.headers.get('Origin')!='http://'+self.headers.get('Host','') or self.headers.get('X-Ink-Token')!=TOKEN:
            return self.send({},403)
        match=re.fullmatch('/api/reread/('+ID+')',self.path)
        if match:
            original=TAKES/match[1]
            folder=original/'second'
            if not (original/'motion.json').is_file():return self.send({},404)
            with job_lock:
                if not (folder/'guess.txt').exists() and jobs.get(folder) not in ('reading','rendering'):
                    jobs[folder]='reading'
                    readers.submit(second_reading,original)
            return self.send(summary(original),202)
        match=re.fullmatch('/api/screen/('+ID+')(/second)?',self.path)
        if match:
            original=TAKES/match[1]
            folder=original/'second' if match[2] else original
            if not (folder/'guess.txt').is_file():return self.send({},404)
            with job_lock:
                if not (folder/outputs['screen']).exists() and recordings.get(folder)!='recording':
                    recordings[folder]='recording'
                    pool.submit(screen_job,folder,self.server.server_port)
            return self.send(summary(original),202)
        if self.path!='/api/takes':return self.send({},404)
        try:
            size=int(self.headers['Content-Length'])
            if not 0<size<=9500000:raise ValueError
            data=json.loads(self.rfile.read(size))
            rows=data['frames']
            strokes=validate(rows)
            mode=data['mode']
            if mode not in ['auto','blind','fast']:raise ValueError
            fallback=data.get('match','')
            if not isinstance(fallback,str) or not re.fullmatch(r'[a-zA-Z0-9 ?+-]{0,24}',fallback):raise ValueError
        except (TypeError,ValueError,KeyError,IndexError,OverflowError):return self.send({'error':'Invalid ink data or take too long.'},400)
        from studio import scene
        folder=TAKES/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        folder.mkdir()
        scene(strokes).crop((32,88,832,688)).save(folder/'ink.png')
        jobs[folder]='queued'
        (folder/'motion.json').write_text(json.dumps(rows,separators=(',',':')))
        readers.submit(produce,folder,strokes,mode,fallback)
        self.send(summary(folder),201)

def main():
    port=int(os.environ.get('AIR_INK_PORT',8786))
    url=f'http://127.0.0.1:{port}/'
    try:server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    except OSError:
        import urllib.request as request
        with request.urlopen(url+'health',timeout=3) as response:
            if json.load(response).get('app')!='air-ink-web':raise
        if '--open' in sys.argv:webbrowser.open(url)
        return
    if '--open' in sys.argv:webbrowser.open(url)
    print(url,flush=True)
    server.serve_forever()
if __name__=='__main__':main()

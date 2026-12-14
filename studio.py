"""Private air ink. The only data leaving the tracker are 21 projected joints."""
import os, sys, time, json, threading, math, traceback
from pathlib import Path
from functools import lru_cache
from datetime import datetime
from queue import SimpleQueue
ROOT=Path(__file__).resolve().parent
os.chdir(ROOT)
sys.path.insert(0,str(ROOT/'.deps'))
import cv2 as cv
import numpy as np
from PIL import Image, ImageFont, ImageDraw, ImageTk
import tkinter as tk
from erase import Hold,pose

MINT='#5bf1ca'
GOLD='#ffca79'
WHITE='#eef4ff'
MUTED='#9eafca'
BASE='#0b101b'
W,H=1280,720
@lru_cache(None)
def font(size,bold=False,face=None):
    return ImageFont.truetype('C:/Windows/Fonts/'+(face or ('seguisb.ttf' if bold else 'segoeui.ttf')),size)
def label(d,xy,s,size,color=WHITE,bold=False,**kw):
    d.text(xy,s,font=font(size,bold,kw.get('face')),anchor=kw.get('anchor','lm'),fill=color)
def background():
    im=Image.new('RGB',(W,H),BASE)
    d=ImageDraw.Draw(im)
    for i,h in enumerate([10,24,36,20,12]):
        d.rounded_rectangle((40+8*i,44-h//2,43+8*i,44+h//2),2,fill=MINT)
    label(d,(93,43),'Air ink',32,WHITE,True)
    label(d,(1242,44),'INDEX FINGER    /    PRIVATE CAPTURE',16,MUTED,True,anchor='rm')
    d.rounded_rectangle((32,88,832,688),24,fill='#111c2c',outline='#293a52',width=2)
    for y in range(108,688,25):
        for x in range(57,832,25):
            d.ellipse((x-1,y-1,x+1,y+1),fill='#29394d')
    d.rounded_rectangle((856,88,1248,688),24,fill='#171f2f',outline='#2a3548',width=2)
    label(d,(892,137),'MY GUESS',18,GOLD,True)
    d.line((892,174,1212,174),fill='#344054')
    return np.asarray(im)
BG=background()
EDGES=[[0,1,2,3,4],[0,5,6,7,8],[5,9,10,11,12],[9,13,14,15,16],[13,17,18,19,20],[17,0]]
def skeleton(a,p):
    if not p:return
    pane=a[88:688,32:832]
    pts=np.array(p,np.int32)-(32,88)
    cv.fillConvexPoly(pane,cv.convexHull(pts[[0,1,5,9,13,17]].astype(np.int32)),(33,46,72),cv.LINE_AA)
    for chain in EDGES:
        cv.polylines(pane,[pts[chain].astype(np.int32)],False,(106,128,185),5,cv.LINE_AA)
    for xy in pts:
        cv.circle(pane,tuple(xy),5,(165,188,237),-1,cv.LINE_AA)
    cv.polylines(pane,[pts[5:9].astype(np.int32)],False,(203,217,255),5,cv.LINE_AA)
def ink(a,strokes):
    pane=a[88:688,32:832]
    for width,color in [(12,(18,69,72)),(6,(91,241,202))]:
        for s in strokes:
            if not s:continue
            pts=np.asarray(s,np.int32)-np.array([32,88],np.int32)
            cv.polylines(pane,[pts],False,color,width,cv.LINE_AA)
            cv.circle(pane,tuple(pts[0]),width//2,color,-1,cv.LINE_AA)
def scene(strokes,hand=None,tip=None,down=False):
    arr=BG.copy()
    skeleton(arr,hand)
    ink(arr,strokes)
    if tip:
        cv.circle(arr,tuple(tip),13,(255,202,121) if down else (227,236,255),3,cv.LINE_AA)
        cv.circle(arr,tuple(tip),5,(255,202,121) if down else (227,236,255),-1,cv.LINE_AA)
    return Image.fromarray(arr)
def tracker(stop,q):
    cap=None
    try:
        import mediapipe as mp
        v=mp.tasks.vision
        opts=v.HandLandmarkerOptions(base_options=mp.tasks.BaseOptions(model_asset_path=str(ROOT/'hand_landmarker.task')),
            running_mode=v.RunningMode.VIDEO,num_hands=1,min_hand_detection_confidence=.45,min_hand_presence_confidence=.45,min_tracking_confidence=.45)
        with v.HandLandmarker.create_from_options(opts) as model:
            if stop.is_set():return
            cap=cv.VideoCapture(0,cv.CAP_DSHOW)
            cap.set(cv.CAP_PROP_FRAME_WIDTH,640)
            cap.set(cv.CAP_PROP_FRAME_HEIGHT,480)
            if not cap.isOpened():raise RuntimeError('Camera busy or unavailable')
            prev=-1
            while not stop.is_set():
                ok,bgr=cap.read()
                if not ok:raise RuntimeError('Camera disconnected')
                now=time.monotonic()
                stamp=max(prev+1,int(now*1000))
                prev=stamp
                frame=mp.Image(image_format=mp.ImageFormat.SRGB,data=cv.cvtColor(bgr,cv.COLOR_BGR2RGB))
                out=model.detect_for_video(frame,stamp).hand_landmarks
                p=None
                if out:
                    h,w=bgr.shape[:2]
                    scale=min(800/w,600/h)
                    p=[[round(432+(.5-l.x)*w*scale),round(388+(l.y-.5)*h*scale)] for l in out[0]]
                    x,y=p[8]
                    if not(32<=x<832 and 88<=y<688):p=None
                q.put((now,p))
    except Exception as err:
        traceback.print_exc()
        q.put((None,str(err)))
    finally:
        if cap is not None:cap.release()

class Studio:
    def __init__(self,previous=None):
        r=self.r=tk.Tk()
        r.title('Air ink   /   Private writing studio')
        r.configure(bg=BASE)
        self.w=int(min(1280,r.winfo_screenwidth()*.94,(r.winfo_screenheight()-155)*16/9))
        self.canvas=tk.Label(r,bd=0,bg=BASE)
        self.canvas.pack()
        self.row=tk.Frame(r,bg=BASE)
        self.row.pack(fill='x',padx=32,pady=(0,22))
        self.buttons=[]
        for t,fn in [('Undo   Z',self.undo),('Clear   C',self.clear),('Finish   Enter',self.finish),('Stop   Esc',self.close)]:
            b=tk.Button(self.row,text=t,command=fn,relief='flat',bd=0,padx=14,pady=7,font=('Segoe UI',11,'bold'),bg=MINT if fn==self.finish else '#26344b',fg=BASE if fn==self.finish else WHITE,takefocus=False,cursor='hand2')
            b.pack(side='left',padx=(0,10))
            self.buttons.append(b)
        self.hint=tk.Label(self.row,text='Camera starting',font=('Segoe UI',11),bg=BASE,fg=MUTED)
        self.hint.pack(side='right')
        self.stop=threading.Event()
        self.queue=SimpleQueue()
        self.ready=False
        self.error=''
        self.saved=None
        self.hand=self.tip=None
        self.last=self.started=time.monotonic()
        self.gate=Hold()
        self.notice=''
        self.until=0
        self.recovery=None
        self.strokes=[]
        self.frames=[]
        self.release()
        r.bind('<KeyPress-space>',self.press)
        r.bind('<KeyRelease-space>',self.release)
        r.bind('<FocusOut>',self.release)
        r.bind('<Return>',self.finish)
        r.bind('<Escape>',self.close)
        r.bind('z',self.undo)
        r.bind('c',self.clear)
        r.bind('r',self.restore)
        r.bind('<Control-z>',self.undo)
        r.protocol('WM_DELETE_WINDOW',self.close)
        if previous:
            self.frames=json.loads((previous/'motion.json').read_text())
            for _,p,k,tip in self.frames:
                while len(self.strokes)<=k:self.strokes.append([])
                if tip:self.strokes[k].append(tip)
            self.completed(previous)
        self.show()
        r.update()
        r.focus_force()
        if not previous:threading.Thread(target=tracker,args=(self.stop,self.queue),daemon=True).start()
        self.tick()
        r.mainloop()
    def close(self,*_):
        self.stop.set()
        self.r.destroy()
    def replay(self):
        if self.saved and (self.saved/'Air ink.mp4').exists():
            os.startfile(self.saved/'Air ink.mp4')
    def another(self):
        import subprocess
        subprocess.Popen([sys.executable,str(ROOT/'studio.py')])
        self.close()
    def press(self,*_):
        if not self.saved:
            self.down=True
            self.gate.kind=None
            self.until=0
        return 'break'
    def release(self,*_):
        self.down=self.drawing=False
        return 'break'
    def confirm(self,s):
        self.notice=s
        self.until=time.monotonic()+2
        print(s,flush=True)
    def backup(self):
        self.recovery=(self.strokes.copy(),self.frames.copy())
    def restore(self,*_):
        if self.saved or not self.recovery:return
        self.release()
        self.strokes,self.frames=self.recovery
        self.recovery=None
        self.last_ink=time.monotonic()
        self.confirm('Ink restored')
    def undo(self,*_):
        if self.saved:return
        if not self.strokes:return self.confirm('Nothing to erase')
        self.backup()
        self.release()
        self.strokes.pop()
        while self.frames and self.frames[-1][2]>=len(self.strokes):self.frames.pop()
        self.last_ink=time.monotonic()
        self.confirm('Last stroke erased    /    R to restore')
    def clear(self,*_):
        if self.saved:return
        if not self.strokes:return self.confirm('Already clear')
        self.backup()
        self.strokes=[]
        self.frames=[]
        self.release()
        self.confirm('All ink erased    /    R to restore')
    def sample(self,t,p):
        if t is None:
            self.error=p
            return
        if not self.ready:print("Camera running",flush=True)
        self.ready=True
        self.hand=p
        command=self.gate.update(t,pose(p) if self.strokes and not self.down and self.r.focus_displayof() else None)
        if command=='Undo':self.undo()
        if command=='Clear all':self.clear()
        if not p:
            self.tip=None
            if t-self.last>.16:self.drawing=False
        else:
            x,y=p[8]
            dist=math.dist(self.tip,p[8]) if self.tip else 0
            if t-self.last>.18 or dist>135:self.drawing=False
            alpha=min(.94,.32+dist*.022) if self.tip and dist<135 else 1
            self.tip=[round(a*alpha+b*(1-alpha)) for a,b in zip([x,y],self.tip or [x,y])]
            self.last=t
            if self.down:
                if not self.drawing:
                    self.recovery=None
                    self.strokes.append([])
                self.drawing=True
                self.strokes[-1].append(self.tip)
        if self.strokes:
            if self.drawing and p:self.last_ink=t
            self.frames.append([round(t,4),p,len(self.strokes)-1,self.tip if self.drawing and p else None])
    def finish(self,*_):
        if self.saved:return
        if not self.strokes:return self.confirm('Hold Space to draw first')
        self.stop.set()
        self.release()
        self.tip=self.hand=None
        path=ROOT/'takes'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        path.mkdir(parents=True)
        scene(self.strokes).crop((32,88,832,688)).save(path/'ink.png')
        while self.frames and not self.frames[-1][3]:self.frames.pop()
        (path/'motion.json').write_text(json.dumps(self.frames,separators=(',',':')))
        self.completed(path)
        print('Saved',path,flush=True)
    def completed(self,path):
        self.saved=path
        self.buttons[0].configure(text='New take',command=self.another)
        self.buttons[1].configure(text='Show files',command=lambda:os.startfile(path))
        self.buttons[2].configure(text='Play replay',command=self.replay,state='disabled')
        self.buttons[-1].configure(text='Close   Esc')
    def show(self):
        im=scene(self.strokes,self.hand,self.tip,self.down)
        d=ImageDraw.Draw(im)
        if self.saved:
            label(d,(892,250),'Trace captured',32,WHITE,True)
            label(d,(892,312),'Camera off',21,MINT)
            label(d,(892,370),'Ready for a blind reading.',21,MUTED)
            hint='Saved locally'
            if (self.saved/'guess.txt').exists():
                from replay import guess_card
                im=guess_card(scene(self.strokes),(self.saved/'guess.txt').read_text(encoding='utf-8-sig').strip())
                self.buttons[2].configure(state='normal')
                hint='Video ready'
        else:
            active=self.down and self.hand
            txt='Starting camera' if not self.ready else ('Show one hand' if not self.hand else ('Drawing' if active else 'Pen lifted'))
            label(d,(892,227),txt,32,MINT if not active else GOLD,True)
            for i,(key,action) in enumerate([('Hold Space to draw','Release to move or erase'),('Undo last stroke   /   Z','Hold a two-finger V for 1 sec'),('Clear all   /   C','Spread your fingers for 2 sec'),('Finish   /   Enter','Save ink and stop the camera')]):
                label(d,(892,300+92*i),key,23,WHITE,True)
                label(d,(892,333+92*i),action,20,MUTED)
            n=len(self.strokes)
            label(d,(892,650),f'{n} stroke'+('s' if n!=1 else ''),19,MUTED)
            hint='Camera local   /   No audio' if self.r.focus_displayof() else 'Click here to enable controls'
            if not self.hand and not self.strokes:
                label(d,(432,370),'Raise your index finger' if self.ready else 'Preparing the hand tracker…',31,WHITE,True,anchor='mm')
                label(d,(432,425),'Keep your hand in view of the camera.',21,MUTED,anchor='mm')
            if self.error:hint=self.error
            pending=self.gate.kind
            if pending or time.monotonic()<self.until:
                msg=pending+'   /   Keep holding' if pending else self.notice
                d.rounded_rectangle((140,110,724,195),20,fill='#23354e',outline=GOLD if pending else MINT,width=2)
                label(d,(432,146 if pending else 152),msg,24,GOLD if pending else MINT,True,anchor='mm')
                if pending:
                    d.rounded_rectangle((169,172,695,179),3,fill='#455676')
                    d.rounded_rectangle((169,172,169+int(526*self.gate.progress),179),3,fill=GOLD)
        self.hint.configure(text=hint)
        if self.w!=W:im=im.resize((self.w,round(self.w*9/16)))
        self.pic=ImageTk.PhotoImage(im)
        self.canvas.configure(image=self.pic)
    def tick(self):
        while not self.saved and not self.queue.empty():self.sample(*self.queue.get())
        now=time.monotonic()
        if not self.saved and ((self.frames and now-getattr(self,"last_ink",now)>120) or (self.frames and now-self.frames[0][0]>300) or now-self.started>600):
            if self.strokes:self.finish()
            else:self.close();return
        self.show()
        self.r.after(500 if self.saved else 24,self.tick)
if __name__=='__main__':
    previous=None
    if '--review' in sys.argv:
        latest=max((ROOT/'takes').glob('*/motion.json'),default=None)
        if latest:previous=latest.parent
    Studio(previous)

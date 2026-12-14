"""Compose a silent video from the saved points and an independent reading."""
from studio import scene, label, font, ImageDraw, Image, ROOT, W, H, MINT, WHITE, MUTED, GOLD
import sys, subprocess, json, math, os
from pathlib import Path

def guess_card(im,guess):
    d=ImageDraw.Draw(im)
    face='msjhbd.ttc' if any(ord(c)>0x3000 for c in guess) else 'seguisb.ttf'
    for size in range(76,13,-2):
        f=font(size,True,face)
        lines=[]
        for part in guess.splitlines():
            line=''
            for word in part.split():
                if line and f.getlength(line+' '+word)>310:
                    lines.append(line)
                    line=''
                line=(line+' '+word).strip()
            if line:lines.append(line)
        if max((f.getlength(s) for s in lines),default=0)<=310 and len(lines)*size*1.34<335:break
    for i,s in enumerate(lines):
        label(d,(1052,385+round((i-(len(lines)-1)/2)*size*1.34)),s,size,GOLD,True,anchor='mm',face=face)
    d.line((892,601,1212,601),fill='#344054')
    label(d,(1052,642),'Read from the ink alone',20,MUTED,anchor='mm')
    return im

def timeline(frames):
    # Preserve short pen lifts. Compress long waits between marks.
    end=max(i for i,row in enumerate(frames) if row[3])
    elapsed=0
    old=frames[0][0]
    gap=0
    out=[]
    for t,p,k,tip in frames[:end+1]:
        dt=max(0,t-old)
        old=t
        if not tip:
            dt=min(dt,max(0,1.2-gap))
            gap+=dt
            if dt==0:continue
        else:gap=0
        elapsed+=dt
        out.append((elapsed,p,k,tip))
    return out

def render(folder,guess):
    frames=timeline(json.loads((folder/'motion.json').read_text()))
    fps=30
    duration=max(.45,frames[-1][0])
    tmp=folder/'composing.mp4'
    dest=folder/'Air ink.mp4'
    args=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(fps),'-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-crf','16','-threads','4','-pix_fmt','yuv420p','-movflags','+faststart',str(tmp)]
    strokes=[]
    j=0
    with subprocess.Popen(args,stdin=subprocess.PIPE,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)) as proc:
        try:
            for n in range(math.ceil(duration*fps)+1):
                t=n/fps
                while j<len(frames) and frames[j][0]<=t:
                    _,hand,k,tip=frames[j]
                    while len(strokes)<=k:strokes.append([])
                    if tip:strokes[k].append(tip)
                    j+=1
                im=scene(strokes,hand,tip or (hand[8] if hand else None),bool(tip))
                d=ImageDraw.Draw(im)
                label(d,(892,314),'Following',38,WHITE,True)
                label(d,(892,364),'the strokes…',38,WHITE,True)
                label(d,(892,493),'Pen down' if tip else 'Pen lifted',22,MINT if tip else MUTED,True)
                d.rounded_rectangle((892,596,1212,602),3,fill='#38465e')
                d.rounded_rectangle((892,596,892+max(6,round(320*min(1,t/duration))),602),3,fill=MINT)
                label(d,(892,640),f'{len(strokes)} '+('stroke' if len(strokes)==1 else 'strokes'),19,MUTED)
                proc.stdin.write(im.tobytes())
            still=scene(strokes)
            assert still.crop((32,88,832,688)).tobytes()==Image.open(folder/'ink.png').convert('RGB').tobytes(), 'Ink mismatch'
            final=guess_card(still.copy(),guess)
            final.save(folder/'Reading.png')
            for n in range(1,13):
                proc.stdin.write(Image.blend(im,final,n/12).tobytes())
            pixels=final.tobytes()
            for n in range(fps*5):proc.stdin.write(pixels)
        finally:proc.stdin.close()
        if proc.wait():raise RuntimeError('Video encoding failed')
    os.replace(tmp,dest)
    (folder/'guess.txt').write_text(guess,encoding='utf-8')
    print(dest)
if __name__=='__main__':
    render(Path(sys.argv[1]),sys.argv[2])

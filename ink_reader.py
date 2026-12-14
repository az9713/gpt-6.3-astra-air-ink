"""Offline OCR of an ink-only raster. No camera input, plugins or network."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

ROOT=Path(__file__).resolve().parent/'ocr'

@lru_cache(maxsize=2)
def models(second=False):
    root=ROOT.with_name('ocr-base') if second else ROOT
    import onnxruntime as ort
    from tokenizers import Tokenizer
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=3
    opts.inter_op_num_threads=1
    def session(name):
        return ort.InferenceSession(str(root/(name+'_model_quantized.onnx')),sess_options=opts,providers=['CPUExecutionProvider'])
    return session('encoder'),session('decoder'),Tokenizer.from_file(str(root/'tokenizer.json'))

def paper(strokes,width=.018,padding=.05):
    xs,ys=zip(*(pt for s in strokes for pt in s))
    x,y=min(xs),min(ys)
    w,h=max(xs)-x+1,max(ys)-y+1
    pen=max(3,round(h*width))
    rim=pen+max(4,round(h*padding))
    image=Image.new('L',(w+2*rim,h+2*rim),255)
    d=ImageDraw.Draw(image)
    for stroke in strokes:
        points=[(a-x+rim,b-y+rim) for a,b in stroke]
        if len(points)>1:d.line(points,0,width=pen,joint='curve')
        for a,b in points:
            r=pen//2
            d.ellipse((a-r,b-r,a+r,b+r),0)
    return image

def decode(img,second=False):
    enc,dec,tok=models(second)
    interp=Image.Resampling.BILINEAR if second else Image.Resampling.BICUBIC
    pix=np.array(img.convert('RGB').resize((384,384),interp),dtype=np.float32)/127.5-1
    state=enc.run(None,{'pixel_values':pix.transpose(2,0,1)[None]})[0]
    seq=[2]
    probs=[]
    for step in range(36):
        logits=dec.run(['logits'],{'input_ids':np.array([seq],np.int64),'encoder_hidden_states':state})[0][0,-1]
        token=int(logits.argmax())
        if token==2:break
        seq.append(token)
        if token>3:probs.append(float(1/np.exp(logits-logits.max()).sum()))
        if len(seq)>5 and len(set(seq[-5:]))==1:break
    text=' '.join(tok.decode(seq,skip_special_tokens=True).split())
    return text[:48],round(float(np.mean(probs)),3) if probs else 0.

def read(strokes):
    text,score=decode(paper(strokes))
    if not text or score<.22 or not any(c.isalnum() for c in text):
        return 'Unclear'
    return text

def reread(strokes):
    """Compare two pen widths with the larger offline handwriting model."""
    import re
    from difflib import SequenceMatcher
    options=[]
    for width,padding in ((.018,.05),(.05,.15)):
        text,score=decode(paper(strokes,width,padding),second=True)
        key=''.join(c for c in text.casefold() if c.isalnum())
        if not key or re.search(r'(.)\1{4,}',key) or score<.15:continue
        options.append((score,text,key))
    if not options:return 'Unclear'
    score,text,key=max(options)
    agreement=len(options)==2 and SequenceMatcher(None,options[0][2],options[1][2]).ratio()>.82
    if not agreement and score<.32:return 'Unclear'
    if not agreement or score<.40:return text.rstrip(' ?')+'?'
    return text

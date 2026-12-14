"""Deliberate, pen-up gestures with a visible countdown and a release latch."""
from math import dist

def pose(p):
    if not p:return None
    scale=dist(p[5],p[17])
    if scale<29:return None
    def extended(i):
        reach=dist(p[i],p[0])-dist(p[i-2],p[0])
        return reach>.24*scale and dist(p[i],p[i-3])>1.32*dist(p[i-2],p[i-3])
    fingers=[extended(i) for i in (8,12,16,20)]
    if fingers==[True,True,False,False] and dist(p[8],p[12])>.39*scale:
        return 'Undo'
    if all(fingers) and dist(p[8],p[20])>1.18*scale and dist(p[4],p[5])>.48*scale:
        return 'Clear all'
    return None

class Hold:
    def __init__(self):
        self.kind=None
        self.progress=0
        self.latched=False
        self.last_pose=-10
        self.last_seen=-10
    def update(self,t,kind):
        if kind is None:
            if t-self.last_seen>.13:
                self.kind=None
                self.progress=0
            if t-self.last_pose>.50:self.latched=False
            return
        self.last_pose=t
        if self.latched:return
        if self.kind!=kind or t-self.last_seen>.26:
            self.kind=kind
            self.start=t
        self.last_seen=t
        self.progress=(t-self.start)/(1 if kind=='Undo' else 2)
        if self.progress>=1:
            self.kind=None
            self.progress=0
            self.latched=True
            return kind

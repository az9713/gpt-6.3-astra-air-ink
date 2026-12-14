import unittest, time
from types import SimpleNamespace
from erase import Hold,pose
from studio import Studio

def hand(count):
    p=[[400,500],[350,460],[310,440],[275,415],[245,385]]
    for j in range(4):
        x=340+j*40
        dx=(j-1.5)*20
        p.extend([[x,390],[x,340],[x+dx,305],[x+dx*2,260]] if j<count else [[x,390],[x,350],[x,380],[x,418]])
    return p

class Tests(unittest.TestCase):
    def test_pose(self):
        self.assertEqual([pose(hand(n)) for n in range(5)],[None,None,'Undo',None,'Clear all'])
        self.assertEqual(pose([[800-x,y] for x,y in hand(2)]),'Undo')
    def test_cancel_and_latch(self):
        g=Hold()
        for i in range(19):self.assertIsNone(g.update(i/10,'Clear all'))
        g.update(2,None)
        self.assertIsNone(g.kind)
        self.assertEqual([v for i in range(21,70) if (v:=g.update(i/10,'Undo'))],['Undo'])
        g.update(7.6,None)
        self.assertEqual([v for i in range(78,112) if (v:=g.update(i/10,'Clear all'))],['Clear all'])
    def test_integrated(self):
        s=Studio.__new__(Studio)
        s.r=SimpleNamespace(focus_displayof=lambda:True)
        s.gate=Hold()
        s.last=s.until=0
        s.ready=True
        s.saved=s.tip=None
        s.strokes=[]
        s.frames=[]
        s.release()
        for i in range(2):
            s.press()
            for j in range(25):s.sample(i*3+j/10,hand(4))
            s.release()
        self.assertEqual(len(s.strokes),2)
        for i in range(60,87):s.sample(i/10,hand(2))
        self.assertEqual(len(s.strokes),1)
        self.assertTrue(all(x[2]==0 for x in s.frames))
        s.sample(9.5,None)
        for i in range(100,130):s.sample(i/10,hand(4))
        self.assertEqual(len(s.strokes),0)
        s.restore()
        self.assertEqual(len(s.strokes),1)
        s.undo()
        self.assertEqual(s.frames,[])
if __name__=='__main__':unittest.main()

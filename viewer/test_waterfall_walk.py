"""Checks for the scanner route and source/listener geometry."""
import unittest

import numpy as np

from waterfall_walk import poses, FPS, HOLD, WALK, RATE, SCAN
from gorge_audio import listener, Soundfield


class WalkTests(unittest.TestCase):
    def test_path_and_glance(self):
        track = poses()
        eyes,front,_ = listener(track)
        self.assertEqual(len(track),FPS*(WALK+HOLD))
        lane = eyes[abs(eyes[:,0]-12)<.75,1]
        self.assertLess(abs(lane-.865).max(),.04)
        floor = np.array([1.175,4.085,.05])
        angles = front@np.array([-.12/18.45,0,1])
        hit = eyes+front*((floor[2]-eyes[:,2])/angles)[:,None]
        centered = (np.max(abs(hit[:,:2]-floor[:2]),axis=1)<.49)&(front[:,2]<-.7)
        self.assertGreater(centered.sum(),FPS*.55)
        self.assertLess(np.linalg.norm(np.diff(eyes,axis=0),axis=1).max()*FPS,1.85)
        self.assertTrue(all(p==track[-1] for p in track[-HOLD*FPS:]))

    def test_reader_and_wings(self):
        eye,front,_ = listener(poses())
        scan = round(SCAN*FPS)
        reader = np.array([12.59,1.465,1.10])-eye[scan]
        self.assertLess(np.linalg.norm(reader[:2]),.9)
        self.assertGreater(front[scan]@reader/np.linalg.norm(reader),.81)
        opened = round((SCAN+.87)*FPS)
        closing = round((SCAN+3.65)*FPS)
        self.assertGreater(eye[opened,0],12.75)
        self.assertLess(eye[closing,0],10.95)

    def test_opening_and_direction(self):
        f = Soundfield(poses())
        _,pan,gain,bright = f.propagation([-2.65,36,-8],True)
        self.assertGreater(pan[0],.7)
        self.assertLess(abs(pan[-1]),.025)
        self.assertGreater(gain[-1],gain[0]*5)
        self.assertGreater(bright[-1],bright[0]*6)
        self.assertLess(np.abs(np.diff(gain)).max(),.025)

    def test_near_ear_receives_first(self):
        for side in (-1,1):
            f = Soundfield([[[0,0,1],[0,1,1],20]]*FPS)
            impulse = np.zeros(3000)
            impulse[30] = 1
            f.add([side*2,0,1],impulse,1.,exterior=None)
            left,right = np.argmax(abs(f.dry),axis=0)
            self.assertAlmostEqual((left-right)*side,RATE*.00064,delta=1.)
            self.assertGreater(np.max(abs(f.dry[:,int(side>0)])),
                               np.max(abs(f.dry[:,int(side<0)])))


if __name__=="__main__":
    unittest.main()

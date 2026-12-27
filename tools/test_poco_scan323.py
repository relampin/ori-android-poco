"""Check the six-way CPU benchmark's order, hit positions and denominators."""
import unittest
from poco_scan323 import MODES, summarize


class ScanTest(unittest.TestCase):
    def test_rotation(self):
        data=[]
        for n in (32,128,1024,4096):
            for offset in (0,4):
                for hit in (-1,0,n-1):
                    count=3000 if hit==0 else 150000//n+120
                    for rotation in range(6):
                        order=list(range(rotation,6))+list(range(rotation))
                        for block,modes in enumerate((order,order[::-1])):
                            for mode in modes:
                                data.append([n,offset,hit,rotation*2+block,mode,count,(mode+1)*count])
        result=list(summarize(data))
        self.assertEqual((len(data),len(result)),(1728,24))
        self.assertEqual(result[-1]["cpu_ns"],dict(zip(MODES,range(1,7))))
        for bad in (data[:-1],data+[data[0]],data[::-1],[data[0][:-1]+[0]]+data[1:]):
            with self.assertRaises(ValueError):
                list(summarize(bad))

"""Guard the boundaries and validity of the A/B comparison."""
import unittest
from poco_trial import windows

def fixture(kind=""):
    rows=["OriNative: CopyTrial start=6000 on=7800 off=9000"]
    for frame in range(7000,9670,25):
        if frame in (7800,9000):
            rows.append(f"OriNative: CopyTrial frame={frame} rcpc={int(frame==7800)}")
        keys=5 if kind=="input" and frame>=8660 else 4
        level=301 if kind=="scene" and frame==8400 else 299
        rows.append(f"OriNative: Live {frame} 47899 2500000 {level} 12345 {keys} 576")
    return "\n".join(rows)

class Trial(unittest.TestCase):
    def test_phases(self):
        result=windows(fixture(),7100)
        self.assertEqual(result,dict(A1=(7200,7775),B1=(7825,8400),B2=(8400,8975),A2=(9025,9600)))
    def test_invalid(self):
        for text in [fixture("scene"),fixture("input"),fixture().replace("rcpc=0","rcpc=1"),
                     fixture().split("Live 9600")[0],fixture()+"\nCopyTrial exit frame=9100"]:
            with self.assertRaises(ValueError):windows(text,7100)
        with self.assertRaises(ValueError):windows(fixture(),7570)

if __name__=="__main__":unittest.main()

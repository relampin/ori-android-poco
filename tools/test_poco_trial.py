"""Guard the boundaries and validity of the A/B comparison."""
import unittest
from poco_trial import windows, play_window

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
    def test_play(self):
        header="CopyTrial supported=1 run=2\nCopyPlay start=6000 on=7200\nCopyTrial frame=7200 rcpc=1\n"
        def sample(kind=""):
            return header+"\n".join(line for line in fixture(kind).splitlines() if "Live " in line)
        self.assertEqual(play_window(sample(),7100),{"play":(7250,7825)})
        for bad in (sample().replace("run=2","run=0"),sample().replace("rcpc=1","rcpc=0"),
                    sample().replace("Live 7300 47899 2500000 299","Live 7300 47899 2500000 301"),
                    sample()+"\nCopyTrial exit frame=7450",sample().split("Live 7825")[0]):
            with self.assertRaises(ValueError):play_window(bad,7100)

    def test_color_gate(self):
        header="CopyTrial supported=1 run=2\nCopyPlay start=6000 earliest=7200\n"
        entry="CopyPlay color=7500\nCopyTrial frame=7501 rcpc=1\n"
        text=header+entry+"\n".join(line for line in fixture().splitlines() if "Live " in line)
        self.assertEqual(play_window(text,7500),{"play":(7550,8125)})
        for bad in ("7199","7502",""):
            with self.assertRaises(ValueError):
                play_window(text.replace("color=7500","color="+bad),7500)

    def test_invalid(self):
        for text in [fixture("scene"),fixture("input"),fixture().replace("rcpc=0","rcpc=1"),
                     fixture().split("Live 9600")[0],fixture()+"\nCopyTrial exit frame=9100"]:
            with self.assertRaises(ValueError):windows(text,7100)
        with self.assertRaises(ValueError):windows(fixture(),7570)

if __name__=="__main__":unittest.main()

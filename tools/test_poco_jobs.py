import unittest
from poco_jobs import analyze


def fixture(size=524288):
    prefix="12-15 14:00:00.123 103  204 I Ori"
    j=prefix+"Jobs : "
    jobs=j+"Pool copy=4\n"
    timing=""
    for i,mode in enumerate((1,1,2,2,2,2,1,1)):
        frame=120*(i+1)
        jobs+=j+f"Begin frame={frame} window={i} mode={mode}\n"
        ran=int(mode==2 and size>0)
        jobs+=j+f"Batch frame={frame+120} window={i} mode={mode} calls=1 large={int(size>0)} rejected=0 "
        jobs+=f"ran={ran} active={4*ran} cpus={'af' if ran else '0'} bytes={size or 16} eligible={size} scheduled={ran*(size-16)}\n"
        timing+=prefix+f"Textures: PresentTiming frame={frame+120} samples=120 presentUs=1000 presentCpuUs=500 outsideUs=84000 outsideCpuUs=80000 inspect=0\n"
    return jobs+j+"Complete frame=1080\n",timing


class Audit(unittest.TestCase):
    def test_valid(self):
        r=analyze(*fixture(),103)
        self.assertEqual(r["treatment"]["scheduled"],4*(524288-16))
        self.assertTrue(r["parallel_in_every_treatment_window"])
        self.assertEqual(r["reference"]["host_cpu_ms"],80.5)
        self.assertEqual(r["treatment"]["wall_ms"],85)
        self.assertEqual(r["windows"][2]["cpu_mask"],"0xaf")

    def test_no_jobs(self):
        r=analyze(*fixture(0),103)
        self.assertFalse(r["parallel_in_every_treatment_window"])
        self.assertEqual(r["treatment"]["scheduled"],0)

    def test_corruption(self):
        jobs,t=fixture()
        for a,b in (("Complete","Cancel"),("204 I","208 I"),("103 ","205 "),("scheduled=524272","scheduled=1"),
                    ("ran=0","ran=1"),("active=4","active=5"),("window=3","window=2"),("mode=2","mode=1")):
            with self.subTest(a=a),self.assertRaises(ValueError):
                analyze(jobs.replace(a,b,1),t,103)
        for x in (t+t,t.replace("samples=120","samples=10"),t.replace("204 I","205 I"),""):
            with self.assertRaises(ValueError):analyze(jobs,x,103)


if __name__=="__main__":unittest.main()

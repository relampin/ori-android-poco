import unittest
from poco_workers import analyze

def line(tag,payload):
    return "12-15 13:00:00.000 100  200 I Ori"+tag+": "+payload+"\n"

perf=line("Perf","WorkerTimer enabled=1")
perf+=line("Perf","WorkerCost frame=240 id=0 tid=1 ticks=90000000 switches=18 presents=120")
perf+=line("Perf","WorkerCost frame=240 id=1 tid=2 ticks=20000000 switches=10 presents=0")
perf+=line("Perf","WorkerCost frame=240 id=1 tid=3 ticks=10000000 switches=8 presents=0")
perf+=line("Perf","WorkerEnd frame=240 frames=120 ticks=120000000 switches=36 rows=3 error=0")
gfx=line("Textures","PresentTiming frame=240 samples=120 presentCpuUs=1000 outsideCpuUs=99000 inspect=0")


class WorkerTests(unittest.TestCase):
    def test_complete(self):
        r=analyze(perf,gfx,100,120,240)
        self.assertEqual((r["active_workers"],r["frames"],r["cpu_ms_frame"]),(3,120,100))
        self.assertEqual([x["cpu_ms_frame"] for x in r["workers"]],[75,16.66667,8.33333])
        self.assertEqual(r["workers"][0]["cpu_pct"],75)

    def test_excludes_partial(self):
        with self.assertRaises(ValueError):analyze(perf,gfx,100,121,240)

    def test_mismatches(self):
        for a,b in (("rows=3","rows=2"),("error=0","error=1"),("tid=3","tid=2"),
                    ("presents=120","presents=119"),("switches=18","switches=20"),
                    ("ticks=900","ticks=800"),("100  200","100  201"),("100  200","101  200")):
            with self.subTest(a=a),self.assertRaises(ValueError):
                analyze(perf.replace(a,b,1),gfx,100)
        for g in (gfx*2,gfx.replace("99000","65000"),gfx.replace("inspect=0","inspect=1"),""):
            with self.assertRaises(ValueError):analyze(perf,g,100)

if __name__=="__main__":unittest.main()

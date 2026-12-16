"""Synthetic validation only. No device data or timings are used here."""
import unittest
from poco_logic import analyze,analyze_display,by_frequency
from test_poco_frames import batch


def fixture(details=False):
    header="12-15 14:22:45.009 100  101 I Ori"
    p=header+"Perf: "
    j=header+"Jobs: "
    jobs=j+f"LogicStart frame=7440 unit=426 details={int(details)} owner=112\n"
    timings=""
    perf=p+"WorkerTimer enabled=1\n" if details else ""
    for i in range(12):
        f=7560+120*i
        fast=int(3<=i<9)
        n=500*int(details)
        jobs+=j+f"LogicWindow frame={f} index={i} fast={fast} calls={n} items={4*n} small={n//2} used={n*fast}\n"
        ms=85-fast
        timings+=header+f"Textures: PresentTiming frame={f} samples=120 presentUs=150 presentCpuUs=100 outsideUs={ms*1000+850} outsideCpuUs={ms*1000-100} inspect=0\n"
        if details:
            perf+=p+f"WorkerCost frame={f} id=0 tid=103 ticks={(ms-30)*1200000} switches=120 presents=0\n"
            perf+=p+f"WorkerCost frame={f} id=11 tid=112 ticks=36000000 switches=120 presents=120\n"
            perf+=p+f"WorkerEnd frame={f} frames=120 ticks={ms*1200000} switches=240 rows=2 error=0\n"
    return jobs+j+"LogicEnd frame=8880 unit=426\n",timings,perf


class TestLogic(unittest.TestCase):
    def test_prepared_isolated_worker(self):
        for details in (True,False):
            jobs,g,p=fixture(details)
            jobs=jobs.replace("unit=426","unit=610").replace("LogicWindow","PrepWindow")
            n=500 if details else 0
            for fast in (0,1):
                jobs=jobs.replace(f"fast={fast} calls={n} items={4*n} small={n//2} used={n*fast}",
                                  f"fast={fast} calls={n} bytes={n*512} alias=0 eligible={n} prefix={n*256} foreignSrc=0 foreignDst=0 mapped={n} ran={fast}")
            r=analyze(jobs,g,p,100)
            self.assertEqual(r["unit"],610)
            if details:
                self.assertEqual(r["trial"]["prefix"],768000)
                self.assertEqual(r["trial"]["mapped"],3000)
                with self.assertRaises(ValueError):analyze(jobs.replace("mapped=500","mapped=501",1),g,p,100)
                self.assertEqual(r["reference"]["render_cpu_ms_frame"],30)
                with self.assertRaises(ValueError):analyze(jobs.replace("prefix=128000","prefix=128001",1),g,p,100)
            with self.assertRaises(ValueError):analyze(jobs.replace("ran=0","ran=1",1),g,p,100)
            with self.assertRaises(ValueError):analyze(jobs.replace("ran=1","ran=0",1),g,p,100)

    def test_meter(self):
        result=analyze(*fixture(True),100)
        self.assertEqual(result["savings_ms_frame"]["logic_cpu_ms_frame"],1)
        self.assertEqual(result["reference"]["used"],0)
        self.assertEqual(result["trial"]["used"],3000)
        self.assertEqual(result["trial"]["small"],1500)
        self.assertEqual(result["logic_worker"],"0/103")
        with self.assertRaises(ValueError):analyze_display(result,"",[])

    def test_schedule(self):
        a,t,p=fixture()
        r=analyze(a,t,p,100)
        self.assertEqual(r["frames"],1440)
        self.assertEqual(r["reference"]["host_cpu_ms_frame"],85)
        self.assertEqual(r["trial"]["host_cpu_ms_frame"],84)
        self.assertNotIn("logic_cpu_ms_frame",r["trial"])
        for src,dst in (("100  ","102  "),("101 I","102 I"),("unit=426","unit=100"),
                        ("fast=1","fast=0"),("index=3","index=4"),("LogicEnd","LogicCancel"),
                        ("items=0","items=1"),("calls=0","calls=1"),("frame=7680","frame=7681")):
            with self.subTest(src=src),self.assertRaises(ValueError):analyze(a.replace(src,dst,1),t,p,100)
        for bad in (t+t,t.replace("samples=120","samples=119"),t.replace("inspect=0","inspect=1")):
            with self.assertRaises(ValueError):analyze(a,bad,p,100)
        with self.assertRaises(ValueError):analyze(a,t,fixture(True)[2],100)

    def test_reject_meter(self):
        a,t,p=fixture(True)
        for src,dst in (("used=500","used=0"),("items=2000","items=500"),("small=250","small=501"),
                        ("owner=112","owner=111"),("calls=500","calls=0")):
            with self.subTest(src=src),self.assertRaises(ValueError):analyze(a.replace(src,dst,1),t,p,100)
        for bad in ("",p.replace("tid=103","tid=102",1),p.replace("ticks=660","ticks=600",1)):
            with self.assertRaises(ValueError):analyze(a,t,bad,100)

    def test_clock_match(self):
        report=analyze(*fixture(True),100)
        def poll(frame,khz=2100000):
            event=dict(batch(frame-1,frame,pid=100),tid=101)
            event["data"]=event["data"].replace("2100000",str(khz))
            return event
        series=[poll(f) for f in range(7460,8880,50)]
        matched=by_frequency(report,series)
        self.assertEqual(matched["policy7_khz"]["2100000"]["saved_ms"],1)
        self.assertEqual(matched["mixed_or_missing"],[])
        self.assertEqual(by_frequency(report,series+[poll(7460,1800000)])["mixed_or_missing"],[0])
        only=by_frequency(report,[poll(7460),poll(7470),poll(7830),poll(7830)])
        self.assertNotIn("saved_ms",only["policy7_khz"]["2100000"])
        self.assertEqual(only["policy7_khz"]["2100000"]["reference_ms"],55)
        self.assertNotIn("trial_ms",only["policy7_khz"]["2100000"])
        self.assertIn(3,only["mixed_or_missing"])
        with self.assertRaises(ValueError):by_frequency(report,[dict(poll(7460),tid=123)])

    def test_display(self):
        report=analyze(*fixture(),100)
        prefix="12-15 14:22:45.009 100  101 I OriNative: "
        native=prefix+"CopyTrial frame=7301 rcpc=1\n"
        native+="".join(prefix+f"Live {f} 1 1 299 5 4 576\n" for f in range(7450,8880,40))
        events=[dict(batch(7440,8880,pid=100,keys=4),tid=101)]
        out=analyze_display(report,native,events)
        self.assertEqual(out["reference_fps"],10)
        ref=out["reference_display"]
        self.assertEqual(ref["intervals"],sum(out["display"][k]["intervals"] for k in ("first","last")))
        self.assertEqual(ref["intervals"],640)
        self.assertEqual(ref["max_ms"],100)
        self.assertEqual(ref["low_1"],10)
        self.assertIsNone(ref["low_0_1"])
        # A long interval inside one control must affect the pooled low,
        # while the entire candidate in between is never counted as a gap.
        altered=dict(events[0])
        stamp=1000000000+7500*100000000
        altered["data"]=altered["data"].replace(f"1 {stamp} 2",f"1 {stamp+70000000} 2")
        slow=analyze_display(report,native,[altered])
        self.assertEqual(slow["reference_display"]["max_ms"],170)
        self.assertEqual(slow["reference_display"]["low_1"],9.091)
        self.assertEqual(slow["display"]["trial"]["max_ms"],100)
        self.assertFalse(out["trial_faster_than_both"])
        self.assertEqual(out["display"]["trial"]["first"],7810)
        self.assertEqual(out["display"]["last"]["first"],8530)
        with self.assertRaises(ValueError):analyze_display(report,native.replace(" 299 "," 8 ",1),events)
        with self.assertRaises(ValueError):analyze_display(report,native.replace("rcpc=1","rcpc=0"),events)


if __name__=="__main__":unittest.main()

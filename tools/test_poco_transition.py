import unittest
from poco_transition import analyze


class Transition(unittest.TestCase):
    def test_stream_boundary(self):
        from poco_stream_report import partition,activation
        pairs=[(10,20),(20,25),(25,60),(60,62)]
        self.assertEqual(partition(pairs,[9,20,29,35,62]),[[10],[5],[],[35,2]])
        for marks in ([11,62],[10,61],[10,10,62],[20,15,60]):
            with self.assertRaises(ValueError):partition(pairs,marks)
        with self.assertRaises(ValueError):partition(pairs[::2],[9,65])
        log="\n".join(f"12-19 00:11:00.000 9 10 I OriJobs : PlayActive frame={f} unit=2510"
                      for f in (120,240,360))
        self.assertEqual(activation(log,9,10,150,320),[120,240,360])
        for bad in (log.replace("240","245"),log.replace("2510","2490"),log.replace("10 I","11 I"),
                    log.replace("PlayActive","LogicCancel",1)):
            with self.assertRaises(ValueError):activation(bad,9,10,150,320)

    def test_native_area_requires_matching_version(self):
        from poco_area import check_release
        run=dict(direct_context=True,frames=1440,unit=2510)
        check_release(run,"versionName=0.20.51")
        with self.assertRaises(ValueError):check_release(run,"versionName=0.20.50")
        with self.assertRaises(ValueError):check_release(dict(run,frames=720),"versionName=0.20.51")

    prefix="12-17 19:00:00.001 100 120 I OriNative: "
    def native(self):
        return "".join(self.prefix+l+"\n" for l in [
            "GuestLocal direct=1 stream=1 ready=1 timing=1",
            "StreamHints frame=2 level=307 queued=7 ok=4 failed=0 dropped=1",
            "FrameIO frame=2 level=307 changed=1 wallUs=230000 reads=2 bytes=4000 readUs=40 presentUs=80 invalid=0"])
    def test_correlated(self):
        perf=self.prefix.replace("OriNative","OriPerf")+"SlowFrame frame=2 cpuUs=100 logicUs=-1 renderUs=-1 minor=1 major=3 voluntary=0 forced=0\n"
        data=analyze(self.native(),perf,100)
        self.assertEqual(data["stalls"][0]["thread"]["major"],3)
        self.assertEqual(data["requested_levels"],[(2,307)])
        self.assertEqual(data["last_hint"]["ok"],4)
        self.assertIsNone(analyze(self.native(),"",100)["stalls"][0]["thread"])
    def test_refuses_invalid_trace(self):
        n=self.native()
        for bad in [n+n,n.replace("invalid=0","invalid=1"),n.replace("ready=1","ready=0"),
                    n.replace("queued=7","queued=2"),n.replace("timing=1","timing=0"),n.replace("100 120","99 120")]:
            with self.assertRaises(ValueError):analyze(bad,"",100)
    def test_area_boundaries(self):
        from poco_area import accept,latest
        log=self.prefix+"Live 9100 100 200 299 123 4 576\n"+self.prefix+"Surface 0 nonblack=0 frame=9101\n"
        self.assertEqual(accept(latest(log,100),9000,4),"stop")
        self.assertEqual(accept(latest(log.replace("nonblack=0","nonblack=22"),100),9000,4),"go")
        self.assertEqual(accept((9200,298,123,5,55),9100,5),"stop")
        self.assertEqual(accept((9200,299,123,4,55),9100,5),"wait")
        with self.assertRaises(ValueError):accept((9200,299,123,6,55),9100,5)
        with self.assertRaises(ValueError):latest(log.replace("9101","8800"),100)

    def test_scheduler_coverage(self):
        from poco_stall_trace import windows
        raw=[dict(frame=3,end_ns=300_000_000,wall_us=250_000,cpu_us=100_000),
             dict(frame=4,end_ns=560_000_000,wall_us=260_000,cpu_us=40_000)]
        stalls=[dict(frame=i,thread=dict(cpuUs=cpu),level=299,reads=0,bytes=0,
                     readUs=0,presentUs=100) for i,cpu in [(3,100000),(4,40000)]]
        offset=5000
        states=[(5000,150_005_000,"Running"),(150_005_000,300_005_000,"S"),
                (300_005_000,500_005_000,"S")]
        seen,excluded=windows(raw,stalls,states,offset)
        self.assertEqual(excluded,[4])
        self.assertEqual(seen[0]["states_ms"],{"Running":100.0,"S":150.0})
        self.assertEqual(seen[0]["thread_clock_delta_ms"],0.0)
        self.assertEqual(seen[0]["io"]["presentUs"],100)
        self.assertEqual(windows(raw,stalls,states[:1],offset),([],[3,4]))
        stalls[0]["thread"]["cpuUs"]=2
        with self.assertRaises(ValueError):windows(raw,stalls,states,offset)

    def test_graphics_brackets(self):
        from poco_stall_trace import pipeline_windows
        log="".join(self.prefix.replace("OriNative","OriTextures")+
                    f"Pipelines frame={n} ready={r} invalid=0 failed=0\n" for n,r in [(10,1),(20,3),(30,5)])
        windows=pipeline_windows(log,100,120,[5,12,19,20,33])
        self.assertEqual(windows,[dict(first=10,last=20,frames=[12,19],ready=2,invalid=0,failed=0)])
        with self.assertRaises(ValueError):pipeline_windows(log,100,122,[19])
        with self.assertRaises(ValueError):pipeline_windows(log.replace("ready=3","ready=0"),100,120,[19])

    def test_same_snapshot_only(self):
        from poco_transition import display_stalls
        def batch(second,frame,values):
            live=f"{second}.000 100 110 I OriNative: Live {frame} 0 0 299 1 1 1"
            payload="".join(f"1 {n} {n-1000}\n" for n in values)
            return dict(pid=100,tid=110,layer="A",data=live+"\nTimes\n"+payload+"\nTask\n")
        events=[batch(1,15,[1100000000,1500000000]),batch(5,90,[4010000000,4020000000])]
        report=display_stalls(events,100,15,90)
        self.assertEqual((report["max_ms"],report["intervals"],report["disjoint"]),(400,2,1))
        self.assertEqual(len(report["gaps"]),1)
        with self.assertRaises(ValueError):display_stalls(events,101,15,90)
        with self.assertRaises(ValueError):display_stalls(events,100,15,16)

    def test_clean_is_not_zero_stalls(self):
        n=self.prefix+"GuestLocal direct=1 stream=0 ready=0 timing=0\n"
        self.assertIsNone(analyze(n,"",100)["stalls"])

"""Known timeline segments, not evidence from a phone."""
import unittest
from poco_trace_windows import decompose,slow_frames


class TestTraceWindows(unittest.TestCase):
    def test_matches_and_clips(self):
        ms=10**6
        pairs=[(0,15*ms),(15*ms,235*ms),(235*ms,246*ms)]
        states=[(9*ms,26*ms,"Running"),(26*ms,32*ms,"R"),
                (32*ms,122*ms,"Running"),(122*ms,245*ms,"D")]
        got=decompose(pairs,states,10*ms)
        self.assertEqual(len(got),2)
        self.assertEqual(got[0],dict(end_ns=235*ms,wall_ms=220.0,
                                      states_ms={"Running":91.0,"R":6.0,"D":123.0}))
        self.assertEqual(got[1]["states_ms"],{"Running":15.0})

    def test_residency_and_missing_counters(self):
        base="12-15 14:22:45.009 100  101 I OriPerf : SlowFrame frame={f} endNs=452300000 wallUs=204010 cpuUs=123000 cpu=3"
        old=base.format(f=2)
        fail=base.format(f=3)+" minor=-1 major=-1 voluntary=-1 forced=-1"
        ok=base.format(f=4)+" minor=2 major=1 voluntary=4 forced=3"
        out=slow_frames("\n".join([old,fail,ok]),100,101,1,4)
        self.assertEqual(len(out),3)
        self.assertNotIn("major",out[0])
        self.assertNotIn("major",out[1])
        self.assertEqual(out[2]["major"],1)
        with self.assertRaises(ValueError):slow_frames(ok,100,102,1,4)
        with self.assertRaises(ValueError):slow_frames(ok+"\n"+ok,100,101,1,4)
        with self.assertRaises(ValueError):slow_frames(fail.replace("minor=-1","minor=0"),100,101,1,4)

    def test_interactive_pairs(self):
        from test_poco_frames import batch
        from poco_frames import parse
        from poco_trace_windows import display_pairs
        events=[batch(1,6,keys=4),batch(6,10,keys=7)]
        elapsed=[]
        parse(events,5,1,10,allow_input=True,intervals_ns=elapsed)
        pairs=display_pairs(events,1,10,elapsed)
        self.assertEqual(len(pairs),9)
        self.assertEqual(pairs[-1],(1900000000,2000000000))
        with self.assertRaises(ValueError):display_pairs(events,1,10,elapsed[:-1])

    def test_display_timeline(self):
        from poco_trace_windows import display_gaps
        data="7\nTimes\n1000\n10 20000000 11000000\n20 220000000 200000000\n30 440000000 436000000\nTask\n"
        rows=[dict(data=data)]*2
        out=display_gaps(rows,[(20000000,220000000),(220000000,440000000)])
        self.assertEqual(out,[dict(end_ns=440000000,display_ms=220.0,ready_interval_ms=236.0,
                                   ready_to_display_ms=4.0,previous_ready_to_display_ms=20.0)])
        for bad in ("0","9223372036854775807","450000000"):
            out=display_gaps([dict(data=data.replace("436000000",bad))],[(220000000,440000000)])
            self.assertIsNone(out[0]["ready_interval_ms"])
        with self.assertRaises(ValueError):
            display_gaps([*rows,dict(data=data.replace("436000000","432000000"))],[(220000000,440000000)])

    def test_slow_frame_coverage(self):
        from poco_trace_windows import match_executor
        ms=10**6
        samples=[dict(end_ns=t*ms,wall_us=200000,cpu_us=155000) for t in (220,430,660)]
        states=[(10*ms,260*ms,"Running"),(260*ms,305*ms,"R"),(305*ms,530*ms,"Running")]
        result=match_executor(samples,states,10*ms)
        self.assertEqual(len(result),3)
        self.assertEqual(result[1]["states_ms"],{"Running":155.0,"R":45.0})
        self.assertEqual(result[1]["thread_clock_delta_ms"],0)
        self.assertNotIn("states_ms",result[-1])
        self.assertNotIn("states_ms",samples[0])
        self.assertEqual(match_executor(samples,[],0),samples)
        self.assertEqual(match_executor([],states,0),[])
        with self.assertRaises(ValueError):match_executor(samples[::-1],states,0)

    def test_cpu_slices(self):
        line="12-15 14:22:45.009 100  101 I OriPerf : SlowFrame frame=3 endNs=752300000 wallUs=220010 cpuUs=185100 cpu=7 minor=12 major=1 voluntary=3 forced=2"
        times=" logicUs=140000 renderUs=34500 otherUs=7000"
        out=slow_frames(line+times,100,101,1,5)[0]
        self.assertEqual(out["logic_us"],140000)
        self.assertEqual(out["unattributed_us"],3600)
        miss=slow_frames(line+" logicUs=-1 renderUs=-1 otherUs=-1",100,101,1,5)[0]
        self.assertNotIn("logic_us",miss)
        with self.assertRaises(ValueError):slow_frames(line+times.replace("34500","-1"),100,101,1,5)
        with self.assertRaises(ValueError):slow_frames(line+times.replace("140000","155000"),100,101,1,5)

    def test_incomplete_data(self):
        for start in (9,11):
            with self.assertRaises(ValueError):
                decompose([(0,20)],[(0,10,"R"),(start,20,"Running")],0)
        with self.assertRaises(ValueError):decompose([(0,20)],[],0)

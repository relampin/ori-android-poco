"""Synthetic SurfaceFlinger histories: overlapping windows and missing or unsafe data."""
from poco_frames import distribution,parse,PENDING
import unittest

def batch(start,end,keys=0,pid=5,scene=299,blank=0):
    rows=[str(pid)]
    for frame in range(start,end+1):
        stamp=1+frame/10
        rows.append(f"{stamp:.3f} {pid} 42 I OriNative: Live {frame} 0 2 {scene} 5 {keys} 576")
    if blank: rows.append(f"1.100 {pid} 5 I OriNative: Surface 0 nonblack=0 frame={blank}")
    rows.extend(["Times","8333333","0 0 0",f"1 {PENDING} 2"])
    for i in range(start,end+1):
        rows.append(f"1 {1000000000+i*100000000} 2")
    rows.extend(["Task",f"{end*100} {end*8} 1","VmRSS:  640 kB","480000","1600000","2100000","  temperature: 386"])
    return dict(pid=pid,tid=9,layer="surface",data="\n".join(rows)+"\n")


class Tests(unittest.TestCase):
    def test_60fps_budget(self):
        from poco_frames import interval_stats
        s=interval_stats([16_666_666,16_666_667,33_333_334,15_000_000])
        self.assertEqual(s["above_60fps_budget_percent"],50)
        self.assertEqual(s["above_33ms_percent"],25)
    def test_overlap(self):
        r=parse([batch(1,8),batch(5,10)],5,1,10)
        self.assertEqual((r["intervals"],r["fps"],r["mean_ms"]),(9,10,100))
        self.assertEqual(r["cpu_khz"]["4"]["median"],1600000)
        self.assertIsNone(r["low_1"])
    def test_gaps(self):
        for second in [batch(6,10),batch(5,10,keys=1),batch(5,10,pid=7),
                       batch(5,10,scene=2),batch(5,10,blank=8)]:
            with self.assertRaises(ValueError):
                parse([batch(1,5),second],5,1,10)
    def test_interactive_window(self):
        first=batch(1,6,keys=4)
        rows=[first,batch(6,10,keys=7)]
        with self.assertRaises(ValueError):parse(rows,5,1,10)
        result=parse(rows,5,1,10,allow_input=True)
        self.assertEqual((result["keys"],result["keys_end"],result["input_delta"]),(4,7,3))
        self.assertEqual(result["fps"],10)
        for second in (batch(6,10,keys=3),batch(6,10,keys=6,scene=2),
                       batch(6,10,keys=6,blank=8),batch(7,10,keys=6)):
            with self.assertRaises(ValueError):parse([first,second],5,1,10,allow_input=True)
    def test_schedstat_uses_its_own_clock(self):
        a,b=batch(1,5),batch(5,10)
        b["data"]=b["data"].replace("1000 80 1","1500000500 80 1")
        # 1.5 s CPU against a stale 0.5 s Live interval must be rejected.
        stale=parse([a,b],5,1,10)
        self.assertNotIn("task_cpu_ms",stale)
        self.assertEqual(stale["fps"],10)
        a["data"]+="Clock 1.00 1.02\n"
        self.assertNotIn("task_cpu_ms",parse([a,b],5,1,10))
        b["data"]+="Clock 3.00 3.02\n"
        fresh=parse([a,b],5,1,10)
        self.assertEqual(fresh["task_elapsed_ms"],2000)
        self.assertEqual(fresh["task_elapsed_error_ms"],30)
        self.assertEqual(fresh["task_cpu_ms"],1500)
        self.assertEqual(fresh["cpu_khz"],stale["cpu_khz"])
        self.assertEqual(fresh["fps"],10)
    def test_low(self):
        t=[i*10000000 for i in range(5001)]
        t[-1]+=50000000
        r=distribution(t)
        self.assertAlmostEqual(r["low_0_1"],50)
        self.assertAlmostEqual(r["low_1"],90.909)
        self.assertEqual(r["max_ms"],60)
        self.assertIsNone(distribution(t[:5000])["low_0_1"])
        with self.assertRaises(ValueError):distribution([1,2,2])


if __name__=="__main__":unittest.main()

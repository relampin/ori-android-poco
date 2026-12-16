"""Synthetic event streams. No device measurements."""
import io
import unittest
from contextlib import redirect_stdout
from poco_split_run import stream,TAGS
from poco_split import analyze
from test_poco_frames import batch


def fixture(cost=False,serial=False):
    prefix="12-15 14:22:45.009 100  101 I Ori"
    job=prefix+"Jobs : "
    native=prefix+"Native: "
    thread=0 if serial else 555
    jobs=job+f"SplitStart frame=7440 owner=112 main=101 thread={thread} cost={int(cost)} serial={int(serial)}\n"
    raw=native+"GuestSurface request=1280x720\n"+native+"CopyTrial frame=7301 rcpc=1\n"
    raw+="".join(native+f"Live {f} 1 1 299 5 4 576\n" for f in range(7450,8880,40))
    raw+="".join(native+f"Surface 0 nonblack=555 frame={f}\n" for f in range(7500,8880,100))
    graphics=""
    for i in range(12):
        f=7560+120*i
        active=int(3<=i<9)
        n=120*active
        a=n*(not serial)
        d=a*cost
        jobs+=job+f"SplitWindow frame={f} index={i} mode={1+active} kicks={n} resumes={n} batches={a} commands={a*16} draws={a*4} inline={n*16*serial} overlap={d} distinct={d} renderNs={d*10000} concurrentNs={d*2500} waitNs={d*500}\n"
        graphics+=prefix+f"Textures: PresentTiming frame={f} samples=120 presentUs=150 presentCpuUs=100 outsideUs=85000 outsideCpuUs=84000 inspect=0\n"
    events=[dict(batch(7440,8880,pid=100,keys=4),tid=101)]
    return [jobs+job+"SplitEnd frame=8880\n",graphics,"",raw,100,events]


class TestSplit(unittest.TestCase):
    def test_stream_uses_only_one_process(self):
        jobs,graphics,perf,native,pid,events=fixture()
        def line(body):
            return body.splitlines(keepends=True)
        logs={tag:io.StringIO() for tag in TAGS}
        started=[]
        data=line(native.replace(" 100  "," 199  "))+line(native)+line(graphics)+line(jobs)
        with redirect_stdout(io.StringIO()):stream(data,pid,logs,started.append)
        self.assertEqual(started,[101])
        self.assertEqual(logs["OriNative"].getvalue(),native)
        self.assertEqual(logs["OriJobs"].getvalue(),jobs)
        self.assertEqual(logs["OriPerf"].getvalue(),perf)
        self.assertEqual(logs["OriTextures"].getvalue(),graphics)
        with self.assertRaises(RuntimeError):
            with redirect_stdout(io.StringIO()):
                stream(line(jobs.replace("SplitEnd","SplitCancel")),pid,logs,started.append)
        with self.assertRaises(RuntimeError):stream([],pid,logs,started.append)

    def test_cpu_and_display_are_separate(self):
        r=analyze(*fixture(cost=True))
        self.assertEqual(r["trial"]["resumes"],720)
        self.assertEqual(r["concurrent_cpu_lower_ms_frame"],.0025)
        self.assertNotIn("display",r)
        for serial in (False,True):
            r=analyze(*fixture(serial=serial))
            self.assertEqual(r["reference_fps"],10)
            self.assertEqual(r["display"]["trial"]["fps"],10)
            self.assertEqual(r["order_only"],serial)
            self.assertEqual(r["trial"]["commands"],0 if serial else 11520)
            self.assertNotIn("concurrent_cpu_lower_ms_frame",r)

    def test_incomplete_or_mixed(self):
        for index,old,new in [
            (0,"main=101","main=103"), (0,"thread=555","thread=101"),
            (0,"cost=0","cost=1 serial=1"), (0,"mode=2","mode=1"),
            (0,"resumes=120","resumes=121"),(0,"draws=480","draws=0"),
            (0,"commands=1920","commands=19999"),(0,"index=4","index=5"),
            (0,"SplitEnd","SplitCancel"),(0,"waitNs=0","waitNs=20"),
            (1,"samples=120","samples=119"),(1,"inspect=0","inspect=1"),
            (2,"","CpuTimer"), (3,"rcpc=1","rcpc=0"),(3,"1280x720","1920x1080"),
            (3,"nonblack=555","nonblack=0"),(3," 299 5 4 "," 299 5 6 "),
        ]:
            args=fixture()
            args[index]=args[index].replace(old,new,1)
            with self.subTest(old=old,new=new),self.assertRaises(ValueError):analyze(*args)
        args=fixture()
        args[-1]=None
        with self.assertRaises(ValueError):analyze(*args)
        args=fixture(cost=True)
        args[0]=args[0].replace("concurrentNs=300000","concurrentNs=1234567")
        with self.assertRaises(ValueError):analyze(*args)

    def test_no_early_handoff(self):
        args=fixture()
        args[0]=args[0].replace("resumes=120","resumes=0")
        with self.assertRaisesRegex(ValueError,"handoffs"):analyze(*args)


if __name__=="__main__":
    unittest.main()

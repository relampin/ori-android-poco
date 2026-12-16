import unittest
from poco_route import guard,state


class RouteChecks(unittest.TestCase):
    def test_focus(self):
        window="Window{9 u0 com.poiopro.orinative/com.poiopro.orinative.MainActivity}"
        sample=f"100\n  showing=false\n temperature: 386\nThermal Status: 0\nmHoldScreenWindow={window}\nmCurrentFocus={window}"
        guard(sample,100)
        for k,v in (("100","101"),("showing=false","showing=true"),("386","446"),
                    ("Status: 0","Status: 2"),("mHoldScreenWindow","hidden"),("mCurrentFocus","hidden")):
            with self.assertRaises(ValueError):guard(sample.replace(k,v),100)

    def test_play(self):
        job="12-16 08:04:00.021 100 101 I OriJobs : "
        reading="12-16 08:04:00.021 100 102 I OriNative: Live 9403 47899 2700033 299 6626725 4 552"
        text="\n".join((job+"PlayStart frame=9240 unit=2462",job+"PlayActive frame=9360 unit=2462",reading))
        def read(s,n=0):return state(s,100,101,2462,9240,4,n)
        self.assertEqual(read(text),((9403,4),[9240,9360]))
        self.assertEqual(read(text,1),read(text))
        for k,v in (("PlayStart","PlayActive"),("9360","9480"),("9403","9490"),("2462","2463"),
                    ("299","298"),(" 4 "," 6 "),("101 I","110 I")):
            with self.assertRaises(ValueError):read(text.replace(k,v))
        with self.assertRaises(ValueError):read(text+"\n"+job+"LogicCancel frame=9499 unit=2462")
        with self.assertRaises(ValueError):read(text,2)

    def test_synthetic_route(self):
        # No device access. Replay a complete 16-action session, including
        # the wait for the trailing 120-frame activation record.
        from pathlib import Path
        import json,tempfile
        from unittest.mock import patch
        from contextlib import redirect_stdout
        from io import StringIO
        import poco_route
        from test_poco_frames import batch
        status=("5\nshowing=false\ntemperature: 388\nThermal Status: 0\n"
                "mHoldScreenWindow=Window{1 u0 com.poiopro.orinative/.MainActivity}\n"
                "mCurrentFocus=Window{1 u0 com.poiopro.orinative/com.poiopro.orinative.MainActivity}")
        taps=[]
        check_end=0
        def phone(*args):
            nonlocal check_end
            if args==("get-serialno",):return "sim"
            if args==("shell","wm size"):return "Physical size: 1220x2712"
            cmd=args[1]
            if cmd.startswith("pidof "):return status
            if cmd.startswith("if "):
                taps.append(cmd.split("input swipe ")[1].split(" &&")[0])
                return "OK"
            if not cmd.startswith("logcat "):raise AssertionError(cmd)
            n=len(taps)
            if n==16:check_end+=1
            frame=2401+n*40
            end=(frame//120)*120+(120 if check_end==2 else 0)
            jobs=["12-16 08:04:00.021 5 9 I OriJobs : Play"+("Active" if f>2400 else "Start")+
                  f" frame={f} unit=2462" for f in range(2400,end+1,120)]
            jobs.append(f"12-16 08:04:00.021 5 7 I OriNative: Live {frame} 1 22 299 23 {4+n} 511")
            return "\n".join(jobs)
        class Complete:
            def done(self):return False
            def result(self):pass
        class Pool:
            def __init__(self,**kw):pass
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def submit(self,fn,serial,pid,tid,p,*args,**kwargs):
                events=[batch(2401+40*i,2441+40*i,4+i) for i in range(17)]
                p.write_text("\n".join(map(json.dumps,events)))
                return Complete()
        report=dict(pid=5,host_tid=9,unit=2462,diagnostic=False,frames=1440,
                    display={"all":{"keys":4}},start=840)
        with tempfile.TemporaryDirectory() as td,patch.object(poco_route,"device",return_value=(phone,{"model":"2311DRK48I"})), \
             patch.object(poco_route,"ThreadPoolExecutor",Pool),patch.object(poco_route.time,"sleep"),redirect_stdout(StringIO()):
            prefix=str(Path(td)/"sim-")
            Path(prefix+"conditions.json").write_text(json.dumps(report))
            poco_route.measure(prefix)
            result=json.loads(Path(prefix+"movement.json").read_text())
        self.assertEqual(result["input_delta"],16)
        self.assertEqual(result["intervals"],640)
        self.assertEqual(result["activation"][-1],3120)
        self.assertEqual(len(taps),16)
        self.assertEqual(taps, [f"{x} {y} {x} {y} {ms}" for x,y,ms in poco_route.CYCLE*4])

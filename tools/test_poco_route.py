import unittest
from poco_route import guard,state


class RouteChecks(unittest.TestCase):
    def test_fresh_route_after_native_log_rotation(self):
        from poco_route import native_resume
        head="12-19 00:13:00.000 7 "
        log="\n".join([head+f"11 I OriJobs : PlayActive frame={f} unit=2510" for f in range(3000,3600,120)]
                      +[head+f"10 I OriNative: Live {f} 1 1 299 54 56 547" for f in (3310,3390,3460)])
        self.assertEqual(native_resume(log,7,11,2400),3120)
        for old,new in (("frame=3120","frame=3180"),("unit=2510","unit=2490"),("11 I","12 I"),
                        ("PlayActive","PlayStart"),("PlayActive","LogicCancel"),("54 56","54 55"),
                        ("299","301"),("56 547","56 0")):
            with self.assertRaises(ValueError):native_resume(log.replace(old,new,1),7,11,2400)
        with self.assertRaises(ValueError):native_resume(log,7,11,2410)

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

    def test_idle_counter_mismatch(self):
        from poco_route import idle_keys
        d={k:dict(keys=4,scene=299) for k in ("first","trial","last","all")}
        self.assertEqual(idle_keys(d),4)
        for value in (dict(keys=8,scene=299),dict(keys=4,scene=298),dict(scene=299)):
            with self.assertRaises(ValueError):idle_keys(dict(d,trial=value))

    def test_independent_play_phase(self):
        from poco_route import play_keys
        job="12-17 09:01:00.400 100 101 I OriJobs : "
        lines=[job+"PlayStart frame=7920 unit=2462",job+"PlayActive frame=8040 unit=2462"]
        lines.extend(f"12-17 09:01:02.004 100 105 I OriNative: Live {f} 47899 2700033 299 6626725 {k} 576"
                     for f,k in ((7921,21),(7970,22),(8030,22),(8088,22)))
        def keys(records):return play_keys("\n".join(records),100,101,2462,7920)
        self.assertEqual(keys(lines),22)
        for bad in (lines[:-1],lines[:1]+lines[2:],lines+[job+"LogicCancel frame=8092 unit=2462"],
                    lines[:-1]+[lines[-1].replace("22 576","23 576")],
                    lines[:-1]+[lines[-1].replace("299 ","298 ")],
                    lines[:-1]+[lines[-1].replace("22 576","22 0")]):
            with self.assertRaises(ValueError):keys(bad)

    def test_steady_identity(self):
        from poco_route import steady_start
        host="12-17 09:00:00.021 100 101 I "
        text="\n".join(host+x for x in (
            "OriNative: GuestSurface request=1280x720",
            "OriNative: CopyTrial supported=1 run=2",
            "OriJobs : PlayStart frame=7200 unit=2471",
            "OriJobs : PlayActive frame=7320 unit=2471",
            "OriNative: Live 7290 1 2 299 3 4 576",
            "OriNative: Live 7350 1 2 299 3 4 576",
            "OriNative: Live 7410 1 2 299 3 4 576"))
        self.assertEqual(steady_start(text,100),(101,7200))
        for src,dst in (("1280x720","1920x1080"),("run=2","run=1"),("2471","2470"),
                        ("7320","7560"),("7410 1 2 299","7410 1 2 300")):
            with self.assertRaises(ValueError):steady_start(text.replace(src,dst),100)
        for extra in ("OriJobs : LogicCancel frame=7411 unit=2471","OriPerf : WorkerTimer enabled=1",
                      "OriTextures : PresentTiming frame=7320 inspect=1","OriJobs : PlayStart frame=7200 unit=2471"):
            with self.assertRaises(ValueError):steady_start(text+"\n"+host+extra,100)

    def test_steady_log_rotation(self):
        from poco_route import resumed_steady_start,state
        base="12-17 10:30:00.000 25796 6538 I "
        def lines(items):return "\n".join(base+s for s in items)
        def live(frame):return f"OriNative: Live {frame} 1 1 299 100 5 576"
        saved=lines(["OriNative: GuestSurface request=1280x720","OriNative: CopyTrial supported=1 run=2",
                     "OriJobs : PlayStart frame=7080 unit=2471","OriJobs : PlayActive frame=7200 unit=2471",
                     live(7110),live(7180),live(7230)])
        recent=[f"OriJobs : PlayActive frame={f} unit=2471" for f in range(117600,118081,120)]
        recent.extend(live(f) for f in (118030,118070,118100))
        log=lines(recent)
        self.assertEqual(resumed_steady_start(saved,log,25796),(6538,117720))
        with self.assertRaises(ValueError):state(log,25796,6538,2471,117720,5,0)
        for bad in (log.replace("117960","117840"),log.replace("2471","2470"),log.replace("6538","6537"),
                    log.replace("118070 1 1 299","118070 1 1 8"),lines(recent[2:]),
                    lines(recent+["OriJobs : LogicCancel frame=118101 unit=2471"]),
                    lines(recent+["OriPerf : WorkerTimer enabled=1"]),
                    lines(recent+["OriNative: GuestSurface request=1280x720"])):
            with self.assertRaises(ValueError):resumed_steady_start(saved,bad,25796)
        with self.assertRaises(ValueError):resumed_steady_start(saved.replace("1280","1920"),log,25796)

    def test_synthetic_route(self):
        for keys in (4,8):
            with self.subTest(keys=keys):self.simulate(keys)

    def test_next_record_preserves_incomplete_captures(self):
        import tempfile
        from pathlib import Path
        from poco_route import next_record
        with tempfile.TemporaryDirectory() as td:
            prefix=str(Path(td)/"test-")
            raw,summary=next_record(prefix)
            self.assertEqual(raw.name,"test-movement.jsonl")
            raw.touch()
            _,second=next_record(prefix)
            self.assertEqual(second.name,"test-movement-2.json")
            second.touch()
            self.assertEqual(next_record(prefix)[0].name,"test-movement-3.jsonl")

    def simulate(self,keys):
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
            jobs.append(f"12-16 08:04:00.021 5 7 I OriNative: Live {frame} 1 22 299 23 {keys+n} 511")
            return "\n".join(jobs)
        class Complete:
            def done(self):return False
            def result(self):pass
        class Pool:
            def __init__(self,**kw):pass
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def submit(self,fn,serial,pid,tid,p,*args,**kwargs):
                events=[batch(2401+40*i,2441+40*i,keys+i) for i in range(17)]
                p.write_text("\n".join(map(json.dumps,events)))
                return Complete()
        report=dict(pid=5,host_tid=9,unit=2462,diagnostic=False,frames=1440,
                    display={k:dict(keys=keys,scene=299) for k in ("first","trial","last","all")},start=840)
        with tempfile.TemporaryDirectory() as td,patch.object(poco_route,"device",return_value=(phone,{"model":"2311DRK48I"})), \
             patch.object(poco_route,"ThreadPoolExecutor",Pool),patch.object(poco_route.time,"sleep"),redirect_stdout(StringIO()):
            prefix=str(Path(td)/"sim-")
            Path(prefix+"conditions.json").write_text(json.dumps(report))
            poco_route.measure(prefix)
            result=json.loads(Path(prefix+"movement.json").read_text())
        self.assertEqual(result["input_delta"],16)
        self.assertEqual((result["keys"],result["keys_end"]),(keys,keys+16))
        self.assertEqual(result["intervals"],640)
        self.assertEqual(result["activation"][-1],3120)
        self.assertEqual(len(taps),16)
        self.assertEqual(taps, [f"{x} {y} {x} {y} {ms}" for x,y,ms in poco_route.CYCLE*4])

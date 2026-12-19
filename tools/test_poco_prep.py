"""Synthetic logs only. Do not reuse fixture timings as device evidence."""
import io
import unittest
from unittest.mock import Mock
from contextlib import redirect_stdout
from test_poco_logic import fixture
from test_poco_frames import batch
from poco_split_run import preparation_report,stream,TAGS,resumed_pid,retry_empty_log
from poco_prep_batch import dimensions,summarize


class TestPrep(unittest.TestCase):
    def data(self,detail):
        jobs,t,p=fixture(detail)
        jobs=jobs.replace("unit=426","unit=610").replace("LogicWindow","PrepWindow")
        n=500 if detail else 0
        for fast in (0,1):
            jobs=jobs.replace(f"fast={fast} calls={n} items={n*4} small={n//2} used={fast*n}",
                              f"fast={fast} calls={n} bytes={n*512} alias=0 eligible={n} prefix={n*256} foreignSrc=0 foreignDst=0 mapped={n} ran={fast}")
        prefix="12-15 14:22:45.009 100  101 I OriNative: "
        native=prefix+"GuestSurface request=1280x720\n"+prefix+"CopyTrial frame=7301 rcpc=1\n"
        native+="".join(prefix+f"Live {f} 1 1 299 5 4 576\n" for f in range(7450,8880,40))
        native+="".join(prefix+f"Surface 0 nonblack=555 frame={f}\n" for f in range(7500,8880,100))
        d=dict(OriNative=native,OriJobs=jobs,OriPerf=p,OriTextures=t)
        events=[dict(batch(7440,8880,pid=100,keys=4),tid=101)]
        return d,events

    def test_retry_only_empty_same_process(self):
        files={t:io.StringIO() for t in TAGS}
        self.assertTrue(retry_empty_log(files,0,"100",100))
        self.assertFalse(retry_empty_log(files,0,"101",100))
        self.assertFalse(retry_empty_log(files,1,"100",100))
        files["OriNative"].write("Live")
        self.assertFalse(retry_empty_log(files,0,"100",100))

    def test_stream_and_report(self):
        for detail in (False,True):
            d,events=self.data(detail)
            logs={k:io.StringIO() for k in TAGS}
            tids=[]
            with redirect_stdout(io.StringIO()):
                stream("".join(d[k] for k in ("OriPerf","OriTextures","OriNative","OriJobs")).splitlines(True),
                       100,logs,tids.append,prep=True)
            self.assertEqual(tids,[101])
            r=preparation_report(lambda tag:logs[tag].getvalue(),100,events,detail)
            if detail:
                self.assertNotIn("display",r)
                self.assertEqual(dimensions(r),(4,8))
            else:
                self.assertEqual(r["reference_fps"],10)
                with self.assertRaises(ValueError):dimensions(r)
            for before,after in [("1280x720","1920x1080"),("nonblack=555","nonblack=0"),
                                 (" 299 5 4 "," 299 5 5 "),("rcpc=1","rcpc=0")]:
                invalid=dict(d,OriNative=d["OriNative"].replace(before,after,1))
                with self.assertRaises(ValueError):preparation_report(invalid.get,100,events,detail)

    def test_cost_waits_for_trailing_worker_end(self):
        d,events=self.data(True)
        perf=d["OriPerf"].splitlines(True)
        lines=perf[:-3]+(d["OriTextures"]+d["OriNative"]+d["OriJobs"]).splitlines(True)+perf[-3:]
        def collect(lines):
            logs={k:io.StringIO() for k in TAGS}
            with redirect_stdout(io.StringIO()):
                stream(lines,100,logs,lambda _:None,prep=True)
            return logs
        logs=collect(lines)
        self.assertEqual(logs["OriPerf"].getvalue(),d["OriPerf"])
        preparation_report(lambda tag:logs[tag].getvalue(),100,events,True)
        with self.assertRaises(RuntimeError):collect(lines[:-1])

    def test_main_pair(self):
        for cost in (False,True):
            d,events=self.data(cost)
            jobs=d["OriJobs"].replace("unit=610","unit=1426").replace("PrepWindow","PairWindow")
            n=500 if cost else 0
            for fast in (0,1):
                jobs=jobs.replace(f"calls={n} bytes={n*512} alias=0 eligible={n} prefix={n*256} foreignSrc=0 foreignDst=0 mapped={n} ran={fast}",
                                  f"calls={n} used={n*fast} ran={fast}")
            d["OriJobs"]=jobs
            with self.assertRaises(ValueError):preparation_report(d.get,100,events,cost)
            logs={k:io.StringIO() for k in TAGS}
            with redirect_stdout(io.StringIO()):
                stream("".join(d[k] for k in ("OriPerf","OriTextures","OriNative","OriJobs")).splitlines(True),
                       100,logs,lambda _:None,prep=True)
            r=preparation_report(lambda tag:logs[tag].getvalue(),100,events,cost,1426)
            self.assertEqual(r["unit"],1426)
            if cost:self.assertEqual((r["reference"]["used"],r["trial"]["used"]),(0,3000))
            else:self.assertEqual(r["reference_fps"],10)
            for src,dest in [("ran=1","ran=0"),("ran=0","ran=1"),(f"used={n} ","used=121 ")]:
                with self.assertRaises(ValueError):
                    preparation_report(dict(d,OriJobs=jobs.replace(src,dest,1)).get,100,events,cost,1426)

    def test_main_comparison_requires_both_optimizations(self):
        for cost in (False,True):
            d,events=self.data(cost)
            n=500 if cost else 0
            jobs=d["OriJobs"].replace("unit=610","unit=2470").replace("PrepWindow","MainWindow")
            for fast in (0,1):
                jobs=jobs.replace(f"calls={n} bytes={n*512} alias=0 eligible={n} prefix={n*256} foreignSrc=0 foreignDst=0 mapped={n} ran={fast}",
                                  f"pair=1 render=1 main={fast}")
            d["OriJobs"]=jobs
            self.assertEqual(preparation_report(d.get,100,events,cost,2470)["unit"],2470)
            for src,dest in (("pair=1","pair=0"),("render=1","render=0"),("main=1","main=0"),("main=0","main=1")):
                with self.assertRaises(ValueError):
                    preparation_report(dict(d,OriJobs=jobs.replace(src,dest,1)).get,100,events,cost,2470)

    def test_render_and_command_stream(self):
        for unit,cost in ((2490,False),(2490,True),(2491,False),(2491,True),(2510,False),(2510,True)):
            d,events=self.data(cost)
            n=500 if cost else 0
            jobs=d["OriJobs"].replace("unit=610",f"unit={unit}").replace("PrepWindow","RenderWindow")
            clock=int(cost and unit==2491)
            for fast in (0,1):
                jobs=jobs.replace(f"calls={n} bytes={n*512} alias=0 eligible={n} prefix={n*256} foreignSrc=0 foreignDst=0 mapped={n} ran={fast}",
                                  f"pair={2 if fast and unit==2510 else 1} render=1 main=1 modules={7 if fast or unit in (2491,2510) else 3} cs={456 if unit==2491 else 0} "
                                  f"slices={120*clock} concurrent={30*clock} csNs={120000000*clock} overlapNs={60000000*clock}")
            d["OriJobs"]=jobs
            r=preparation_report(d.get,100,events,cost,unit)
            if cost:
                self.assertIn("first",r["conditions"]["trial"])
                self.assertNotIn("fps",r["conditions"]["trial"])
                self.assertNotIn("display",r)
            if unit==2510:
                with self.assertRaises(ValueError):
                    preparation_report(dict(d,OriJobs=jobs.replace("pair=2","pair=1",1)).get,100,events,cost,unit)
            if clock:self.assertEqual(r["trial"]["overlap_lower_ms_frame"],0.5)
            if not cost:self.assertEqual(r["reference_fps"],10)
            for src,dest in (("render=1","render=0"),("modules=7","modules=3"),
                             ("cs=","cs=55"),("overlapNs=","overlapNs=999999999")):
                with self.assertRaises(ValueError):
                    preparation_report(dict(d,OriJobs=jobs.replace(src,dest,1)).get,100,events,cost,unit)

    def test_wide_comparison_checks_all_paths(self):
        for cost in (False,True):
            d,events=self.data(cost)
            n=500 if cost else 0
            jobs=d["OriJobs"].replace("unit=610","unit=2480").replace("PrepWindow","WideWindow")
            for fast in (0,1):
                jobs=jobs.replace(f"calls={n} bytes={n*512} alias=0 eligible={n} prefix={n*256} foreignSrc=0 foreignDst=0 mapped={n} ran={fast}",
                                  f"pair=1 render=1 main=1 modules={3*fast}")
            d["OriJobs"]=jobs
            self.assertEqual(preparation_report(d.get,100,events,cost,2480)["unit"],2480)
            for src,dest in (("pair=1","pair=0"),("render=1","render=0"),("main=1","main=0"),
                             ("modules=3","modules=1"),("modules=3","modules=2"),("modules=0","modules=3")):
                with self.assertRaises(ValueError):
                    preparation_report(dict(d,OriJobs=jobs.replace(src,dest,1)).get,100,events,cost,2480)

    def test_combined_dispatch(self):
        for unit in (2462,2463):
            d,events=self.data(False)
            jobs=d["OriJobs"].replace("unit=610",f"unit={unit}").replace("PrepWindow","CombinedWindow")
            for fast in (0,1):
                jobs=jobs.replace(f"calls=0 bytes=0 alias=0 eligible=0 prefix=0 foreignSrc=0 foreignDst=0 mapped=0 ran={fast}",
                                  f"pair={fast} render={fast} block={fast*int(unit==2463)}")
            d["OriJobs"]=jobs
            self.assertEqual(preparation_report(d.get,100,events,False,unit)["reference_fps"],10)
            for k in ("pair","render","block"):
                with self.assertRaises(ValueError):
                    preparation_report(dict(d,OriJobs=jobs.replace(k+"=0",k+"=1",1)).get,100,events,False,unit)

    def test_scan(self):
        for cost in (False,True):
            d,events=self.data(cost)
            n=500 if cost else 0
            d["OriJobs"]=d["OriJobs"].replace("unit=610","unit=323").replace("PrepWindow","ScanWindow").replace(
                f"bytes={n*512} alias=0 eligible={n} prefix={n*256} foreignSrc=0 foreignDst=0 mapped={n} ",f"eligible={n} ")
            r=preparation_report(d.get,100,events,cost,323)
            self.assertEqual(r["unit"],323)
            for src,dest in [("ran=1","ran=0"),(f"eligible={n} ","eligible=501 ")]:
                with self.assertRaises(ValueError):
                    preparation_report(dict(d,OriJobs=d["OriJobs"].replace(src,dest,1)).get,100,events,cost,323)

    def test_local_block(self):
        for cost in (True,False):
            d,events=self.data(cost)
            n=500 if cost else 0
            jobs=d["OriJobs"].replace("unit=610","unit=1330").replace("PrepWindow","BlockWindow")
            jobs=jobs.replace(f"bytes={n*512} alias=0",f"large={n}").replace(f"foreignSrc=0 foreignDst=0 mapped={n} ","")
            d["OriJobs"]=jobs
            r=preparation_report(d.get,100,events,cost,1330)
            self.assertEqual(r["unit"],1330)
            if cost:self.assertEqual(r["trial"]["prefix"],768000)
            else:self.assertEqual(r["reference_fps"],10)
            for src,dest in [("ran=1","ran=0"),("ran=0","ran=1"),(f"prefix={n*256} ","prefix=111 ")]:
                with self.assertRaises(ValueError):
                    preparation_report(dict(d,OriJobs=jobs.replace(src,dest,1)).get,100,events,cost,1330)

    def test_resume_wide_requires_048(self):
        info=dict(model="2311DRK48I")
        for mode in ("logicwide","logicwidecost","logicwideplay"):
            with self.assertRaises(SystemExit):
                resumed_pid(Mock(side_effect=["101","versionName=0.20.47"]),info,101,mode)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(resumed_pid(Mock(side_effect=["101","versionName=0.20.48"]),info,101,mode),101)

    def test_collect_resumed_process(self):
        info=dict(model="2311DRK48I")
        phone=Mock(side_effect=["101"," versionName=0.20.45 "])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(resumed_pid(phone,info,101,"logic610cost"),101)
        self.assertEqual(phone.call_count,2)
        for pid,mode,reply in [(0,"logic610",[]),(101,"split",[]),
                (101,"logic610",["102"]),(101,"logic610cost",["101","versionName=0.20.44"])]:
            with self.assertRaises(SystemExit):resumed_pid(Mock(side_effect=reply),info,pid,mode)

    def test_private_batch_input(self):
        raw="round,packed,limit,lanes,active,mask,wall,cpu\n"
        raw+="".join(f"{i},{p},{n},{n},1,1,500,600\n" for i in range(1,25)
                     for p in (0,1) for n in (1,2,4,8))
        self.assertEqual(len(summarize(raw)),8)
        self.assertEqual(summarize(raw)[0]["sampled_cpus"],[0])
        with self.assertRaises(ValueError):summarize(raw.replace(",1,500,600",",3,500,600",1))
        for bad in (raw+raw,raw.replace(",500,",",0,",1),raw.replace("1,0,1,1,1","1,0,1,1,2",1)):
            with self.assertRaises(ValueError):summarize(bad)

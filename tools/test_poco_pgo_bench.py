import copy
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from poco_pgo_bench import (ORDER, activation, analyze, boundaries, replay, menu_keys,
                            startup_summary, screen_summary)


def fixtures(*, reverse_second=False):
    ticks = [-1000000]
    edges = [0]
    for i,trained in enumerate(ORDER[1:],1):
        if reverse_second and i > 4:
            trained = not trained
        delta = 50000000 if trained else 62500000
        ticks.extend(edges[-1]+delta//2+j*delta for j in range(120))
        edges.append(edges[-1]+120*delta)
    offset=1000000000
    edges=[t+offset for t in edges]
    ticks=[t+offset for t in ticks]+[edges[-1]+1000000]
    events=[]
    for i in range(0,len(ticks),60):
        frame=7200+120+i
        head=f"12.45 10 20 I OriNative: Live {frame} 12 23 299 33 4 576\n"
        body="\n".join(f"0 {n} 0" for n in ticks[i:i+120])
        events.append(dict(pid=10,tid=20,layer="abc SurfaceView[game]",
                           data=head+"Times\n"+body+"\nTask\ntemperature: 395"))
    buffers=[dict(layer="abc",buffers=[["1","size","1280x720"]])]*2
    return events,edges,buffers


def start_log(size):
    def msg(tag,text):
        return f"12-30 19:07:50.125 10 20 I {tag}: {text}\n"
    return (msg("OriNative","GuestSurface request="+size)
            +msg("OriNative","CopyTrial supported=1 run=2")
            +msg("OriNative","CopyTrial frame=6901 rcpc=1")
            +msg("OriNative","StagedUpdates enabled=1 limit=4096")
            +msg("OriTextures","Pool chunkMiB=8")
            +msg("OriNative","Live 6930 12 23 299 33 4 576")
            +msg("OriJobs","PlayStart frame=7200 unit=2540")
            +msg("OriNative","ResourcesOn frame=7200 mode=0 reader=0 lanes=0 timing=0"))


class PairTests(unittest.TestCase):
    def test_screen_rest_requires_same_surface_and_cool_foreground(self):
        begin = (20, "PgoRest begin frame=5150")
        armed = (10, "ScreenRest armed surface=3")
        ready = (10, "ScreenRest resumed surface=3 battery=389")
        end = (20, "PgoRest end frame=5150 ticks=1000 battery=389")
        rows = [begin, armed, ready, end]
        self.assertEqual(screen_summary(rows, 10, 20, 1080)["resume_c"], 38.9)
        for invalid in (rows[:3], [armed, begin, ready, end], [begin, armed, end, ready],
                        [begin, armed, (10, ready[1].replace("=3 ", "=4 ")), end],
                        [begin, armed, (10, ready[1].replace("389", "390")), end],
                        [*rows, (20, "StartupPresent scene=307")]):
            with self.assertRaises(ValueError):
                screen_summary(invalid, 10, 20, 1080)

    def test_replacement_requires_complete_transfer_on_correct_threads(self):
        native = [(20, "PgoRest begin frame=5150"), (10, "ScreenRest armed surface=1"),
                  (10, "ScreenSwap lost surface=1"), (10, "ScreenSwap queued old=1 new=3"),
                  (10, "ScreenRest resumed surface=3 battery=385"),
                  (20, "PgoRest end frame=5150 ticks=3500 battery=385"),
                  (20, "ScreenSwap ready width=1920 height=1080")]
        self.assertEqual(screen_summary(native, 10, 20, 1080)["resumed_surface"], 3)
        for broken in (native[:-1], [*native, native[-1]], native[:2]+native[3:],
                       native[:4]+native[-1:]+native[4:6],
                       [*native[:-1], (10,native[-1][1])],
                       [*native[:-1], (20,native[-1][1].replace("1920","1280"))]):
            with self.assertRaises(ValueError):
                screen_summary(broken, 10, 20, 1080)

    def test_startup_present(self):
        begin = (20, "StartupPresent scene=307 shown=39 shaders=100 tests=1 done=0")
        end = (20, "StartupPresent scene=305 shown=99 shaders=220 tests=60 done=1")
        rest = (20, "PgoRest begin frame=110")
        self.assertEqual(startup_summary([begin, end, rest], 20, 1080)["tests"], 60)
        self.assertIsNone(startup_summary([rest], 20, 1080))
        with self.assertRaises(ValueError):
            startup_summary([rest], 20, 1080, required=True)
        for native in ([begin, rest], [begin, rest, end], [end, begin, rest],
                       [begin, (22, end[1]), rest], [begin, end, end, rest],
                       [begin, (20, end[1].replace("60 ", "62 ")), rest],
                       [begin, (20, end[1].replace("305", "307")), rest],
                       [begin, (20, end[1]+" extra"), rest]):
            with self.subTest(native=native), self.assertRaises(ValueError):
                startup_summary(native, 20, 1080)
        with self.assertRaises(ValueError):
            startup_summary([begin, end, rest], 20, 720)

    def test_title_input_baseline(self):
        prefix="01-02 01:21:39.345 10 20 I OriNative: "
        begin=prefix+"PgoRest begin frame=4859\n"
        paused=prefix+"Live 4858 47874 2505750 8 5255927 2 576\n"
        end=prefix+"PgoRest end frame=4859 ticks=2880 battery=-1\n"
        self.assertEqual(menu_keys(begin+paused*3+end,10),6)
        self.assertEqual(menu_keys(begin+paused*3+end,10,at_menu=True),5)
        with self.assertRaises(ValueError):
            menu_keys(begin+end,10,at_menu=True)
        self.assertEqual(menu_keys(begin+end,10),4)
        self.assertEqual(menu_keys(start_log("1280x720"),10),4)
        for bad in (begin+paused+end,begin+paused*3,begin+paused*3+paused.replace("2 576","3 576")+end,
                    begin+paused.replace(" 8 "," 299 ")*3+end,begin+paused*3+end.replace("4859","4860")):
            with self.assertRaises(ValueError):
                menu_keys(bad,10)

    @patch("poco_pgo_bench.device", side_effect=AssertionError("offline replay used ADB"))
    def test_replay_after_interruption(self, _):
        events,edges,buffers=fixtures()
        launch=start_log("1280x720")
        # Simulate losing USB part-way through BAAB. Four endpoints are not
        # enough for ABBA and dropped presentation data must not be guessed.
        logs=[]
        for i,t in enumerate(edges):
            frame=7320+120*i
            row=f"{t/1e9:.6f} 10 20 I OriJobs : "
            logs.append(row+f"PlayActive frame={frame} unit=2540\n"
                        +row+f"PgoWindow frame={frame} index={i} trained={ORDER[i]}\n")
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            prefix=str(Path(tmp)/"test-")
            Path(prefix+"buffers.json").write_text(json.dumps(buffers))
            data=Path(prefix+"pair.jsonl")
            history=Path(prefix+"windows.log")
            data.write_text("\n".join(map(json.dumps,events[:10])))
            history.write_text("".join(logs[:4]))
            with self.assertRaises(ValueError):
                replay(prefix,10,720,launch,first_round=True)
            history.write_text("".join(logs[:6]))
            with self.assertRaises(ValueError):
                replay(prefix,10,720,launch)
            report=replay(prefix,10,720,launch,first_round=True)
            self.assertEqual((report["rounds"],report["control"]["intervals"]),(1,222))
            self.assertEqual(len(report["by_round"]),1)
            self.assertEqual(report["by_round"][0]["control"],report["control"])
            self.assertTrue(Path(prefix+"pair-first-round.json").exists())
            self.assertFalse(Path(prefix+"pair.json").exists())
            data.write_text("\n".join(map(json.dumps,events[:4])))
            with self.assertRaises(ValueError):
                replay(prefix,10,720,launch,first_round=True)
            history.write_text("".join(logs))
            data.write_text("\n".join(map(json.dumps,events)))
            self.assertEqual(replay(prefix,10,720,launch)["rounds"],2)
            self.assertTrue(Path(prefix+"pair.json").exists())

    def test_opposite_rounds(self):
        events,edges,buffers=fixtures(reverse_second=True)
        result=analyze(events,edges,buffers,720,10,20,7200)
        # A balanced pooled result can hide effects in opposite directions.
        self.assertEqual(result["percent"],0)
        self.assertEqual(result["control"]["fps"],17.778)
        first,second=result["by_round"]
        self.assertEqual((first["delta_fps"],first["percent"]),(4,25))
        self.assertEqual((second["delta_fps"],second["percent"]),(-4,-20))
        for key in ("control","pgo"):
            self.assertEqual(first[key]["intervals"]+second[key]["intervals"],
                             result[key]["intervals"])

    def test_checked_timestamps(self):
        events,edges,buffers=fixtures()
        for n in (5,9):
            result=analyze(events,edges[:n],buffers,720,10,20,7200)
            self.assertEqual(result["pgo"]["fps"],20)
            self.assertEqual(result["control"]["fps"],16)
            self.assertEqual(result["percent"],25)
            self.assertEqual(result["pgo"]["intervals"],111*(n-1)//2)
        for n in (0,4,6,8):
            with self.assertRaises(ValueError):
                analyze(events,edges[:n],buffers,720,10,20,7200)
        for old,new in ((" 4 576"," 5 576"),(" 299 "," 298 ")):
            bad=copy.deepcopy(events)
            bad[4]["data"]=bad[4]["data"].replace(old,new)
            with self.assertRaises(ValueError):
                analyze(bad,edges,buffers,720,10,20,7200)
        with self.assertRaises(ValueError):
            analyze(events,edges,buffers,1080,10,20,7200)
        with self.assertRaises(ValueError):
            analyze(events[:3]+events[6:],edges,buffers,720,10,20,7200)

    def test_boundary_order(self):
        log=""
        for i,trained in enumerate(ORDER):
            frame=7320+120*i
            log+=f"{i+1}.780 10 20 I OriJobs : PlayActive frame={frame} unit=2540\n"
            log+=f"{i+1}.781 10 20 I OriJobs : PgoWindow frame={frame} index={i} trained={trained}\n"
        self.assertEqual(len(boundaries(log,10,20,7200)),9)
        for change in ("index=2", "trained=1"):
            with self.assertRaises(ValueError):
                boundaries(log.replace("index=1 trained=0",change),10,20,7200)
        with self.assertRaises(ValueError):
            boundaries(log,10,22,7200)

    def test_activation(self):
        log=start_log("1920x1080")
        self.assertEqual(activation(log,10,1080),(20,7200))
        for wrong in (log.replace("1920x1080","1280x720"),log.replace("chunkMiB=8","chunkMiB=16"),
                      log.replace("rcpc=1","rcpc=0"),log.replace("6901","7201"),
                      log.replace("CopyTrial frame","Other frame"),
                      log+"12-30 19:07:51.125 10 20 I OriNative: CopyTrial exit\n",
                      log.replace("20 I OriNative: CopyTrial frame","21 I OriNative: CopyTrial frame"),
                      log+"12-30 19:07:51.125 10 20 I OriPerf: Probe\n", log.replace("unit=2540","unit=2471")):
            with self.assertRaises(ValueError):
                activation(wrong,10,1080)

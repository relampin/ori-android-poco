import unittest
from unittest.mock import patch
from poco_stages import OPS, analyze, frame_row, packets, pause_totals


def native(text, tag="OriNative"):
    return f"12-19 01:02:03.123  99  100 I {tag}: {text}\n"


TIMER = "StageTimer tid=100 enabled=1 error=0"
PACKET = "StagePC frame=7321 index=0 total=8 data=" + "b/abcdef,"*7 + "0/0,"
STAGE = ("Stage53 frame=7321 wall=234000 main=10000 render=155000 other=0 "
         "create=2/1200 map=1/30 unmap=1/20 copy=1/120 update=0/0 mips=0/0 "
         "query=5/500 flush=0/0 buffer=0/0 misc=0/0 sleep=1/600 "
         "mapped=1/200000 unmatched=0 yields=3/0/1/2/0/1 peak=0/11/1100 failed=0 errors=0")


class StageTests(unittest.TestCase):
    def test_all_frame_profile(self):
        start = (native("GuestSurface request=1280x720") +
                 native("PlayStart frame=7200 unit=2540", "OriJobs") +
                 native("StagedUpdates enabled=1 limit=4096") +
                 native("ResourcesOn frame=7200 mode=0 reader=0 lanes=0 timing=1") +
                 native(TIMER) + native("PlayActive frame=7320 unit=2540", "OriJobs"))
        regular = STAGE.replace("234000","51000").replace("155000","14000").replace("200000","1200").replace("main=10000","main=35000")
        end = native("PlayActive frame=7440 unit=2540", "OriJobs")
        samples = native("StagePC frame=7321 index=0 total=3 data=0/abc,b/0,0/abc,")
        empty = native("StageEmpty frame=7322")
        rows = native(regular)+native(regular.replace("7321","7322"))
        log = start + samples + empty + rows + end
        cfg = dict(version="0.20.54",mode="base",timing=True,reader=0,frame=7200,lanes=0,staged_updates=True)
        run = dict(pid=99,tid=100,first=7320,last=7322,scene=299,input_delta=16,unit=2540,resources=cfg)
        with patch("poco_stages.resolve",return_value={0:"-",0xabc:"fn+0x4"}):
            common = analyze(log,run,None)["logic"]["common"]
            self.assertEqual((common["frames"],common["main_over_budget"],common["empty_frames"]),(2,2,1))
            self.assertEqual(common["main_functions"],[("fn",2)])
            self.assertEqual(common["by_slot"],{"0":2,"11":1})
            lost = analyze(log.replace(empty,native("StageDrop frame=7322 samples=2")),run,None)
            self.assertEqual(lost["logic"]["common"]["discarded_frames"],1)
            for wrong in (log.replace(empty,""),log.replace(empty,empty*2),log.replace(samples,""),
                          log.replace("2540","2471"),log.replace(rows,native(regular)),
                          log.replace("limit=4096","limit=8192"),log.replace("total=3","total=8")):
                with self.assertRaises(ValueError):
                    analyze(wrong,run,None)

    def test_pause_totals(self):
        row = frame_row(STAGE)
        row.update(samples=8, io=dict(reads=1, bytes=100, readUs=20, presentUs=200))
        totals = pause_totals([row, dict(row, wall=200000, io=None), row])
        self.assertEqual(totals["count"], 2)
        self.assertEqual(totals["totals"]["native_us"], 3740)
        self.assertEqual(totals["totals"]["cpu_us"], 330000)
        self.assertEqual(totals["ops"]["mapped"]["us"], 400000)
        self.assertEqual(totals["io"]["readUs"], 40)
        self.assertEqual(totals["yields"]["critical"], 2)
        self.assertEqual(pause_totals([])["count"], 0)

    def test_no_double_count(self):
        stage = frame_row(STAGE)
        self.assertEqual(stage["native_us"], 1870)
        self.assertEqual(stage["ops"]["mapped"], dict(count=1, us=200000))
        self.assertEqual(stage["cpu_us"], 165000)
        self.assertEqual(stage["yields"]["critical"], 1)
        self.assertEqual(stage["peak"]["slot"], 11)
        self.assertEqual(len(stage["ops"]), len(OPS) + 1)
        for a, b in (("errors=0", "errors=1"), ("main=10000", "main=-1"),
                     ("map=1/30", "map=0/30"), ("2/1200", "2/234000"), ("0/11/1100", "0/11/1201")):
            with self.assertRaises(ValueError):
                frame_row(STAGE.replace(a, b))

    def test_packet_loss(self):
        lines = [(100, TIMER), (100, PACKET)]
        self.assertEqual(packets(lines, 100)[0][7321][-1], (0, 0))
        samples, lost = packets(lines + [(100, "StageDrop frame=7321 samples=1")], 100)
        self.assertEqual((samples, lost), ({}, {7321: 1}))
        for bad in (lines[1:], lines + lines[1:], [(100, TIMER), (101, PACKET)],
                    [(100, TIMER), (100, PACKET.replace("total=8", "total=9"))]):
            with self.assertRaises(ValueError):
                packets(bad, 100)

    def test_route(self):
        log = (native("GuestSurface request=1280x720") +
               native("PlayStart frame=7200 unit=2471", "OriJobs") +
               native("ResourcesOn frame=7200 mode=2 reader=0 lanes=8 timing=1") +
               native(TIMER) + native("PlayActive frame=7320 unit=2471", "OriJobs") +
               native(PACKET) + native(STAGE) +
               native("FrameIO frame=7321 level=299 changed=0 wallUs=234000 reads=1 bytes=100 readUs=20 presentUs=200 invalid=0") +
               native("PlayActive frame=7440 unit=2471", "OriJobs"))
        config = dict(version="0.20.53", mode="bc7", timing=True, reader=0, frame=7200, lanes=8)
        run = dict(pid=99, tid=100, first=7320, last=7432, scene=299, input_delta=16, resources=config)
        with patch("poco_stages.resolve", return_value={0: "-", 0xabcdef: "example+0x4"}):
            result = analyze(log, run, None)
            self.assertEqual(result["slow_samples"][0], ("11/example", 7))
            self.assertEqual(result["selected"][0]["by_slot"], {"11": 7, "0": 1})
            self.assertEqual(result["selected"][0]["hot_pc"], [("11/example+0x4", 7)])
            with self.assertRaises(ValueError):
                analyze(log, dict(run, resources=dict(config, staged_updates=True)), None)
            for bad in (log.replace("wallUs=234000", "wallUs=400000"), log.replace(native(STAGE), ""),
                        log.replace("frame=7440", "frame=7560"), log.replace("1280x720", "1920x1080")):
                with self.assertRaises(ValueError):
                    analyze(bad, run, None)
            with self.assertRaises(ValueError):
                analyze(log, dict(run, resources=dict(config, timing=False)), None)


if __name__ == "__main__":
    unittest.main()

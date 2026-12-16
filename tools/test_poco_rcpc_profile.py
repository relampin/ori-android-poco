"""Synthetic post-RCpc windows, with no device or game data."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from poco_cpu import name_local_samples
from poco_rcpc_profile import profile, select, verify


def line(tag, tid, message):
    return f"12-15 10:00:00.000 100 {tid} I {tag}: {message}\n"


def fixture():
    def native(tid, message):
        return line("OriNative", tid, message)
    log = native(101, "GuestSurface request=1280x720")
    log += native(101, "CopyTrial supported=1 run=2")
    log += native(101, "CopyTrial frame=6001 rcpc=1")
    for f in range(6090, 6411, 40):
        log += native(102, f"Live {f} 1 2 299 60000 6 576")
    for f in (6100, 6200, 6300, 6400):
        log += native(100, f"Surface 0 nonblack=550 frame={f}")
    perf = line("OriPerf", 101, "CpuTimer tid=101 enabled=1 error=0")
    for i in range(8):
        a = 6121 + i*30
        head = f"seq={i+1} from={a} to={a+29}"
        perf += line("OriPerf", 101, f"CpuOwners {head} ids=6500000000,700000000b,")
        perf += line("OriPerf", 101, f"CpuPc {head} pc=1000,2000,")
        perf += line("OriPerf", 101, f"CpuEnd from={a} to={a+29} captured=2 lost=0")
    return log, perf


class PostRcpc(unittest.TestCase):
    def test_hidden_ranges(self):
        names = {0:"-", 99:"local+0x63", 100:"local+0x64", 104:"local+0x68",
                 108:"local+0x6c", 112:"local+0x70"}
        name_local_samples(names, [(100,108,"candidate"),(108,112,"reference")])
        self.assertEqual(list(names.values()), ["-","local+0x63","candidate+0x0",
                                                "candidate+0x4","reference+0x0","local+0x70"])
        with self.assertRaises(ValueError):
            name_local_samples({100:"export+0x0"}, [(100,108,"hidden")])

    def test_exact_window(self):
        log, perf = fixture()
        first, last, evidence = select(log, perf, 100, 240)
        self.assertEqual((first, last), (6121, 6360))
        self.assertEqual(evidence["rcpc_frame"], 6001)
        self.assertEqual(evidence["inputs"], 6)
        self.assertEqual(evidence["host_tid"], 101)
        self.assertEqual(select(log.replace("frame=6001","frame=6000"), perf, 100, 240)[:2],
                         (6121, 6360))

    def test_no_mixed_runs(self):
        log, perf = fixture()
        for a,b in [("1280x720","1920x1080"),("run=2","run=1"),
                    ("rcpc=1","rcpc=0"), ("nonblack=550 frame=6200","nonblack=0 frame=6200"),
                    ("Live 6210","Bad 6210"), ("6210 1 2 299","6210 1 2 298"),
                    ("6210 1 2 299 60000 6","6210 1 2 299 60000 7"),
                    (" 101 I OriNative: CopyTrial frame"," 111 I OriNative: CopyTrial frame"),
                    (" 100 102 I"," 200 102 I")]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                select(log.replace(a,b), perf, 100, 240)
        for change in ("CopyTrial exit frame=6215","CopyTrial frame=6215 rcpc=0"):
            with self.assertRaises(ValueError):
                select(log+line("OriNative",101,change),perf,100,240)
        with self.assertRaises(ValueError):
            select(log,perf,100,119)
        with self.assertRaises(ValueError):
            select(log,perf,100,360)
        with self.assertRaises(ValueError):
            select(log,perf.replace("tid=101","tid=999"),100,240)

    def test_loss_or_recycled_worker(self):
        r = dict(from_frame=6121,to_frame=6360,lost=0,image_sha256="a"*64,
                 workers={"0/101":{}, "11/112":{}})
        verify(r,6121,6360,101,"a"*64)
        for change in (dict(lost=1),dict(from_frame=6151),dict(to_frame=6330),
                       dict(image_sha256="b"*64),dict(workers={"0/101":{}}),
                       dict(workers={"0/101":{},"11/112":{},"11/113":{}})):
            with self.assertRaises(ValueError):
                verify(dict(r,**change),6121,6360,101,"a"*64)

    def test_packet_limits(self):
        log, perf = fixture()
        for a,b in [("captured=2","captured=0"), ("lost=0","lost=1"),
                    ("CpuEnd from=6121","CpuEnd from=6122"),
                    ("CpuEnd from=6331","Dropped from=6331")]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                select(log, perf.replace(a,b), 100, 240)
        # One loss in the first 120 frames. Advance without examining timings.
        first,last,info = select(log, perf.replace("lost=0","lost=1",1), 100, 120)
        self.assertEqual((first,last),(6241,6360))
        self.assertEqual(info["initial_first"],6121)
        self.assertEqual(info["rejected_packets"],[dict(first=6121,last=6150,lost=1)])

    @patch("poco_cpu.resolve", return_value={4096:"logic+0",8192:"copy+0"})
    @patch("poco_cpu.chunks", return_value={})
    def test_profile(self, _chunks, _resolve):
        log, perf = fixture()
        with TemporaryDirectory() as directory:
            prefix = Path(directory)/"sample-"
            image = Path(directory)/"test.so"
            image.write_bytes(b"fixture")
            digest = sha256(b"fixture").hexdigest()
            for tag, text in (("OriNative",log), ("OriPerf",perf), ("OriJobs","")):
                Path(str(prefix)+tag+".log").write_text(text,encoding="utf8")
            result = profile(prefix,100,240,image,digest)
            self.assertEqual(result["samples"],16)
            self.assertEqual(result["workers"]["0/101"]["top_functions"],[("logic",8)])
            self.assertEqual([(g["from_frame"],g["to_frame"],g["samples"])
                              for g in result["halves"]],[(6121,6240,8),(6241,6360,8)])
            for group in result["halves"]:
                self.assertEqual(group["workers"]["0/101"]["top_functions"],[("logic",4)])
            Path(str(prefix)+"OriJobs.log").write_text("LogicStart",encoding="utf8")
            with self.assertRaises(ValueError):
                profile(prefix,100,240,image,digest)


if __name__ == "__main__":
    unittest.main()

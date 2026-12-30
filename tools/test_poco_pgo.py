"""Validate the training inventory independently of an attached phone."""
import unittest
from ori_pgo import coverage, check_write


class PgoTests(unittest.TestCase):
    def test_only_matching_write_and_worker(self):
        active = "12-30 18:02:03.000 10 15 I OriJobs : PlayActive frame=8280 unit=2540\n"
        write = "12-30 18:02:09.000 10 15 I OriNative: PGO write=0 pid=10\n"
        check_write(active + write, 10)
        partial = active.replace("PlayActive", "PlayStart") + write.replace("write=", "snapshot=60 rc=")
        check_write(partial, 10, 60)
        with self.assertRaises(ValueError):
            check_write(partial, 10)
        with self.assertRaises(ValueError):
            check_write(partial, 10, 360)
        for bad in (write, active, active + write * 2, active + write.replace("write=0", "write=1"),
                    active + write.replace("pid=10", "pid=11"), active + write.replace("10 15", "10 16"),
                    active.replace("2540", "2471") + write, active.replace("10 15", "11 15") + write):
            with self.assertRaises(ValueError):
                check_write(bad, 10)

    def test_coverage_and_rejection(self):
        table = {"F_aa": ["unity", 1, 2], "F_bb": ["assembly", 2, 3]}
        header = "Instrumentation level: IR  entry_first = 0\n"
        first = "  ori_wide_F_aa:\n    Hash: 0xdef\n    Counters: 2\n    Block counts: [0, 9]\n"
        second = "  ori_wide_F_bb:\n    Hash: 0xabc\n    Counters: 1\n    Block counts: [0]\n"
        report = first + second + header
        self.assertEqual(coverage(report, table),
                         {"unity": dict(compiled=1, executed=1), "assembly": dict(compiled=1, executed=0)})
        for bad in (first + second, first + header, report + second,
                    report.replace("F_bb", "F_cc"), report.replace("0, 9", "0, 0"),
                    report.replace("Counters: 2", "Counters: 3")):
            with self.assertRaises(ValueError):
                coverage(bad, table)

from datetime import datetime
import unittest

from poco_startup import timeline, thermal_report


def fixture():
    return "\n".join(
        f"01-02 10:{at}.000 123 234 I OriNative: {msg}" for at, msg in [
            ("00:00", "PGO window brightness=0.015"),
            ("00:12", "GuestSurface request=1920x1080"),
            ("00:25", "Live 12 5530 1800000 307 0 0 200"),
            ("00:26", "StartupPresent scene=307 shown=20 shaders=5610 tests=1 done=0"),
            ("02:30", "StartupPresent scene=305 shown=2050 shaders=47221 tests=2010 done=1"),
            ("02:59", "Live 2677 47874 2100000 8 123 0 576"),
            ("03:00", "PgoRest begin frame=2700"),
            ("03:20", "Live 2699 47874 2300000 8 123 1 576"),
        ])


class StartupTests(unittest.TestCase):
    def test_separate_loading_from_later_input(self):
        info = timeline(fixture(), 123, required=True)
        self.assertEqual(info["max_sampled_pss_kib"], 2100000)
        self.assertEqual(info["startup_present"]["tests"], 2010)
        base = datetime(2027, 1, 2, 10).timestamp()+4
        data = [(base+10, [37.1, 37.3], 0), (base+178, [40.1, 40.2], 0),
                (base+185, [40.3, 40.1], 0), (base+192, [41, 41.2], 1)]
        report = thermal_report(info, data, clock_offset=4)
        self.assertEqual(report["window_to_title_s"], 180)
        self.assertEqual(report["initial_max_c"], 37.3)
        self.assertEqual(report["title_max_range_c"], [40.2, 40.3])
        self.assertEqual(report["highest_status"], 0)
        for bad in (data[:1], data[::-1], data[1:], [(base+10, [], 0), *data[1:]]):
            with self.assertRaises(ValueError):
                thermal_report(info, bad, clock_offset=4)

    def test_reject_incompatible_startup(self):
        for old, new in (("1920x1080", "1280x720"), ("307 0 0", "307 0 1"),
                         ("begin frame=2700", "begin frame=1600"),
                         (" 8 123", " 299 123"), ("done=1", "done=0")):
            with self.subTest(old=old), self.assertRaises(ValueError):
                timeline(fixture().replace(old, new), 123, required=True)

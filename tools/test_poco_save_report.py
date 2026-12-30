import unittest
from poco_save_report import compare, session


def opening(pid, gen):
    return (f"12-30 17:50:07.000 {pid} 100 I OriProfile: Ready generation={gen} recovered=0\n"
            f"12-30 17:50:07.001 {pid} 100 I OriNative: Profile start=1 generation={gen}\n")


class SaveReportTests(unittest.TestCase):
    def test_roundtrip_and_failures(self):
        log = opening(90, 11) + "12-30 17:50:08.000 90 100 I OriProfile: Checkpoint generation=12 bytes=14 success=1\n"
        first = session(log, 90)
        second = session(opening(91, 12), 91)
        self.assertEqual(compare(first, second)["matching_generation"], 12)
        for bad in (log.replace("success=1", "success=0"), log.replace("=12 ", "=13 "),
                    log.replace("recovered=0", "recovered=1"), log.replace("90 100", "92 100", 1)):
            with self.assertRaises(ValueError):
                session(bad, 90)
        for other in (session(opening(90, 12), 90), session(opening(91, 11), 91)):
            with self.assertRaises(ValueError):
                compare(first, other)
        with self.assertRaises(ValueError):
            compare(session(opening(90, 12), 90), second)

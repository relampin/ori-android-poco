"""Resource comparisons must reject ambiguous or instrumented runs."""
import unittest
from poco_resources import validate


def record(message, tid=100):
    return f"12-19 01:02:03.123  99  {tid} I OriNative: {message}\n"


class ActivationTests(unittest.TestCase):
    def test_variants(self):
        for code, name in enumerate(("base", "read", "bc7", "both")):
            for timing in (0, 1):
                trial = "resources-" + name + ("-timing" if timing else "")
                line = f"ResourcesOn frame=7200 mode={code} reader={code & 1} lanes={8 if code & 2 else 0} timing={timing}"
                details = validate(record(line), 99, 100, 7200, trial)
                self.assertEqual((details["mode"], details["timing"]), (name, bool(timing)))
                for log in ("", record(line, 200), record(line) * 2, record(line) + record("ResourcesOff frame=7320 level=300")):
                    with self.assertRaises(ValueError):
                        validate(log, 99, 100, 7200, trial)

    def test_reject_partial_or_wrong_launch(self):
        line = "ResourcesOn frame=7200 mode=3 reader=1 lanes=8 timing=0"
        for bad in ("reader=0", "lanes=1", "lanes=9", "frame=7080", "timing=1", "mode=1"):
            log = record(" ".join(bad if w.startswith(bad.split("=")[0]+"=") else w for w in line.split()))
            with self.assertRaises(ValueError):
                validate(log, 99, 100, 7200, "resources-both")
        with self.assertRaises(ValueError):
            validate(record(line) + record("FrameIO frame=7260"), 99, 100, 7200, "resources-both")


if __name__ == "__main__":
    unittest.main()

"""Resource comparisons must reject ambiguous or instrumented runs."""
import unittest
from poco_resources import validate, diagnostic, join_logs, check_spawn_inputs, clean_release
from poco_stream_report import activation


def record(message, tid=100):
    return f"12-19 01:02:03.123  99  {tid} I OriNative: {message}\n"


class ActivationTests(unittest.TestCase):
    def test_clean_pgo_release(self):
        for mode in ("resources-wide", "resources-wide330"):
            self.assertTrue(clean_release("versionName=0.20.56-pgo-use", mode))
            for variant in ("pgo-train", "apa", "unknown"):
                self.assertFalse(clean_release("versionName=0.20.56-"+variant, mode))
        for mode in ("resources-wide-timing", "resources-base", "resources-both"):
            self.assertFalse(clean_release("versionName=0.20.56-pgo-use", mode))
        self.assertFalse(clean_release("versionName=0.20.53", "resources-wide"))
        self.assertTrue(clean_release("versionName=0.20.56", "resources-wide"))

    def test_reject_movement_during_warmup(self):
        initial = record("Live 6886 47899 2573538 299 6626725 4 576")
        changed = record("Live 6934 47899 2588713 299 6626725 5 576")
        stopped = record("Live 7034 47899 2557490 299 6626725 13 576")
        title = record("Live 5029 47874 2625605 8 5255927 0 576")
        check_spawn_inputs(title+initial,99,4)
        for log in (title,initial+changed,initial+changed+stopped*3,stopped*3):
            with self.assertRaises(ValueError):
                check_spawn_inputs(log,99,4)

    def test_reject_allocation_probe_for_fps(self):
        extra = record("VkAlloc sizeKiB=32768").replace("OriNative","OriTextures")
        line = record("ResourcesOn frame=7200 mode=0 reader=0 lanes=0 timing=0")
        with self.assertRaisesRegex(ValueError,"allocation probe"):
            validate(extra+line,99,100,7200,"resources-base")
        self.assertTrue(validate(extra+line.replace("timing=0","timing=1"),99,100,7200,
                                 "resources-base-timing")["timing"])

    def test_staged_updates(self):
        line = record("ResourcesOn frame=7200 mode=0 reader=0 lanes=0 timing=0")
        probe = record("StagedUpdates enabled=1 limit=4096", 201)
        self.assertFalse(validate(line, 99, 100, 7200, "resources-base")["staged_updates"])
        self.assertTrue(validate(probe + line, 99, 100, 7200, "resources-base")["staged_updates"])
        self.assertTrue(validate(probe + line, 99, 100, 7200, "resources-wide")["staged_updates"])
        for bad in (line,probe+line+record("StageEmpty frame=7330"),probe+line+record("StagePC frame=7330")):
            with self.assertRaises(ValueError):
                validate(bad, 99, 100, 7200, "resources-wide")
        for extra in (probe*2, probe.replace("4096", "128")):
            with self.assertRaises(ValueError):
                validate(extra + line, 99, 100, 7200, "resources-base")

    def test_log_rotation(self):
        lines = [record(f"Live {i} 0 0 299 1024 4 200") for i in range(16)]
        first = "".join(lines[:11])
        second = "--------- beginning of main\n" + "".join(lines[6:])
        self.assertEqual(join_logs([first, second]), "".join(lines))
        for broken in ("", "".join(lines[8:]), second.replace("Live 8 ", "Live 9 ")):
            with self.assertRaises(ValueError):
                join_logs([first, broken])

    def test_diagnostic(self):
        settings = dict(reader=1, timing=True, lanes=8, frame=7200)
        cache = record("SceneCache frame=7221 queued=2 bytes=65536 hits=1 served=16384 direct=8192 busy=0")
        frame = record("FrameIO frame=7221 level=299 changed=0 wallUs=234000 reads=1 bytes=24576 readUs=20 presentUs=200 invalid=0")
        texture = record("Texture blocks=1048576 lanes=8 active=6 cpus=f3 us=31000").replace("OriNative", "OriJobs")
        report = diagnostic(cache + frame + texture, 99, 100, settings)
        self.assertEqual(report["cache"]["served"], 16384)
        self.assertEqual(report["selected_frames"][0]["readUs"], 20)
        self.assertEqual(report["large_decodes"][0]["cpu_mask"], 0xf3)
        for bad in (cache + cache, frame + frame, frame.replace("invalid=0", "invalid=1"),
                    texture.replace("active=6", "active=9"), record("ResourcesOff frame=7650 level=300")):
            with self.assertRaises(ValueError):
                diagnostic(bad, 99, 100, settings)
        with self.assertRaises(ValueError):
            diagnostic("", 99, 100, dict(settings, timing=False))

    def test_stream_report_requires_consistent_unit(self):
        log = "".join(record(f"PlayActive frame={f} unit=2471").replace("OriNative", "OriJobs")
                      for f in (7200, 7320, 7440))
        self.assertEqual(activation(log, 99, 100, 7201, 7439, 2471), [7200, 7320, 7440])
        with self.assertRaises(ValueError):
            activation(log, 99, 100, 7201, 7439)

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
        for probe in ("FrameIO", "Stage53", "StageTimer", "StagePC", "StageDrop"):
            with self.assertRaises(ValueError):
                validate(record(line) + record(probe + " frame=7260"), 99, 100, 7200, "resources-both")


if __name__ == "__main__":
    unittest.main()

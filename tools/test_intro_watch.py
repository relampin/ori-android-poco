"""In-memory log fixtures. No device, game files or recorded run required."""
import unittest

from intro_watch import ANCHOR, COROUTINE, compare, observe


def fixture(pid, offset, *, fade=False, anchor=True, complete=True):
    console = f"ProbePID {pid}\n"
    if fade:
        console += "Isolated title fade probe\n"
    if complete:
        console += "Bounded 6054 47874\nSamples 5981 0 0\n"
    assets = f"""12-14 16:19:45.000 {pid} 2 I OriAssets: stat level3
12-14 16:19:45.001 {pid} 2 I OriAssets: open level3.resS
12-14 16:19:45.002 999 2 I OriAssets: open level8
12-14 16:19:45.003 {pid} 2 I OriAssets: open level2
12-14 16:19:46.055 {pid} 2 I OriAssets: open level3
12-14 16:19:46.085 {pid} 2 I OriAssets: open level3
"""
    unwind = f"""12-14 16:19:45.746 {pid} 2 I OriUnwind: frame={offset} {COROUTINE}
12-14 16:19:47.000 999 2 I OriUnwind: frame=1 {ANCHOR}
12-14 16:19:48.000 {pid} 2 I OriUnwind: frame={offset+5} catch=abc site=fff type=NullReferenceException count=1
"""
    if anchor:
        unwind += f"12-14 16:19:51.000 {pid} 2 I OriUnwind: frame={offset+10} {ANCHOR}\n"
    return console, assets, unwind


class IntroWatchTest(unittest.TestCase):
    def test_pair_by_event_not_absolute_frame(self):
        control = observe(*fixture(41, 100), fade=False)
        trial = observe(*fixture(42, 900, fade=True), fade=True)
        pair = compare(control, trial)
        self.assertTrue(pair["same_recorded_requests"])
        self.assertEqual(control["requested_levels"], [2, 3, 3])
        self.assertEqual(control["first_level3_request_minus_coroutine_ms"], 309)
        self.assertEqual(pair["exception_offsets"][COROUTINE], [-10, -10])
        self.assertEqual(pair["exception_offsets"]["catch=abc site=fff type=NullReferenceException count=1"], [-5, -5])
        self.assertIsNone(pair["scene_activation"])
        self.assertIsNone(pair["intro_finished"])

    def test_partial_and_unmatched_data(self):
        control = observe(*fixture(41, 100), fade=False)
        trial = observe(*fixture(42, 900, fade=True, anchor=False, complete=False), fade=True)
        pair = compare(control, trial)
        self.assertIsNone(pair["same_recorded_requests"])
        self.assertEqual(pair["exception_offsets"][COROUTINE], [-10, None])
        self.assertIsNone(trial["samples"])
        self.assertIn(ANCHOR, pair["only_control"])
        console, _, unwind = fixture(41, 100)
        empty = observe(console, "", unwind, fade=False)
        self.assertIsNone(empty["first_level3_request_minus_coroutine_ms"])
        self.assertIsNone(compare(empty, trial)["same_recorded_requests"])

    def test_ambiguous_or_wrong_identity(self):
        console, assets, unwind = fixture(41, 100)
        with self.assertRaises(ValueError):
            observe(console, assets, unwind, fade=True)
        with self.assertRaises(ValueError):
            observe(console+"ProbePID 9\n", assets, unwind, fade=False)
        duplicate = observe(console, assets, unwind+unwind, fade=False)
        self.assertIsNone(duplicate["anchor_frame"])
        self.assertIsNone(duplicate["first_level3_request_minus_coroutine_ms"])

    def test_request_order_and_site_matter(self):
        control = observe(*fixture(41, 100), fade=False)
        console, assets, unwind = fixture(42, 100, fade=True)
        trial = observe(console, assets.replace("open level2", "open level4"),
                        unwind.replace("site=fff", "site=eee"), fade=True)
        pair = compare(control, trial)
        self.assertFalse(pair["same_recorded_requests"])
        self.assertEqual(len(pair["only_control"]), 1)
        self.assertEqual(len(pair["only_fade"]), 1)


if __name__ == "__main__":
    unittest.main()

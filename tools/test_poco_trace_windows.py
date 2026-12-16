"""Known timeline segments, not evidence from a phone."""
import unittest
from poco_trace_windows import decompose


class TestTraceWindows(unittest.TestCase):
    def test_matches_and_clips(self):
        ms=10**6
        pairs=[(0,15*ms),(15*ms,235*ms),(235*ms,246*ms)]
        states=[(9*ms,26*ms,"Running"),(26*ms,32*ms,"R"),
                (32*ms,122*ms,"Running"),(122*ms,245*ms,"D")]
        got=decompose(pairs,states,10*ms)
        self.assertEqual(len(got),2)
        self.assertEqual(got[0],dict(end_ns=235*ms,wall_ms=220.0,
                                      states_ms={"Running":91.0,"R":6.0,"D":123.0}))
        self.assertEqual(got[1]["states_ms"],{"Running":15.0})

    def test_incomplete_data(self):
        for start in (9,11):
            with self.assertRaises(ValueError):
                decompose([(0,20)],[(0,10,"R"),(start,20,"Running")],0)
        with self.assertRaises(ValueError):decompose([(0,20)],[],0)

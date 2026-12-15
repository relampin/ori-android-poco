"""Reject missing, out-of-order or cross-process presentation statistics."""
import unittest
from poco_present import analyze


def line(frame, pid=41):
    return (f"12-15 10:20:22.993 {pid} 75 I OriTextures: PresentProbe id={frame} "
            "size=1280x720 calls=120 recreate=119 suboptimal=119 outdated=0 other=0 "
            "acquireRetry=0 acquireSuboptimal=120 flushUs=60000 syncUs=1800000 "
            "acquireUs=3000 latencyUs=1200 recreateUs=1776000 "
            f"queueTotal={8*frame} presentsTotal={frame} drawsTotal={500*frame} passesTotal={66*frame}\n")


class TestPresent(unittest.TestCase):
    def test_good(self):
        rows=analyze(line(120)+line(240,99)+line(240),41)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["per_present"],dict(queue=8,draws=500,passes=66))
        self.assertEqual(rows[0]["sync_ms"],15)
        self.assertEqual(rows[0]["recreate_ms"],14.8)

    def test_incomplete(self):
        for last in (line(240,99),line(360),line(240).replace("1280","800"),
                     line(240).replace("presentsTotal=240","presentsTotal=120"),
                     line(240).replace("calls=120","calls=12")):
            with self.assertRaises(ValueError):
                analyze(line(120)+last,41)


if __name__=="__main__":
    unittest.main()

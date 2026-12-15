"""Verify A/B/A boundaries and failure cases for the opening."""
import unittest
from poco_swap_trial import phases


def fixture():
    rows=["SwapTrial frame=1 reuse=0","SwapTrial frame=601 reuse=1","SwapTrial frame=1321 reuse=0"]
    for frame in range(120,1801,120):
        value=10000 if 720<frame<=1320 else 30000
        rows.append(f"PresentTiming frame={frame} samples=120 presentUs={value} "
                    "presentCpuUs=1000 outsideUs=20000 outsideCpuUs=18000 inspect=0")
    return "\n".join(rows)


class TestSwap(unittest.TestCase):
    def test_boundaries(self):
        # Startup lacks a preceding frame, so the first block has 119 samples.
        r=phases(fixture().replace("samples=120","samples=119",1))
        self.assertEqual([x["frames"] for x in r.values()],[360,600,360])
        self.assertEqual([x["present"] for x in r.values()],[30,10,30])
        self.assertEqual(r["B"]["internal_fps"],33.333)

    def test_invalid(self):
        for data in (fixture().replace("601 reuse=1","601 reuse=0"),fixture()+"\nPresentProbe id=4",
                     fixture().replace("samples=120","samples=60"),fixture().split("PresentTiming frame=1800")[0]):
            with self.assertRaises(ValueError):
                phases(data)


if __name__=="__main__":
    unittest.main()

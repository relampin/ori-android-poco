"""Scope the buffer sample to the current process and a single layer."""
import unittest
from poco_buffers import snapshot

header = "422\n12-15 10:15:01.234 422 452 I OriNative: Live 8300 47899 200 299 600 4 568\n"
layer = ("+ name:abc123 SurfaceView[com.poiopro.orinative/com.poiopro.orinative.MainActivity]"
         "#1(BLAST Consumer)1, id:123456789, size:3657.00KiB, w/h:1280x720, usage: 0xb00\n")


class TestBuffers(unittest.TestCase):
    def test_only_application(self):
        raw = header + layer*2 + layer.replace("com.poiopro.orinative","other.app")
        row = snapshot(raw,422)
        self.assertEqual(row["layer"],"abc123")
        self.assertEqual(row["buffers"],[("123456789","3657.00KiB","1280x720")])

    def test_missing_or_mixed(self):
        for raw in (header,header+layer+layer.replace("abc123","abcdef"),
                    header.replace("422 452","123 452")+layer,"123\n"+header+layer):
            with self.assertRaises(ValueError):
                snapshot(raw,422)


if __name__ == "__main__":
    unittest.main()

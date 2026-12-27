"""Synthetic clocks and samples for the counterbalanced diagnostic."""
import unittest
from unittest.mock import patch, Mock
from tempfile import TemporaryDirectory
from pathlib import Path
from poco_batch import analyze, ORDER
from test_poco_stages import STAGE, TIMER, native
from start_update_trial import capture_start


def fixture():
    lines = [native("GuestSurface request=1280x720"), native("StagedUpdates enabled=1 limit=4096"),
             native("PlayStart frame=7200 unit=2550","OriJobs"),
             native("ResourcesOn frame=7200 mode=0 reader=0 lanes=0 timing=1"),native(TIMER)]
    for index, unit in enumerate(ORDER):
        for frame in range(7201+index*120,7321+index*120):
            lines.append(native(f"StagePC frame={frame} index=0 total=1 data=0/abc,"))
            if frame%100==0:
                lines.append(native(f"Surface 0 nonblack=51 frame={frame}"))
            if frame%60==0:
                lines.append(native(f"Live {frame} 200 300 299 456 4 576"))
            if frame%120==0:
                lines.append(native(f"BatchEnd frame={frame} index={index} unit={unit}","OriJobs"))
                if index==6:
                    lines.append(native(f"BatchComplete frame={frame}","OriJobs"))
                else:
                    lines.append(native(f"PlayActive frame={frame} unit=2550","OriJobs"))
            us = {2471:44000,2540:39000,2541:36000}[unit]
            lines.append(native(STAGE.replace("7321",str(frame)).replace("234000","63000")
                               .replace("main=10000","main="+str(us)).replace("155000","14000")
                               .replace("200000","600")))
    lines.append(native("ResourcesOff frame=8041 level=299"))
    return "".join(lines)


class Crossover(unittest.TestCase):
    @patch("poco_batch.resolve", return_value={0xabc:"example+0x4"})
    def test_memory_pool(self, unused):
        log = fixture()
        for size in (8,16):
            marker = native(f"Pool chunkMiB={size}","OriTextures")
            self.assertEqual(analyze(marker+log,99,None,pool_mib=size)["pool_mib"],size)
            for wrong in ("", marker+marker, native(f"Pool chunkMiB={24-size}","OriTextures")):
                with self.assertRaisesRegex(ValueError,"memory pool"):
                    analyze(wrong+log,99,None,pool_mib=size)

    @patch("start_update_trial.time.sleep")
    def test_capture_across_rotation(self, unused):
        lines = [native(f"Live {i} 0 0 299 456 4 576") for i in range(12)]
        end = native("BatchComplete frame=8040","OriJobs")+native("ResourcesOff frame=8041 level=299")
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"run.log"
            phone = Mock(side_effect=["99","".join(lines[:9]),"99","".join(lines[4:])+end])
            capture_start(phone,99,"logic-compare",path)
            self.assertEqual(path.read_text(encoding="utf8"),"".join(lines)+end)
            with self.assertRaises(ValueError):
                capture_start(phone,99,"logic-compare",path)
            phone = Mock(side_effect=["99","".join(lines[:9]),"100"])
            with self.assertRaises(ValueError):
                capture_start(phone,99,"logic-compare",Path(tmp)/"changed.log")

    @patch("poco_batch.resolve", return_value={0xabc:"example+0x4"})
    def test_balanced(self, unused):
        log = fixture()
        result = analyze(log,99,None)
        self.assertEqual([w["unit"] for w in result["windows"]], list(ORDER[1:]))
        self.assertEqual(result["by_unit"][2540]["main_mean_us"],39000)
        for row in result["by_unit"].values():
            self.assertEqual(row["frame_groups"]["common"]["frames"],240)
            self.assertEqual(row["frame_groups"]["common"]["main_functions"],[("example",240)])
        for old,new in (("index=4 unit=2541","index=4 unit=2540"),("level=299","level=22"),
                        ("Live 7440 200 300 299 456 4","Live 7440 200 300 299 456 7"),
                        ("StagePC frame=7522","Lost frame=7522"),("Stage53 frame=8001","Lost frame=8001"),
                        ("nonblack=51 frame=7700","nonblack=0 frame=7700"),
                        ("BatchComplete","Missing"),("1280x720","1920x1080")):
            with self.subTest(old=old),self.assertRaises(ValueError):
                analyze(log.replace(old,new),99,None)

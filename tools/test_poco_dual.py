import unittest
from poco_dual import analyze,with_display
from test_poco_frames import batch


def fixture(enabled=True):
    p="12-15 14:22:45.009 100  101 I Ori"
    j=p+"Jobs : "
    jobs=j+"DualStart frame=7440 owner=112\n"
    times=""
    for index,mode in enumerate((1,2,2,1),1):
        f=7440+120*index
        sent=120 if enabled and mode==2 else 0
        for slot,ticks in ((0,66000000),(11,36000000)):
            possible=120 if slot and enabled else 0
            jobs+=j+f"DualCost frame={f} id={slot} ticks={ticks} tail=12000 switches=120 waits=120 locks=0 conditions=0 yields=0 signals=120 draws={90000 if slot else 0} eligible={possible} copies=30 bytes=30000 max=1000\n"
        jobs+=j+f"DualBatch frame={f} mode={mode} sent={sent} shared={sent} ns={sent*5000} drawNs={sent*9000}\n"
        times+=p+f"Textures: PresentTiming frame={f} samples=120 presentUs=120 presentCpuUs=100 outsideUs=86000 outsideCpuUs=85000 inspect=0\n"
    return jobs+j+"DualEnd frame=7920\n",times


class TestDual(unittest.TestCase):
    def test_timing(self):
        r=analyze(*fixture(),100)
        self.assertTrue(r["overlap_in_both_windows"])
        self.assertEqual(r["trial"]["overlap_us_frame"],5.0)
        self.assertEqual(r["reference"]["0"]["cpu_ms_frame"],55)
        self.assertEqual(r["trial"]["11"]["cpu_ms_frame"],30)
        self.assertEqual(r["trial"]["11"]["max"],1000)
        self.assertEqual(r["reference"]["shared"],0)

    def test_no_opportunity(self):
        r=analyze(*fixture(False),100)
        self.assertEqual(r["trial"]["sent"],0)
        self.assertFalse(r["overlap_in_both_windows"])

    def test_match_surface(self):
        r=analyze(*fixture(),100)
        timestamps=[dict(batch(7440,7920,pid=100,keys=4),tid=101)]
        head="12-15 14:22:45.009 100  101 I OriNative: "
        native=head+"CopyTrial frame=7301 rcpc=1\n"
        native+="".join(head+f"Live {f} 1 1 299 5 4 576\n" for f in range(7450,7920,40))
        report=with_display(r,native,timestamps)
        self.assertEqual(report["display"]["trial"]["fps"],10)
        self.assertEqual(report["display"]["trial"]["first"],7570)
        for payload in (native.replace("rcpc=1","rcpc=0"),native.replace(" 4 576"," 5 576",1),
                        native.replace(" 299 "," 298 ",1),native.replace("7301","7570"),
                        native.replace(" 5 4 "," 6 4 ",1),native+head+"CopyTrial exit frame=7840\n"):
            with self.assertRaises(ValueError):with_display(r,payload,timestamps)
        with self.assertRaises(ValueError):with_display(r,native,[dict(timestamps[0],tid=103)])

    def test_reject_invalid(self):
        a,b=fixture()
        for old,new in (("DualEnd","DualCancel"),("mode=2","mode=1"),("101 I","102 I"),("100  ","102  "),
                        ("shared=120","shared=121"),("sent=0","sent=1"),("id=11","id=0"),("ticks=66","ticks=96"),
                        ("tail=12000","tail=99999999"),("waits=120","waits=119"),("eligible=120","eligible=0")):
            with self.subTest(old=old),self.assertRaises(ValueError):
                analyze(a.replace(old,new,-1 if old=="eligible=120" else 1),b,100)
        for t in (b+b,b.replace("inspect=0","inspect=1"),b.replace("101 I","102 I"),""):
            with self.assertRaises(ValueError):analyze(a,t,100)


if __name__=="__main__":unittest.main()

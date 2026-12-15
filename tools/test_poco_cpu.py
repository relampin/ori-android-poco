"""Only contiguous completed samples from the chosen run belong to a CPU window."""
import unittest
from poco_cpu import parse,worker_functions

def raw(*events):
    lines = ["CpuTimer tid=77 enabled=1 error=0", *events]
    return "\n".join("12-15 09:05:00.000 123 77 I OriPerf: "+s for s in lines)


class SampleLog(unittest.TestCase):
    def test_windows(self):
        log=raw("CpuPc seq=1 from=0 to=30 pc=1,",
                "CpuEnd from=0 to=30 captured=1 lost=0",
                "CpuPc seq=2 from=31 to=60 pc=0,abcdef,",
                "CpuPc seq=3 from=31 to=60 pc=fffffff0,",
                "CpuEnd from=31 to=60 captured=3 lost=2",
                "CpuPc seq=4 from=61 to=90 pc=5,",
                "CpuEnd from=61 to=90 captured=1 lost=0")
        self.assertEqual(parse(log,123,1,91),([0,0xabcdef,0xfffffff0,5],[(31,60),(61,90)],2))
        with self.assertRaises(ValueError):parse(log,44,1,91)
        with self.assertRaises(ValueError):parse(log,123,32,89)

    def test_sample_identity(self):
        log=raw("CpuOwners seq=4 from=61 to=90 ids=100000000,20000000b,30000000b,100000000,",
                "CpuPc seq=4 from=61 to=90 pc=1000,1000,0,1004,",
                "CpuEnd from=61 to=90 captured=4 lost=0")
        owners=[]
        samples,_,_=parse(log,123,61,90,owners=owners)
        self.assertEqual(owners,["0/1","11/2","11/3","0/1"])
        result=worker_functions(samples,owners,{4096:"run+0",4100:"run+4"})
        self.assertEqual(result["0/1"],dict(samples=2,top_functions=[("run",2)],
                                               top_locations=[("run+0",1),("run+4",1)]))
        self.assertEqual(result["11/3"]["top_functions"],[("external",1)])
        self.assertEqual(result["11/2"]["samples"],1)
        for a,b in (("100000000,",""),("100000000,","0,"),("CpuOwners seq=4","CpuOwners seq=5"),
                    ("20000000b","200000029"),("CpuOwners","Unknown"),("20000000b","20000000g"),
                    ("77 I OriPerf: CpuPc","78 I OriPerf: CpuPc")):
            with self.subTest(a=a,b=b),self.assertRaises(ValueError):
                parse(log.replace(a,b),123,61,90,owners=[])
        with self.assertRaises(ValueError):
            parse(log+"\n"+log.splitlines()[1],123,61,90,owners=[])

    def test_incomplete(self):
        base=raw("CpuPc seq=3 from=61 to=90 pc=1000,1004,",
                 "CpuEnd from=61 to=90 captured=2 lost=0")
        for log in [base.replace("enabled=1","enabled=0"),base.replace("captured=2","captured=3"),
                    base+base,base.rsplit("\n",1)[0],
                    base.replace("1004,","not-an-address,")]:
            with self.assertRaises(ValueError):parse(log,123,1,91)


if __name__ == "__main__":
    unittest.main()

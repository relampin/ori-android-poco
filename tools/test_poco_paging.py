import unittest
from poco_paging import interval, probe, sample


class TestPaging(unittest.TestCase):
    def test_separate_process_and_system(self):
        raw=("42 (task ) test) S 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20\n"
             "100.37\n4096\nVmRSS: 100 kB\nVmSwap: 18 kB\nMemAvailable: 49 kB\n"
             "pswpin 15\npswpout 52\npgmajfault 200")
        a=sample(raw,42)
        self.assertEqual((a["start"],a["app_major"]),(19,9))
        b=dict(a,uptime=103.37,pswpin=271,pswpout=564,app_major=12,pgmajfault=400)
        self.assertEqual(interval(a,b),dict(seconds=3,device_swap_in_mib=1,
            device_swap_out_mib=2,device_major_faults=200,app_major_faults=3))
        for k,v in (("pid",23),("start",0),("page_bytes",16384),("pswpin",10),("uptime",1)):
            with self.assertRaises(ValueError):
                interval(a,dict(b,**{k:v}))
        for bad in (raw.replace("pswpout","pswpin"),raw.replace("VmRSS","RSS"),
                    raw.replace("4096","9"),raw.replace("42 (","41 (")):
            with self.assertRaises(ValueError):
                sample(bad,42)
        with self.assertRaises(ValueError):
            probe(-1)

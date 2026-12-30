import copy
import unittest
from poco_pgo_bench import ORDER, activation, analyze, boundaries


def fixtures():
    ticks = [-1000000]
    edges = [0]
    for i,trained in enumerate(ORDER[1:],1):
        delta = 50000000 if trained else 62500000
        ticks.extend(edges[-1]+delta//2+j*delta for j in range(120))
        edges.append(edges[-1]+120*delta)
    offset=1000000000
    edges=[t+offset for t in edges]
    ticks=[t+offset for t in ticks]+[edges[-1]+1000000]
    events=[]
    for i in range(0,len(ticks),60):
        frame=7200+120+i
        head=f"12.45 10 20 I OriNative: Live {frame} 12 23 299 33 4 576\n"
        body="\n".join(f"0 {n} 0" for n in ticks[i:i+120])
        events.append(dict(pid=10,tid=20,layer="abc SurfaceView[game]",
                           data=head+"Times\n"+body+"\nTask\ntemperature: 395"))
    buffers=[dict(layer="abc",buffers=[["1","size","1280x720"]])]*2
    return events,edges,buffers


class PairTests(unittest.TestCase):
    def test_checked_timestamps(self):
        events,edges,buffers=fixtures()
        for n in (5,9):
            result=analyze(events,edges[:n],buffers,720,10,20,7200)
            self.assertEqual(result["pgo"]["fps"],20)
            self.assertEqual(result["control"]["fps"],16)
            self.assertEqual(result["percent"],25)
            self.assertEqual(result["pgo"]["intervals"],111*(n-1)//2)
        for n in (0,4,6,8):
            with self.assertRaises(ValueError):
                analyze(events,edges[:n],buffers,720,10,20,7200)
        for old,new in ((" 4 576"," 5 576"),(" 299 "," 298 ")):
            bad=copy.deepcopy(events)
            bad[4]["data"]=bad[4]["data"].replace(old,new)
            with self.assertRaises(ValueError):
                analyze(bad,edges,buffers,720,10,20,7200)
        with self.assertRaises(ValueError):
            analyze(events,edges,buffers,1080,10,20,7200)
        with self.assertRaises(ValueError):
            analyze(events[:3]+events[6:],edges,buffers,720,10,20,7200)

    def test_boundary_order(self):
        log=""
        for i,trained in enumerate(ORDER):
            frame=7320+120*i
            log+=f"{i+1}.780 10 20 I OriJobs : PlayActive frame={frame} unit=2540\n"
            log+=f"{i+1}.781 10 20 I OriJobs : PgoWindow frame={frame} index={i} trained={trained}\n"
        self.assertEqual(len(boundaries(log,10,20,7200)),9)
        for change in ("index=2", "trained=1"):
            with self.assertRaises(ValueError):
                boundaries(log.replace("index=1 trained=0",change),10,20,7200)
        with self.assertRaises(ValueError):
            boundaries(log,10,22,7200)

    def test_activation(self):
        def msg(tag,text):
            return f"12-30 19:07:50.125 10 20 I {tag}: {text}\n"
        log=(msg("OriNative","GuestSurface request=1920x1080")
             +msg("OriNative","CopyTrial supported=1 run=2")
             +msg("OriNative","CopyTrial frame=6901 rcpc=1")
             +msg("OriNative","StagedUpdates enabled=1 limit=4096")
             +msg("OriTextures","Pool chunkMiB=8")
             +msg("OriJobs","PlayStart frame=7200 unit=2540")
             +msg("OriNative","ResourcesOn frame=7200 mode=0 reader=0 lanes=0 timing=0"))
        self.assertEqual(activation(log,10,1080),(20,7200))
        for wrong in (log.replace("1920x1080","1280x720"),log.replace("chunkMiB=8","chunkMiB=16"),
                      log.replace("rcpc=1","rcpc=0"),log.replace("6901","7201"),
                      log.replace("CopyTrial frame","Other frame"),
                      log+msg("OriNative","CopyTrial exit"),
                      log.replace("20 I OriNative: CopyTrial frame","21 I OriNative: CopyTrial frame"),
                      log+msg("OriPerf","Probe"), log.replace("unit=2540","unit=2471")):
            with self.assertRaises(ValueError):
                activation(wrong,10,1080)

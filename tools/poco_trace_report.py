"""Summarize an offline Perfetto trace, restricting process information to the game."""
import argparse
import csv
from io import StringIO
import json
from pathlib import Path
import subprocess


def report(exe,trace,pid,tid):
    def query(sql):
        proc=subprocess.run([exe,"-Q",sql,trace],capture_output=True,encoding="utf8",errors="replace")
        if proc.returncode:raise RuntimeError(proc.stderr[-500:])
        return list(csv.DictReader(StringIO(proc.stdout)))
    if not query(f"""SELECT 1 FROM thread t JOIN process p USING (upid)
                 WHERE p.pid={pid} AND p.name='com.poiopro.orinative' AND t.tid={tid}"""):
        raise ValueError("Trace does not contain the requested game thread")
    sched=f"""FROM sched s JOIN thread t USING(utid) JOIN process p USING(upid)
              WHERE p.pid={pid} AND s.dur>0"""
    return dict(pid=pid,tid=tid,
        duration=query("SELECT round((end_ts-start_ts)/1e9,3) AS seconds FROM trace_bounds"),
        losses=query("SELECT name,value FROM stats WHERE severity='data_loss' AND value>0"),
        cpu=query(f"""SELECT t.name,t.tid,round(sum(s.dur)/1e6,2) AS ms {sched}
                      GROUP BY t.utid ORDER BY ms DESC LIMIT 15"""),
        cores=query(f"""SELECT s.cpu,round(sum(s.dur)/1e6,2) AS ms {sched}
                        AND t.tid={tid} GROUP BY s.cpu ORDER BY s.cpu"""),
        states=query(f"""SELECT s.state,round(sum(s.dur)/1e6,2) AS ms,count(*) AS periods
                         FROM thread_state s JOIN thread t USING(utid)
                         JOIN process p USING(upid)
                         WHERE p.pid={pid} AND t.tid={tid} AND s.dur>0 GROUP BY s.state ORDER BY ms DESC"""),
        # Classify completed sleeps by the thread that made Unity runnable.
        # The preceding sleep interval is not a measurement of service CPU time.
        wakeups=query(f"""WITH track as (
                          SELECT s.state, s.dur, lead(s.state) OVER frame AS successor,
                                 lead(s.waker_utid) OVER frame AS wake
                          FROM thread_state s JOIN thread t USING(utid) JOIN process p USING(upid)
                          WHERE p.pid={pid} AND t.tid={tid} WINDOW frame AS (PARTITION BY t.utid ORDER BY s.ts)
                         )
                         SELECT track.state,CASE WHEN pr.name LIKE '/vendor/bin/hw/%' OR pr.name LIKE '/system/bin/%' THEN pr.name
                                 WHEN pr.pid={pid} THEN w.name ELSE 'other' END as source,count(*) AS periods,
                                 round(sum(track.dur)/1e6,3) AS total_ms,round(max(track.dur)/1e6,3) AS longest_ms
                         FROM track LEFT JOIN thread w ON w.utid=track.wake
                          LEFT JOIN process pr ON w.upid=pr.upid
                         WHERE track.state IN ('S','D') AND track.successor='R' AND track.dur>0
                         GROUP BY 1,2 ORDER BY total_ms DESC LIMIT 12"""),
        memory=query(f"""SELECT t.name,round(avg(c.value)/1048576,2) AS mean_mib,
                         round(max(c.value)/1048576,2) AS max_mib
                         FROM counter c JOIN process_counter_track t ON t.id=c.track_id
                         JOIN process p USING(upid) WHERE p.pid={pid}
                         AND t.name IN ('GPU Memory','mem.rss','mem.rss.anon','mem.rss.file','mem.swap')
                         GROUP BY t.name"""),
        clocks=query("""WITH freq AS (
            SELECT t.name,c.track_id,c.value,coalesce(lead(c.ts) OVER
              (PARTITION BY c.track_id ORDER BY c.ts),(SELECT end_ts FROM trace_bounds))-c.ts AS ns
            FROM counter c JOIN counter_track t ON t.id=c.track_id
            WHERE t.name IN ('cpufreq','gpufreq','batt.power_mw','batt.current_ua','batt.voltage_uv'))
            SELECT f.name,t.cpu,min(f.value) AS min,round(sum(f.value*f.ns)/sum(f.ns),2) AS weighted_mean,
                max(f.value) AS max FROM freq f LEFT JOIN cpu_counter_track t ON t.id=f.track_id
            WHERE f.ns>0 GROUP BY f.track_id ORDER BY f.name,t.cpu"""))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace",type=Path)
    p.add_argument("pid",type=int)
    p.add_argument("tid",type=int)
    p.add_argument("--processor",type=Path,default=Path(".local/ori-profile-tools/trace_processor_shell.exe"))
    a=p.parse_args()
    r=report(a.processor,a.trace,a.pid,a.tid)
    a.trace.with_suffix(".json").write_text(json.dumps(r,indent=2),encoding="utf8")
    print(r["duration"],r["losses"],r["states"])
    print(r["cpu"][:4],r["cores"])
    print(r["memory"])
    print([c for c in r["clocks"] if c["name"]!="cpufreq"])

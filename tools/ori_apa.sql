-- Run in APA or Perfetto. Count only time between consecutive switch
-- markers on the same executor. Ignore the incomplete head and tail.
-- Wall time includes blocking. CPU time intersects actual scheduler slots.
WITH marks AS (
  SELECT t.utid, t.tid, p.pid, s.name, s.ts,
         lead(s.ts) OVER (PARTITION BY t.utid ORDER BY s.ts,s.id) AS stop
  FROM slice s
  JOIN thread_track tt ON s.track_id=tt.id
  JOIN thread t ON t.utid=tt.utid
  JOIN process p ON t.upid=p.upid
  WHERE p.name='com.poiopro.orinative' AND s.name GLOB 'Ori/switch/*'
), spans AS (
  SELECT * FROM marks WHERE stop>ts
), running AS (
  SELECT m.utid,m.ts,sum(min(m.stop,r.ts+r.dur)-max(m.ts,r.ts)) AS cpu
  FROM spans m JOIN sched r ON r.utid=m.utid AND r.dur>0
    AND r.ts<m.stop AND r.ts+r.dur>m.ts
  GROUP BY m.utid,m.ts
)
SELECT m.pid,m.tid,m.name,count(*) AS intervals,
       round(sum(m.stop-m.ts)/1e6,3) AS wall_ms,
       round(sum(r.cpu)/1e6,3) AS cpu_ms,
       round(max(m.stop-m.ts)/1e6,3) AS longest_wall_ms
FROM spans m LEFT JOIN running r ON m.utid=r.utid AND m.ts=r.ts
GROUP BY m.utid,m.pid,m.tid,m.name ORDER BY wall_ms DESC;

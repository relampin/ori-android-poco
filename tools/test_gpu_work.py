"""Offline checks of Android GPU work deltas and UID filtering."""
from poco_gpu_work import reading, summary

def snapshot(sec, active=10, errors="", uid=10330, pid=20342):
    return reading(f"""20342
{sec}.02 888.11
0 2033 200 100
{errors}0 10330 {active} 345
{sec}.06 888.22
12-14 17:57:34.799 20342 31510 I OriNative: Live 5565 47874 2572258 8 5255927 0 576
""",pid,uid)
start = snapshot(11)
assert start["frame"]==5565 and start["level"]==8 and start["uptime_ms"]==11040
assert snapshot(12,uid=203) is None
assert snapshot(12,pid=20345) is None
assert summary([start,snapshot(51,12_000_000_010)])["gpu_active_percent"]==30.0
assert summary([start,snapshot(51)])["gpu_active_percent"]==0.0
for rows in ([start], [start,snapshot(13)], [start,snapshot(51,9)],
             [start,snapshot(51,999_000_000_000)], [start,snapshot(51,10,"[errors:2]")],
             [start,snapshot(30,0),snapshot(52,2000)]):
    try:summary(rows)
    except ValueError:pass
    else:raise AssertionError(rows)
print("GPU work passed UID/PID filtering, timing, idle, counter reset, driver errors and short samples")

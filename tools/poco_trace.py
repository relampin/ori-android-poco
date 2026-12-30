"""Short diagnostic traces on a foreground test process. Never change device settings."""
import argparse
from pathlib import Path
import subprocess

CONFIG="""
buffers { size_kb: 65536 fill_policy: RING_BUFFER }
duration_ms: %d
data_sources { config { name: "linux.ftrace" ftrace_config {
  ftrace_events: "sched/sched_switch"
  ftrace_events: "sched/sched_waking"
  ftrace_events: "power/cpu_frequency"
  ftrace_events: "power/gpu_frequency"
  ftrace_events: "power/cpu_idle"
  ftrace_events: "gpu_mem/gpu_mem_total"
  compact_sched { enabled: true }
} } }
data_sources { config { name: "linux.process_stats" process_stats_config {
  scan_all_processes_on_start: true
  proc_stats_poll_ms: 1000
} } }
data_sources { config { name: "linux.sys_stats" sys_stats_config {
  cpufreq_period_ms: 100
} } }
data_sources { config { name: "android.power" android_power_config {
  battery_poll_ms: 1000
  battery_counters: BATTERY_COUNTER_CHARGE
  battery_counters: BATTERY_COUNTER_CURRENT
  battery_counters: BATTERY_COUNTER_VOLTAGE
} } }
data_sources { config { name: "android.gpu.memory" } }
data_sources { config { name: "android.surfaceflinger.frametimeline" } }
"""


def capture(serial,pid,path,seconds,*,apa=False):
    config=CONFIG
    if apa:
        config=config.replace("ftrace_config {",'ftrace_config {\n  atrace_apps: "com.poiopro.orinative"\n  atrace_categories: "gfx"')
    if not 1<=seconds<=60:raise ValueError("Use a 1 to 60 second diagnostic")
    adb=[Path(__file__).resolve().parents[1]/".local/platform-tools/adb.exe","-s",serial]
    def check():
        state=subprocess.check_output([*adb,"shell",
            "pidof com.poiopro.orinative;dumpsys window|grep mCurrentFocus"],text=True,timeout=12)
        if not state.startswith(str(pid)+"\n") or "com.poiopro.orinative/" not in state:
            raise RuntimeError("Test app is not in foreground")
    check()
    with path.open("xb") as f:
        subprocess.run([*adb,"shell","-T","perfetto","--txt","-c","-","-o","-"],
                       input=(config%(seconds*1000)).encode(),stdout=f,check=True,timeout=seconds+30)
    check()
    # Some Windows adb versions expand every LF on the shell stream.
    data=path.read_bytes()
    if data.startswith(b"\r\n") and data.count(b"\r\n")==data.count(b"\n"):
        data=data.replace(b"\r\n",b"\n")
        path.write_bytes(data)
    if not data.startswith(b"\n"):raise ValueError("Expected Perfetto protocol buffer")
    print(path,path.stat().st_size)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path",type=Path)
    p.add_argument("pid",type=int)
    p.add_argument("--serial",required=True)
    p.add_argument("--seconds",type=int,default=24)
    p.add_argument("--apa",action="store_true",help="Include app markers for Android Performance Analyzer")
    a=p.parse_args()
    capture(a.serial,a.pid,a.path,a.seconds,apa=a.apa)

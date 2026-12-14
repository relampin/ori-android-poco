"""Verify the distinction between a query, an open request and a positive read."""
from scene_reads import summarize

slots = ["level296", "level288", "sharedassets76.assets.resS"]
events = "stat level296\nopen level296\nRead frame=300 slot=0 bytes=1024\nopen level288"
trace = ("SkipTrace frame=299 catch=1624c5fe0 index=0 depth=2 fn=162000000 pc=16200000f\n"
         "SkipTrace frame=299 catch=1624c5fe0 index=1 depth=2 fn=1624c5fe0 pc=1624c6164")
out = summarize(events, trace, slots, slots[2:])
assert out["read_count"] == 1 and out["levels_read"] == [296]
assert out["first_reads"] == {"level296": {"frame": 300, "bytes": 1024}}
assert out["mesh_streams_not_seen"] == slots[2:]
assert out["traces"][0]["complete"]
assert not summarize(events, trace.splitlines()[1], slots, [])["traces"][0]["complete"]
assert not summarize(events, trace.replace("depth=2", "depth=3"), slots, [])["traces"][0]["complete"]
assert summarize(events + "\nRead frame=301 slot=2 bytes=10", trace, slots, slots[2:])["mesh_reads"] == 1
assert summarize(events, "", slots, [])["traces"] == []
for bad in ("Read frame=0 slot=4 bytes=2", "Read frame=1 slot=0 bytes=0",
            "Read frame=3 slot=0 bytes=1\nRead frame=4 slot=0 bytes=2"):
    try:
        summarize(bad, "", slots, [])
    except ValueError:
        continue
    raise AssertionError("invalid counters accepted")
print("First reads, missing counters, invalid slots and incomplete guest traces passed")

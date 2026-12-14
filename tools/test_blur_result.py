"""Reject mismatched exits, missing measurements and relays sent to a different shader."""
from blur_result import verify_end,check_relay,BLUR
def rejected(function,*args):
    try:function(*args)
    except ValueError:return
    raise AssertionError("Invalid experiment accepted")
console="ProbePID 13561\nBounded 6059 47874\nSamples 5990 2 1\n"
record=dict(pid="13561",last_frame=6059,shaders=47874,images=5990,lit=2,varied=1,confirmed_end=True)
verify_end(console,record)
for change in (dict(pid="42"),dict(confirmed_end=False),dict(images=5991),dict(varied=2)):
    rejected(verify_end,console,{**record,**change})
rejected(verify_end,console+console,record)
draw=dict(experiment=dict(slot=0,submitted=1),full=dict(relay=dict(total=921600,lit=450)))
assert check_relay(4200,BLUR,draw)==450
assert check_relay(6000,BLUR,{}) is None
rejected(check_relay,4200,BLUR,{})
rejected(check_relay,6000,BLUR,draw)
rejected(check_relay,5500,BLUR,dict(experiment=draw["experiment"]))
rejected(check_relay,4200,BLUR,{**draw,"experiment":dict(slot=1,submitted=1)})
print("USB and Android must match. Missing, unexpected and misdirected relays rejected.")

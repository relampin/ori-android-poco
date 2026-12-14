"""The local trace must survive a cut USB session and retain only this test's graphics rows."""
from pathlib import Path
from tempfile import TemporaryDirectory
import io
import poco_progress as p

with TemporaryDirectory() as root:
    root=Path(root)
    assert hasattr(p,"read_probe_stream"),"No live output for a surface test that stops early"
    path=root/"surface.log"
    def actual_rows():
        yield "ProbePID 407\n"
        assert path.read_text()=="ProbePID 407\n"
        yield "Progress 4200 47874 4123 0 0\n"
        assert "Progress 4200" in path.read_text()
        yield "Progress 4450 47874 4370 0 0\n"
    seen=[]
    output=p.read_probe_stream(actual_rows(),path,seen.append)
    assert path.read_text()==output and len(output.splitlines())==3 and seen==["407"]
    p.read_probe_stream(io.StringIO("ProbePID 0\nProbePID 1two\n"),path,seen.append)
    assert seen==["407"]
    print("Partial offscreen results flushed before reading next row and exact positive PID returned.")
    line="12-14 15:03:01.040  407  415 I OriTextures: Pipelines frame=1000 ready=33 invalid=0 failed=0"
    unrelated=line.replace(" 407 "," 408 ")
    p.save_probe_logs(root,"0.20.8","407",line+"\n"+unrelated+"\n"+line.replace("OriTextures","AnotherApp"))
    dest=root/"surface-0.20.8-407-OriTextures.log"
    assert dest.read_text().splitlines()==[line]
    more=line.replace("1000","4200")
    p.save_probe_logs(root,"0.20.8","407",line+"\n"+more)
    assert dest.read_text().splitlines()==[line,more]
    assert not list(root.glob("*AnotherApp*"))
    p.save_probe_logs(root,"0.20.12-blur","407",line)
    assert (root/"surface-0.20.12-blur-407-OriTextures.log").read_text().splitlines()==[line]
    for bad in ("0.20.12-fade-blur","0.20.12-blur/","../0.20.12-blur"):
        try:p.save_probe_logs(root,bad,"407",line)
        except ValueError:continue
        raise AssertionError(bad)
    print("Rolling graphics trace filtered by tag and PID, merged without duplicates.")

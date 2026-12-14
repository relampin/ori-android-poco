"""Verify the optional title loading test on the PC. No game file is modified."""
import hashlib
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from audit_preloads import serialized, SUPPLIED,GAME

def check():
    title=serialized("level3")
    gameobj=title.objects[560]
    obj=title.objects[2905]
    assert obj.type.name=="MonoBehaviour" and gameobj.type.name=="GameObject"
    data=gameobj.get_raw_data()
    assert data[40:63]==b"fadeWhileSceneIsLoading"
    assert struct.unpack_from("<iq",data,16)==(0,2905)
    assert obj.byte_start==1706048 and obj.byte_size==44
    data=obj.get_raw_data()
    assert struct.unpack_from("<iqB",data)==(0,560,1)
    fid,ref=struct.unpack_from("<iq",data,32)
    assert title.externals[fid-1].path=="resources.assets"
    pointer=serialized("resources.assets").objects[ref]
    assert pointer.get_raw_data()[32:41]==b"kuFlyAway"
    scene=serialized("level5")
    roots=[]
    for o in scene.objects.values():
        if o.type.name=="Transform":
            tr=o.read()
            if not tr.m_Father.m_PathID:
                roots.append(scene.objects[tr.m_GameObject.m_PathID].get_raw_data())
    assert any(b"kuFlyAway" in name for name in roots)
    print("Title loading behaviour 2905 points to kuFlyAway. Root matched in level5.")
    name,sha=SUPPLIED["level3"]
    path=GAME/name
    original=path.read_bytes()
    with TemporaryDirectory() as tmp:
        dest=Path(tmp)
        source=dest/"Check.java"
        source.write_text("""
package com.poiopro.orinative;
import java.nio.file.*;
public final class Check {
    public static void main(String[] args) throws Exception {
        Path game=Paths.get(args[0]), tmp=Paths.get(args[1]);
        Path result=FadeProbe.copy(game,tmp);
        if(!result.getParent().equals(tmp))throw new AssertionError();
        Path bad=tmp.resolve("level3");
        Files.copy(result,bad);
        try { FadeProbe.copy(bad,tmp); throw new AssertionError(); }
        catch(IllegalArgumentException ok){}
        Files.delete(bad);
    }
}""",encoding="ascii")
        subprocess.run(["javac","-encoding","UTF-8","--release","8","-d",dest,
                        source,Path(__file__).with_name("FadeProbe.java")],check=True)
        subprocess.run(["java","-cp",dest,"com.poiopro.orinative.Check",path,dest],check=True)
        test,=dest.glob("title-fade-*.bin")
        copy=test.read_bytes()
        assert len(original)==len(copy)
        assert [n for n,(a,b) in enumerate(zip(original,copy)) if a!=b]==[obj.byte_start+12]
        assert original==path.read_bytes() and hashlib.sha256(original).hexdigest()==sha
        assert copy[obj.byte_start+12]==0
    print("Java isolated trial changed only m_Enabled. Original SHA-256 unchanged. Altered input rejected.")

if __name__=="__main__":check()

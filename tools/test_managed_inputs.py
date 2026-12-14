"""Offline regression tests for scene slots, including nonconsecutive inputs."""
import re
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import managed_inputs as m

class SceneInputs(unittest.TestCase):
    def test_layout(self):
        android=Path(__file__).resolve().parents[1]/"android"
        data=(android/"files.h").read_text().split("scene_paths[SCENE_COUNT]={")[1].split("};")[0]
        self.assertEqual([line.split("\\")[-1].split('"')[0] for line in data.splitlines() if '"' in line],
                         [n.lower() for n in m.OPTIONAL if n!="shared307.bin"])
        size=int(re.search(r"#define SCENE_COUNT (\d+)",(android/"scene.h").read_text())[1])
        self.assertEqual(size,len(m.OPTIONAL))
        self.assertTrue(set(m.SUPPLIED)<=set(m.OPTIONAL))

    def test_bundle(self):
        from scene_bundle import manifest,PACK,PACK_SHA,ensure_bundle
        ensure_bundle()
        self.assertEqual(m.digest(PACK),PACK_SHA)
        self.assertEqual(m.OPTIONAL.index("shared307.bin"),8)
        import hashlib
        with PACK.open("rb") as fp:
            for name,offset,length,sha in manifest():
                self.assertEqual(fp.tell(),offset)
                self.assertEqual(hashlib.sha256(fp.read(length)).hexdigest(),sha,name)
            self.assertFalse(fp.read(1))

    def test_optional_registration(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            base={}
            for i in range(8):
                path=folder/("base"+str(i))
                path.write_bytes(path.name.encode())
                base[path.name]=(path.name,m.digest(path))
            name=m.effect_inputs.NAME
            extra=folder/name
            extra.write_bytes(b"synthetic input")
            with patch.multiple(m,GAME=folder,OPTIONAL=[name],SUPPLIED={},PAYLOADS=base,FILES={}):
                def build():
                    m.generate(folder)
                    (folder/"classes.dex").write_bytes((folder/"Inputs.java").read_bytes())
                build()
                m.check_compiled_inputs(folder)
                self.assertIn("={0}",(folder/"scene_sizes.h").read_text())
                m.SUPPLIED[name]=(extra,m.digest(extra))
                with self.assertRaisesRegex(RuntimeError,"Recompile"):m.check_compiled_inputs(folder)
                build()
                m.check_compiled_inputs(folder)
                (folder/"scene_sizes.h").write_text("static const unsigned expected_sizes[]={0};")
                with self.assertRaisesRegex(RuntimeError,"Recompile"):m.check_compiled_inputs(folder)
                build()
                (folder/"classes.dex").write_bytes(name.encode())
                with self.assertRaisesRegex(RuntimeError,"Recompile"):m.check_compiled_inputs(folder)

    def test_effect_transfers(self):
        fx=m.effect_inputs
        remote={}
        pushed=[]
        def phone(*args):
            name=Path(args[-1]).name
            if args[:2]==("shell","ls"):return "\n".join(remote)
            if args[:2]==("shell","sha256sum"):return remote[name]+"  "+name
            self.assertEqual(args[0],"push")
            self.assertNotIn(name,remote)
            pushed.append(name)
            remote[name]=m.digest(args[1])
        folder="/sdcard/Android/data/com.poiopro.orinative/files/"
        self.assertEqual(m.SUPPLIED[fx.NAME][1],fx.SOURCE_SHA)
        with patch.object(m,"OPTIONAL",[fx.NAME]):
            for _ in range(2):
                self.assertEqual(m.supplied_paths(phone),[folder+fx.NAME])
                self.assertEqual(fx.stage_preview(phone,folder),fx.PREVIEW.name)
            self.assertEqual(remote,{fx.NAME:fx.SOURCE_SHA,fx.PREVIEW.name:fx.verified_preview()})
            remote[fx.PREVIEW.name]="invalid"
            with self.assertRaisesRegex(RuntimeError,"divergentes"):fx.stage_preview(phone,folder)
            remote[fx.NAME]="invalid"
            with self.assertRaisesRegex(RuntimeError,"Unexpected device file"):m.supplied_paths(phone)
            self.assertEqual(pushed,[fx.NAME,fx.PREVIEW.name])
        with TemporaryDirectory() as tmp:
            tampered=Path(tmp)/fx.PREVIEW.name
            tampered.write_bytes(fx.PREVIEW.read_bytes()[:-1])
            with patch.object(fx,"PREVIEW",tampered):
                with self.assertRaisesRegex(RuntimeError,"mudaram"):fx.verified_preview()
        altered=bytearray(m.SUPPLIED[fx.NAME][0].read_bytes())
        altered[-1]^=1
        with self.assertRaisesRegex(ValueError,"Changed effect file"):list(fx.decoded(altered,[]))

    def test_selection(self):
        with TemporaryDirectory() as tmp:
            folder=Path(tmp)
            names=["one","two","three"]
            for n in names:(folder/n).write_bytes(n.encode())
            supplied={n:(n,m.digest(folder/n)) for n in ["three","one"]}
            remote={}
            pushed=[]
            def phone(*args):
                n=Path(args[-1]).name
                if args[:2]==("shell","ls"):return "\n".join(remote)
                if args[:2]==("shell","sha256sum"):return remote[n]+"  "+n
                self.assertEqual(args[0],"push")
                self.assertNotIn(n,remote)
                pushed.append(n)
                remote[n]=m.digest(args[1])
            with patch.multiple(m,GAME=folder,OPTIONAL=names,SUPPLIED=supplied):
                files=m.supplied_paths(phone)
                self.assertEqual(list(map(lambda p:Path(p).name,files)),["one","-","three"])
                self.assertEqual(files,m.supplied_paths(phone))
                self.assertEqual(pushed,["one","three"])
                remote.pop("one")
                remote["three"]="bad"
                with self.assertRaisesRegex(RuntimeError,"Unexpected device file"):
                    m.supplied_paths(phone)
                self.assertNotIn("one",remote)
                (folder/"one").write_bytes(b"changed")
                with self.assertRaisesRegex(RuntimeError,"Build mismatch"):
                    m.supplied_paths(phone)
                self.assertEqual(pushed,["one","three"])

if __name__=="__main__":unittest.main()

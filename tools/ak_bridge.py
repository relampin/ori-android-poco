"""Translate simple, guarded uninitialized responses from the supplied Unity audio plugin.
No DLL is loaded or copied to Android. Unsupported calls remain unresolved.
"""
from pathlib import Path
import collections, hashlib, json, re
import capstone, lief
from boot import GAME, OUT
SHA="8f90a4a3856540cb97d03ca07b4bb10b7a08f7b4ab3c524be2bec1afdd29feca"
def inspect():
    raw=(GAME/"oriwotw_Data/Plugins/AkSoundEngine.dll").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SHA:raise ValueError("Audio plugin mismatch")
    pe=lief.PE.parse(list(raw))
    if pe.header.machine!=lief.PE.Header.MACHINE_TYPES.AMD64:raise ValueError("Unexpected architecture")
    entries={e.name:e.address for e in pe.get_export().entries if e.name and e.name.startswith("CSharp_")}
    md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
    def ops(off):
        return list(md.disasm(bytes(pe.get_content_from_virtual_address(off,192)),off))
    def target(i):return int(i.op_str,16) if i.op_str.startswith("0x") else None
    check=target(ops(entries["CSharp_IsInitialized"])[1])
    assert check==0x5f780
    def offline_result(rva):
        seq=ops(rva)
        if seq and seq[0].mnemonic=="jmp" and target(seq[0]):
            seq=ops(target(seq[0]))
        for i,a in enumerate(seq[:-2]):
            if a.mnemonic in ("ret","jmp","int3"):break
            if a.mnemonic!="call" or target(a)!=check:continue
            test,branch=seq[i+1:i+3]
            if test.mnemonic!="test" or test.op_str!="al, al" or branch.mnemonic!="je":break
            result=None
            # Named game objects restore three nonvolatile registers through RBP.
            # Only allow this exact, side-effect-free failure exit of the verified DLL.
            tail=ops(target(branch))[:20]
            if rva==entries["CSharp_RegisterGameObjInternal_WithName"]:
                assert [(op.mnemonic,op.op_str) for op in tail[:7]]==[
                    ("mov","rbx, qword ptr [rbp + 0x10]"),("mov","eax, 2"),
                    ("mov","rsi, qword ptr [rbp + 0x18]"),("mov","rdi, qword ptr [rbp + 0x20]"),
                    ("mov","rsp, rbp"),("pop","rbp"),("ret","")]
                return 2
            for ins in tail:
                pair=(ins.mnemonic,ins.op_str)
                if ins.mnemonic=="ret":return result
                if pair==("mov","eax, 2"):result=2
                elif pair in (("xor","eax, eax"),("xor","al, al")):result=0
                elif ins.mnemonic=="pop" and ins.op_str!="rax":continue
                elif ins.mnemonic=="add" and ins.op_str.startswith("rsp, "):continue
                elif ins.mnemonic in ("mov","movaps") and re.fullmatch(r"(?:rbx|rbp|rdi|rsi|r1[2-5]|xmm\d+), (?:qword|xmmword) ptr \[rsp(?: \+ [^]]+)?\]",ins.op_str):continue
                else:break
            break
    result={}
    for name,rva in entries.items():
        value=offline_result(rva)
        if value is not None:
            assert re.fullmatch(r"CSharp_\w+",name,re.ASCII)
            result[name]=value
    assert result["CSharp_PostEvent__SWIG_0"]==0 and result["CSharp_RenderAudio__SWIG_0"]==2
    assert result["CSharp_RegisterGameObjInternal"]==result["CSharp_RegisterGameObjInternal_WithName"]==2
    # This ABI query is a constant even before the audio engine starts.
    size_name="CSharp_AkAuxSendValue_GetSizeOf"
    seq=ops(entries[size_name])
    if seq[0].mnemonic=="jmp" and target(seq[0]):
        seq=ops(target(seq[0]))
    if [(i.mnemonic,i.op_str) for i in seq[:2]]!=[("mov","eax, 0x10"),("ret","")]:
        raise ValueError("Unexpected AkAuxSendValue size query")
    result[size_name]=int(seq[0].op_str.split(", ")[1],16)
    result["CSharp_IsInitialized"]=0
    # No native Wwise backend yet. AK_Fail is an explicit failure, never a successful initialization.
    assert "CSharp_Init" in entries
    result["CSharp_Init"]=2
    return entries,result
def generate(dest):
    entries,result=inspect()
    table="".join('{"%s",%d},\n'%(n,v) for n,v in sorted(result.items()))
    (dest/"ak_offline.inc").write_text(table,encoding="ascii")
    report=dict(source_sha256=SHA,architecture="AMD64",managed_exports=len(entries),
        available=len(result),backend_initialized=False,results=result)
    (OUT/"managed/ak-offline.json").write_text(json.dumps(report,indent=2),encoding="ascii")
    print(len(result),"audio queries validated against",len(entries),"managed exports, backend offline")
if __name__=="__main__":generate(OUT/"coverage/unity")

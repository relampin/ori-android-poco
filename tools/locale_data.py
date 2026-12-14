"""Snapshot default Win32 locale data, without any user's custom overrides."""
import ctypes as ct

def generate(dest):
    get=ct.WinDLL("kernel32").GetLocaleInfoW
    get.argtypes=[ct.c_uint32,ct.c_uint32,ct.c_void_p,ct.c_int]
    get.restype=ct.c_int
    buf=(ct.c_uint16*1024)()
    rows=[]
    values=[]
    for locale in (0x416,0x409,0x7f):
        for kind in [*range(1,256),*range(0x1000,0x1020)]:
            for flag in (0,0x20000000):
                n=get(locale,kind|0x80000000|flag,buf,len(buf))
                if n<=0: continue
                rows.append((locale,kind|flag,len(values),n))
                values.extend(buf[:n])
    if not rows: raise RuntimeError("Missing Windows locale data")
    lines=["// Generated from Windows language defaults. No user overrides.",
           "static const uint16_t locale_text[]={"]
    for i in range(0,len(values),24):
        lines.append(",".join(map(str,values[i:i+24]))+",")
    lines.extend(["};","static const struct {uint32_t locale,kind,offset,count;} locale_fields[]={"])
    lines.extend("{%u,%u,%u,%u},"%row for row in rows)
    lines.append("};")
    path=dest/"locale_data.h"
    text="\n".join(lines)
    if not path.is_file() or path.read_text(encoding="ascii")!=text:
        path.write_text(text,encoding="ascii")


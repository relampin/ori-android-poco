"""Exercise pre-boot view replacement and compile the managed activity on the host."""
from build import LOCAL,OUT,ROOT
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess

CHECK="""
package com.poiopro.orinative;
public class DisplayTest {
    public static void main(String[] args) throws Exception {
        StartupDisplay<Object> gate=new StartupDisplay<>();
        Object old=new Object(),replacement=new Object();
        assert gate.ticket(old)<0;
        gate.created(old);
        long a=gate.ticket(old);
        assert gate.valid(old,a);
        Thread ui=new Thread(()->{
            gate.destroyed(old);
            gate.created(replacement);
            gate.destroyed(old);
        });
        ui.start();ui.join();
        assert gate.current()==replacement;
        assert !gate.valid(old,a);
        long b=gate.ticket(replacement);
        assert gate.valid(replacement,b);
        assert !gate.valid(replacement,a);
        gate.destroyed(replacement);
        assert gate.current()==null;
        gate.created(replacement);
        assert !gate.valid(replacement,b);
        assert gate.valid(replacement,gate.ticket(replacement));
        System.out.println("New, destroyed, late callback and reused owner checks passed");
    }
}
"""
app=ROOT/"android/managed"
with TemporaryDirectory() as folder:
    src=Path(folder)/"DisplayTest.java"
    src.write_text(CHECK,encoding="utf8")
    subprocess.run(["javac","--release","8","-encoding","UTF-8","-classpath",LOCAL/"android-35/android.jar",
                    "-d",folder,src,OUT/"managed/apk/Inputs.java",app/"StartupDisplay.java",app/"MainActivity.java",
                    app/"GamePad.java",app/"PadState.java"],check=True)
    subprocess.run(["java","-ea","-cp",folder,"com.poiopro.orinative.DisplayTest"],check=True)

"""Offscreen POCO control microbenchmark. No activity, real input or save access.

Replace the View parent and omit text in a test-only copy. The Android shell
has no activity font setup. Use real software rasterization of the control
shapes and one draw opportunity per synthetic event. This is not game FPS.
"""
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

from build import LOCAL, ROOT
from phone_test import device


HARNESS = """
package com.poiopro.orinative;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.os.Debug;
import android.os.SystemClock;
import android.view.MotionEvent;

// The window system is stubbed. There is no actual UI, compositor
// or scheduling of draw callbacks in the isolated test.
class TestView {
    boolean dirty;
    TestView(Context c) {}
    public int getWidth() { return 2712; }
    public int getHeight() { return 1220; }
    public void setContentDescription(String s) {}
    public void invalidate() { dirty=true; }
    protected void onSizeChanged(int w,int h,int ow,int oh) {}
    protected void onDraw(Canvas c) {}
    public boolean onTouchEvent(MotionEvent e) { return false; }
}

public class PadCost {
    final Bitmap bitmap=Bitmap.createBitmap(2712,1220,Bitmap.Config.ARGB_8888);
    final Canvas canvas=new Canvas(bitmap);
    final StringBuilder keys=new StringBuilder();
    final GamePad pad=new GamePad(null,null,
        (code,down,t)->keys.append(down?"+":"-").append(code),
        (x,y,a,t)->{throw new AssertionError("Unexpected mouse");});
    int draws;
    PadCost() { pad.onSizeChanged(2712,1220,0,0); }

    void event(long start,int i,int action,int x,int y,boolean reference) {
        MotionEvent ev=MotionEvent.obtain(start,start+16L*i,action,x,y,0);
        pad.onTouchEvent(ev);
        ev.recycle();
        // The A control requests a redraw for every MOVE as in the old app.
        if(reference && action==MotionEvent.ACTION_MOVE)pad.invalidate();
        if(pad.dirty) {
            pad.dirty=false;
            bitmap.eraseColor(0);
            pad.onDraw(canvas);
            draws++;
        }
    }
    void trial(boolean reference,int moves) {
        draws=0;
        keys.setLength(0);
        long start=SystemClock.uptimeMillis();
        long t=Debug.threadCpuTimeNanos();
        event(start,0,MotionEvent.ACTION_DOWN,442,920,reference);
        for(int i=1;i<=moves;i++)
            event(start,i,MotionEvent.ACTION_MOVE,i<=moves/2?442:149,920,reference);
        event(start,moves+1,MotionEvent.ACTION_UP,149,920,reference);
        long cpu=Debug.threadCpuTimeNanos()-t;
        if(draws!=(reference?moves+2:3) || !keys.toString().equals("+39-39+37-37"))
            throw new AssertionError(keys+" draws="+draws);
        if(moves==120)System.out.println("PadCost arm="+(reference?"A":"B")+
            " events="+(moves+2)+" draws="+draws+" cpuUs="+(cpu/1000));
    }
    public static void main(String[] args) {
        try { run(); } catch(Throwable e) { e.printStackTrace(System.out); }
    }
    static void run() {
        PadCost a=new PadCost(), b=new PadCost();
        a.trial(true,8);
        b.trial(false,8);
        long start=SystemClock.uptimeMillis();
        for(int i=0;i<10;i++) {
            int action=i==0?0:i==9?1:2;
            a.event(start,i,action,i<5?442:149,920,true);
            b.event(start,i,action,i<5?442:149,920,false);
            if(!a.bitmap.sameAs(b.bitmap))throw new AssertionError("Overlay mismatch at "+i);
        }
        System.out.println("PadCost identical=10 shapesOnly=1");
        for(boolean ref:new boolean[]{true,false,false,true})
            (ref?a:b).trial(ref,120);
        a.bitmap.recycle();
        b.bitmap.recycle();
    }
}
"""


def main():
    app = ROOT / "android/managed"
    jar = LOCAL / "android-35/android.jar"
    d8 = LOCAL / "android-15/lib/d8.jar"
    text = (app/"GamePad.java").read_text(encoding="utf8")
    if text.count("extends View {") != 1:
        raise ValueError("Unexpected GamePad structure")
    # No default typeface in app_process. Keep the same circle fills and
    # outlines, with no glyphs or status messages in either arm.
    for omitted in ('ink.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));',
                    'c.drawText(label,cx,cy-(ink.descent()+ink.ascent())*.5f,ink);'):
        if text.count(omitted) != 1:
            raise ValueError("Unexpected control drawing code")
        text = text.replace(omitted,"")
    phone, info = device()
    if info["model"] != "2311DRK48I":
        raise ValueError("Unexpected phone")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        view, bench = path/"GamePad.java", path/"PadCost.java"
        view.write_text(text.replace("extends View {","extends TestView {"),encoding="utf8")
        bench.write_text(HARNESS,encoding="utf8")
        subprocess.run(["javac","--release","8","-encoding","UTF-8","-classpath",jar,
                        "-d",path,view,bench,app/"PadState.java"],check=True)
        subprocess.run(["java","-cp",d8,"com.android.tools.r8.D8","--min-api","28",
                        "--lib",jar,"--output",path,*path.rglob("*.class")],check=True)
        temp = phone("shell","dumpsys battery | grep temperature:")
        thermal = phone("shell","dumpsys thermalservice | grep 'Thermal Status:' | head -1")
        if int(temp.split()[-1]) >= 445 or int(thermal.split()[-1]) >= 2:
            raise RuntimeError("Thermal limit")
        print(temp,thermal)
        remote = "/data/local/tmp/ori-pad-" + uuid.uuid4().hex
        dex = remote+"/classes.dex"
        phone("shell","mkdir","-m","700",remote)
        try:
            phone("push",path/"classes.dex",dex)
            phone("shell","chmod","444",dex)
            result = phone("shell","CLASSPATH="+dex,"timeout","15","app_process",
                           "/system/bin","com.poiopro.orinative.PadCost")
            samples = re.findall(r"PadCost arm=([AB]) events=122 draws=(\d+) cpuUs=(\d+)",result)
            if [a for a,n,t in samples] != list("ABBA") or "PadCost identical=10" not in result:
                raise RuntimeError("Incomplete ABBA sample " + result[:512])
            print(result)
        finally:
            phone("shell","rm","-f",dex)
            phone("shell","rmdir",remote)


if __name__=="__main__":
    main()

"""Exercise GamePad.java on a JVM with synthetic touch events, without display or ADB."""
import subprocess,tempfile,re
from pathlib import Path
from build import ROOT
app=ROOT/"android/managed"
stubs={
"content/Context":"public class Context {}",
"graphics/Typeface":'public class Typeface {public static int NORMAL; public static Typeface create(String s,int v){return null;}}',
"graphics/Paint":"""public class Paint {
public static int ANTI_ALIAS_FLAG; public enum Align{CENTER} public enum Style{FILL,STROKE}
public Paint(int flags){} public void setTextAlign(Align a){} public void setTypeface(Typeface a){}
public void setStyle(Style a){} public void setColor(int a){} public void setStrokeWidth(float a){}
public void setTextSize(float a){} public float ascent(){return -8;} public float descent(){return 2;}
public float measureText(String t){return 9*t.length();}
}""",
"graphics/Canvas":"""public class Canvas { public int texts;
public void drawCircle(float x,float y,float r,Paint p){}
public void drawRoundRect(float l,float t,float r,float b,float u,float v,Paint p){}
public void drawText(String txt,float x,float y,Paint p){texts++;}
}""",
"os/SystemClock":"public class SystemClock { public static long uptimeMillis(){return 1234;} }",
"view/InputDevice":"public class InputDevice { public static final int SOURCE_JOYSTICK=16; }",
"view/View":"""import android.content.Context;
public class View {
int w,h,l,t;
public View(Context ctx){} public int redraws; public void invalidate(){redraws++;} public void setContentDescription(String s){}
public int getLeft(){return l;} public int getRight(){return l+w;}
public int getTop(){return t;} public int getBottom(){return t+h;}
public int getWidth(){return w;} public int getHeight(){return h;}
public void size(int x,int y,int a,int b){l=x;t=y;w=a;h=b;onSizeChanged(a,b,0,0);}
protected void onSizeChanged(int w,int h,int a,int b){}
protected void onDraw(android.graphics.Canvas c){}
public boolean onTouchEvent(MotionEvent ev){return false;}
}""",
"view/MotionEvent":"""public class MotionEvent {
public static final int ACTION_DOWN=0,ACTION_UP=1,ACTION_MOVE=2,ACTION_CANCEL=3,ACTION_POINTER_DOWN=5,ACTION_POINTER_UP=6;
public static final int AXIS_HAT_X=15,AXIS_HAT_Y=16,AXIS_X=0,AXIS_Y=1;
public int a,i;float[] points;
public MotionEvent(int action,int index,float... p){a=action;i=index;points=p;}
public int getActionMasked(){return a;} public int getActionIndex(){return i;}
public int getPointerId(int n){return (int)points[n*3];} public float getX(int n){return points[n*3+1];}
public float getY(int n){return points[n*3+2];} public int getPointerCount(){return points.length/3;}
public long getEventTime(){return 55;} public boolean isFromSource(int code){return false;}
public float getAxisValue(int code){return 0;}
}"""
}
keys=sorted(set(re.findall(r"KeyEvent\.(KEYCODE_\w+)",(app/"GamePad.java").read_text(encoding="utf8"))))
stubs["view/KeyEvent"]="public class KeyEvent {public static final int ACTION_DOWN=0,ACTION_UP=1,"+",".join(
    x+"="+str(i+30) for i,x in enumerate(keys))+"; public int getAction(){return 0;}public int getKeyCode(){return 0;} public long getEventTime(){return 0;}}"
main=r"""
package com.poiopro.orinative;
import android.view.*;
import android.graphics.Canvas;
class TouchSample {
    static StringBuilder keys=new StringBuilder(),mouse=new StringBuilder();
    static void run(int w,int h){
        View v=new View(null);
        int scale=Math.min(w/16,h/9);
        v.size((w-16*scale)/2,(h-9*scale)/2,16*scale,9*scale);
        GamePad p=new GamePad(null,v,(k,d,t)->keys.append(d?"+":"-").append(k),
            (x,y,a,t)->mouse.append(x+"."+y+"."+a+" "));
        p.size(0,0,w,h);
        p.progress("teste");
        Canvas c=new Canvas();p.onDraw(c);assert c.texts==17;
        float d=Math.min(h/10f,w/17f);
        int[] clicks={0};
        p.testSound=()->clicks[0]++;
        p.onTouchEvent(new MotionEvent(0,0,4,d*3.92f,d));
        p.onTouchEvent(new MotionEvent(1,0,4,d*3.92f,d));
        assert clicks[0]==1 && keys.length()==0 && mouse.length()==0;
        float ax=d*3.62f,ay=h-2.46f*d,bx=w-2.1f*d,by=h-1.58f*d;
        p.onTouchEvent(new MotionEvent(0,0,3,ax,ay));
        int before=p.redraws;
        for(int i=0;i<120;i++)p.onTouchEvent(new MotionEvent(2,0,3,ax+i%3,ay));
        assert p.redraws==before:"Repeated movement redrew the controls";
        p.onTouchEvent(new MotionEvent(5,1,3,ax,ay,5,bx,by));
        assert p.redraws==before+1;
        for(int i=0;i<120;i++)p.onTouchEvent(new MotionEvent(2,0,5,bx,by,3,ax,ay));
        assert p.redraws==before+1:"Two stationary fingers redrew the controls";
        p.onTouchEvent(new MotionEvent(2,0,5,bx,by,3,d*1.22f,ay));
        assert p.redraws==before+2:"Missed reversal";
        p.onTouchEvent(new MotionEvent(6,0,5,bx,by,3,d*1.22f,ay));
        p.onTouchEvent(new MotionEvent(1,0,3,d*1.22f,ay));
        assert keys.toString().equals("+39+32-39+37-32-37"):keys;
        keys.setLength(0);
        p.onTouchEvent(new MotionEvent(0,0,1,2.45f*d,d));
        p.onTouchEvent(new MotionEvent(1,0,1,2.45f*d,d));
        p.onTouchEvent(new MotionEvent(0,0,3,ax,ay));
        p.onTouchEvent(new MotionEvent(3,0));
        assert keys.toString().equals("+68-68"):keys;
        keys.setLength(0);
        p.onTouchEvent(new MotionEvent(0,0,1,d,d));
        p.onTouchEvent(new MotionEvent(1,0,1,d,d));
        c=new Canvas();p.onDraw(c);assert c.texts==1;
        float cx=v.getLeft()+v.getWidth()/2f,cy=v.getTop()+v.getHeight()/2f;
        p.onTouchEvent(new MotionEvent(0,0,2,cx,cy));
        p.onTouchEvent(new MotionEvent(2,0,2,w+10,h+10));
        p.release();
        assert mouse.toString().equals("640.360.0 1279.719.1 1279.719.2 "):mouse;
        mouse.setLength(0);
        p.setFullHD();
        p.onTouchEvent(new MotionEvent(0,0,2,cx,cy));
        p.onTouchEvent(new MotionEvent(2,0,2,w+10,h+10));
        p.release();
        assert mouse.toString().equals("960.540.0 1919.1079.1 1919.1079.2 "):mouse;
        mouse.setLength(0);
        System.out.println(w+"x"+h+" touch positions, multitouch, reversal, cancel, toggle and mouse scaling passed");
    }
    public static void main(String[] args){run(2712,1220);run(1280,720);run(1920,1080);run(1600,720);}
}
"""
with tempfile.TemporaryDirectory() as temp:
    tmp=Path(temp)
    files=[]
    for name,stub in stubs.items():
        file=tmp/"android"/(name+".java")
        file.parent.mkdir(exist_ok=True,parents=True)
        file.write_text("package android."+name.split("/")[0]+";\n"+stub,encoding="utf8")
        files.append(file)
    test=tmp/"TouchSample.java"
    test.write_text(main)
    subprocess.run(["javac","--release","8","-encoding","UTF-8","-d",tmp,*files,app/"PadState.java",app/"GamePad.java",test],check=True)
    subprocess.run(["java","-ea","-cp",tmp,"com.poiopro.orinative.TouchSample"],check=True)

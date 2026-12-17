package com.poiopro.orinative;

import android.content.Context;
import android.graphics.*;
import android.os.SystemClock;
import android.view.*;
import java.util.Arrays;
import static com.poiopro.orinative.PadState.*;

final class GamePad extends View {
    interface Pointer { void send(int x,int y,int action,int ms); }
    private final PadState pad;
    private final Pointer pointer;
    private final View video;
    private int screenWidth=1280, screenHeight=720;
    void setFullHD(){screenWidth=1920;screenHeight=1080;}
    private final Paint ink=new Paint(Paint.ANTI_ALIAS_FLAG);
    private static final int NONE=0,STICK=-1,MOUSE=-2,BUTTON=-3,HIDE=-4,MODE=-5,SOUND=-6;
    private final int[] roles=new int[32];
    private final int[] bits={HIDE,MODE,ESC,TAB,ENTER,SPACE,SHIFT,E,Q,CTRL,SOUND};
    private final String[] labels={"","", "Esc","Tab","Enter","Espaço","Shift","E","Q","Ctrl","Som"};
    private final float[] x=new float[11],y=new float[11],r=new float[11];
    private int contact=-1,px,py;
    private float unit;
    private boolean visible=true;
    Runnable testSound;
    private String status="";
    GamePad(Context ctx,View v,PadState.Sink sink,Pointer p){
        super(ctx);
        video=v;pointer=p;pad=new PadState(sink);
        setContentDescription("Controles de jogo. Toque na imagem para clicar.");
        ink.setTextAlign(Paint.Align.CENTER);
        ink.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
    }
    void progress(String value){status=value;invalidate();}
    private void place(int i,float cx,float cy,float radius){x[i]=cx;y[i]=cy;r[i]=radius*unit;}
    @Override protected void onSizeChanged(int w,int h,int oldW,int oldH){
        unit=Math.min(h/10f,w/17f);
        float d=unit;
        place(0,d,d,.59f);place(1,2.45f*d,d,.62f);
        place(2,w-d,d,.59f);place(3,w-2.45f*d,d,.59f);
        place(4,w-1.15f*d,h-4.86f*d,.76f);
        place(5,w-2.1f*d,h-1.58f*d,1.06f);
        place(6,w-4.36f*d,h-1.39f*d,.83f);
        place(7,w-1.08f*d,h-3.1f*d,.68f);
        place(8,w-3.00f*d,h-3.55f*d,.74f);
        place(9,w-4.95f*d,h-3.35f*d,.72f);
        place(10,3.92f*d,d,.60f);
    }
    private void circle(Canvas c,float cx,float cy,float radius,boolean on,String label){
        ink.setStyle(Paint.Style.FILL);
        ink.setColor(on?0xd58ff5d9:0x90101d27);c.drawCircle(cx,cy,radius,ink);
        ink.setStyle(Paint.Style.STROKE);
        ink.setStrokeWidth(Math.max(1,unit*.027f));ink.setColor(on?0xffccfff2:0x99d2efeb);
        c.drawCircle(cx,cy,radius,ink);
        ink.setStyle(Paint.Style.FILL);ink.setColor(on?0xff09262e:0xfff3fffa);
        ink.setTextSize(Math.min(unit*.5f,radius*2.75f/Math.max(3,label.length())));
        c.drawText(label,cx,cy-(ink.descent()+ink.ascent())*.5f,ink);
    }
    @Override protected void onDraw(Canvas c){
        float d=unit,h=getHeight(),w=getWidth();
        if(d<=0)return;
        int mask=pad.active();
        circle(c,x[0],y[0],r[0],false,visible?"−":"+");
        if(!visible)return;
        labels[1]=pad.letters()?"WASD":"↑↓";
        for(int i=1;i<bits.length;i++)
            circle(c,x[i],y[i],r[i],bits[i]>0 && (mask&bits[i])!=0,labels[i]);
        float sx=2.42f*d,sy=h-2.46f*d;
        circle(c,sx,sy,1.95f*d,false,"");
        circle(c,sx-1.2f*d,sy,.71f*d,(mask&LEFT)!=0,pad.letters()?"A":"←");
        circle(c,sx+1.2f*d,sy,.71f*d,(mask&RIGHT)!=0,pad.letters()?"D":"→");
        circle(c,sx,sy-1.2f*d,.71f*d,(mask&UP)!=0,pad.letters()?"W":"↑");
        circle(c,sx,sy+1.2f*d,.71f*d,(mask&DOWN)!=0,pad.letters()?"S":"↓");
        if(!status.isEmpty()){
            ink.setTextSize(.34f*d);
            float room=w/2-4.7f*d;
            if(ink.measureText(status)>2*room-.96f*d)
                ink.setTextSize(.34f*d*(2*room-.96f*d)/ink.measureText(status));
            float half=Math.min(room,ink.measureText(status)/2+.48f*d);
            ink.setColor(0xb0081820);c.drawRoundRect(w/2-half,.52f*d,w/2+half,1.38f*d,d,d,ink);
            ink.setColor(0xffc8fff0);
            c.drawText(status,w/2,.95f*d-(ink.descent()+ink.ascent())/2,ink);
        }
    }
    private int hit(float a,float b){
        for(int i=0;i<(visible?bits.length:1);i++){
            float dx=a-x[i],dy=b-y[i];
            if(dx*dx+dy*dy<=r[i]*r[i]*1.12f)return bits[i];
        }
        return NONE;
    }
    private void mouse(int id,float a,float b,int action,int ms){
        if(id!=contact)return;
        px=Math.max(0,Math.min(screenWidth-1,(int)(screenWidth*(a-video.getLeft())/Math.max(1,video.getWidth()))));
        py=Math.max(0,Math.min(screenHeight-1,(int)(screenHeight*(b-video.getTop())/Math.max(1,video.getHeight()))));
        pointer.send(px,py,action,ms);
        if(action==2)contact=-1;
    }
    private void cancel(int ms){
        if(contact>=0){pointer.send(px,py,2,ms);contact=-1;}
        pad.cancelTouch(ms);Arrays.fill(roles,NONE);invalidate();
    }
    void release(){
        int ms=(int)SystemClock.uptimeMillis();
        cancel(ms);pad.reset(ms);
    }
    private void touch(MotionEvent ev,int index,int action,int ms){
        int id=ev.getPointerId(index);
        if(id<0 || id>=roles.length || unit<=0)return;
        float a=ev.getX(index),b=ev.getY(index);
        int target=hit(a,b);
        if(action==0){
            if(target==HIDE){cancel(ms);visible=!visible;return;}
            if(target==SOUND){if(testSound!=null)testSound.run();return;}
            if(target==MODE){pad.toggle(ms);return;}
            if(target>0)roles[id]=BUTTON;
            else if(visible && a<4.72f*unit && b>getHeight()-4.75f*unit)roles[id]=STICK;
            else if(contact<0 && a>=video.getLeft() && a<video.getRight() &&
                    b>=video.getTop() && b<video.getBottom()){
                contact=id;roles[id]=MOUSE;
            }
        }
        if(roles[id]==MOUSE)mouse(id,a,b,action,ms);
        else if(roles[id]==STICK || roles[id]==BUTTON){
            int value=roles[id]==STICK?direction(a/unit-2.42f,(b-getHeight())/unit+2.46f):Math.max(0,target);
            pad.set(id,action==2?0:value,ms);
        }
        if(action==2)roles[id]=NONE;
    }
    @Override public boolean onTouchEvent(MotionEvent ev){
        int action=ev.getActionMasked(),ms=(int)ev.getEventTime();
        if(action==MotionEvent.ACTION_CANCEL){cancel(ms);return true;}
        if(action==MotionEvent.ACTION_MOVE){
            // Forward every pointer, even if a stationary stick or mouse drag
            // leaves the software-rendered overlay visually unchanged.
            int before=pad.active();
            for(int i=0;i<ev.getPointerCount();i++)touch(ev,i,1,ms);
            if(pad.active()!=before)invalidate();
            return true;
        }else if(action==MotionEvent.ACTION_UP || action==MotionEvent.ACTION_POINTER_UP)touch(ev,ev.getActionIndex(),2,ms);
        else if(action==MotionEvent.ACTION_DOWN || action==MotionEvent.ACTION_POINTER_DOWN)touch(ev,ev.getActionIndex(),0,ms);
        invalidate();return true;
    }
    boolean hardware(KeyEvent ev){
        int code=ev.getKeyCode(),vk;
        if(ev.getAction()!=KeyEvent.ACTION_DOWN && ev.getAction()!=KeyEvent.ACTION_UP)return false;
        if(code>=KeyEvent.KEYCODE_A && code<=KeyEvent.KEYCODE_Z)vk=65+code-KeyEvent.KEYCODE_A;
        else switch(code){
            case KeyEvent.KEYCODE_DPAD_LEFT:vk=37;break;
            case KeyEvent.KEYCODE_DPAD_RIGHT:vk=39;break;
            case KeyEvent.KEYCODE_DPAD_UP:vk=38;break;
            case KeyEvent.KEYCODE_DPAD_DOWN:vk=40;break;
            case KeyEvent.KEYCODE_SPACE:case KeyEvent.KEYCODE_BUTTON_A:vk=32;break;
            case KeyEvent.KEYCODE_BUTTON_X:vk=69;break;
            case KeyEvent.KEYCODE_BUTTON_Y:vk=81;break;
            case KeyEvent.KEYCODE_TAB:case KeyEvent.KEYCODE_BUTTON_SELECT:vk=9;break;
            case KeyEvent.KEYCODE_BUTTON_START:case KeyEvent.KEYCODE_ENTER:case KeyEvent.KEYCODE_DPAD_CENTER:vk=13;break;
            case KeyEvent.KEYCODE_BUTTON_B:case KeyEvent.KEYCODE_ESCAPE:vk=27;break;
            case KeyEvent.KEYCODE_SHIFT_LEFT:case KeyEvent.KEYCODE_SHIFT_RIGHT:case KeyEvent.KEYCODE_BUTTON_R1:vk=16;break;
            case KeyEvent.KEYCODE_CTRL_LEFT:case KeyEvent.KEYCODE_CTRL_RIGHT:case KeyEvent.KEYCODE_BUTTON_L1:vk=17;break;
            default:return false;
        }
        pad.hardware(code,vk,ev.getAction()==KeyEvent.ACTION_DOWN,(int)ev.getEventTime());
        return true;
    }
    boolean joystick(MotionEvent ev){
        if(!ev.isFromSource(InputDevice.SOURCE_JOYSTICK) || ev.getActionMasked()!=MotionEvent.ACTION_MOVE)return false;
        float a=ev.getAxisValue(MotionEvent.AXIS_HAT_X),b=ev.getAxisValue(MotionEvent.AXIS_HAT_Y);
        if(a==0 && b==0){a=ev.getAxisValue(MotionEvent.AXIS_X);b=ev.getAxisValue(MotionEvent.AXIS_Y);}
        int before=pad.active();
        pad.set(32,direction(a,b),(int)ev.getEventTime());
        if(pad.active()!=before)invalidate();
        return true;
    }
}

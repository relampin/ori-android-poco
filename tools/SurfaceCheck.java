package com.poiopro.orinative;

import android.graphics.PixelFormat;
import android.media.Image;
import android.media.ImageReader;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.ParcelFileDescriptor;
import android.view.Surface;
import java.io.File;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.file.Files;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;

// ADB-only check of the installed player's JNI and a separate RGBA queue.
// This class is never packaged in the activity or attached to a display.
public final class SurfaceCheck {
    private static final AtomicInteger images=new AtomicInteger(),lit=new AtomicInteger(),varied=new AtomicInteger();
    // Opt-in, local previews of the private test queue. Never read the device display.
    private static boolean previews,route;
    private static int capture;
    private static boolean variedNow;
    // This probe never opens the Android app profile or injects system input.
    // Frame intervals, scene IDs and consumed keys guard each guest-only press.
    private static final int[] keys={13,13,13,13,27,40,13};
    private static int step,nextFrame=5650,first70=-1,skipFrame=-1;
    private static void advance(Handler h,int frame,long[] memory) throws Exception{
        int level=(int)memory[5];
        if(step==4 && level==70 && first70<0)first70=frame;
        if(step>=keys.length || frame<nextFrame || !variedNow || memory[8]!=step)return;
        if(step<4 ? level!=8 : level!=70 || first70<0 || frame-first70<370)return;
        int key=keys[step];
        Method send=method("key",int.class,boolean.class,int.class);
        send.invoke(null,key,true,(int)android.os.SystemClock.uptimeMillis());
        h.postDelayed(()->{
            try{send.invoke(null,key,false,(int)android.os.SystemClock.uptimeMillis());}
            catch(Exception e){System.err.println(e);System.exit(2);}
        },190);
        System.out.println("RouteKey "+step+" "+frame+" "+level+" "+key);
        capture=10001+step;
        nextFrame=frame+(step<4?100:50);
        if(++step==keys.length)skipFrame=frame;
    }
    private static void preview(Image frame,int index){
        if(!previews || !(route ? index>=10001 : index==1 || index==2600 || index==3500 || index==4200 || index==5250 || index==5800))return;
        try{
            String dir=android.system.Os.getenv("ORI_ARENA_CACHE_DIR");
            if(dir==null || !dir.matches("/data/local/tmp/ori-surface-[0-9a-f]{32}\\.dex\\.cache"))return;
            Image.Plane plane=frame.getPlanes()[0];
            ByteBuffer bytes=plane.getBuffer();
            int[] pixels=new int[640*360];
            for(int y=0;y<360;y++)for(int x=0;x<640;x++){
                int off=(2*y)*plane.getRowStride()+(2*x)*plane.getPixelStride();
                pixels[640*y+x]=0xff000000|((bytes.get(off)&255)<<16)|((bytes.get(off+1)&255)<<8)|(bytes.get(off+2)&255);
            }
            android.graphics.Bitmap bmp=android.graphics.Bitmap.createBitmap(pixels,640,360,android.graphics.Bitmap.Config.ARGB_8888);
            File file=new File(dir,"frame-"+index+".png");
            try(java.io.OutputStream out=Files.newOutputStream(file.toPath(),java.nio.file.StandardOpenOption.CREATE_NEW)){
                if(!bmp.compress(android.graphics.Bitmap.CompressFormat.PNG,100,out))return;
            }finally{bmp.recycle();}
            System.out.println("QueuePreview "+index+" "+file.length());
        }catch(Exception|LinkageError e){System.out.println("NoPreview "+index+" "+e.getClass().getSimpleName());}
    }
    private static Method method(String name,Class<?>... args) throws Exception {
        Method m=MainActivity.class.getDeclaredMethod(name,args);
        m.setAccessible(true);
        return m;
    }
    private static void receive(ImageReader reader){
        try(Image frame=reader.acquireLatestImage()){
            if(frame==null)return;
            Image.Plane plane=frame.getPlanes()[0];
            ByteBuffer data=plane.getBuffer();
            int first=-1,colors=0,changes=0;
            for(int y=0;y<18;y++) for(int x=0;x<32;x++){
                int pos=(2*y+1)*frame.getHeight()/36*plane.getRowStride()+
                    (2*x+1)*frame.getWidth()/64*plane.getPixelStride();
                if(pos+2>=data.limit())continue;
                int rgb=(data.get(pos)&255)<<16|(data.get(pos+1)&255)<<8|(data.get(pos+2)&255);
                if(first<0)first=rgb;
                colors|=rgb;changes|=rgb^first;
            }
            if(colors!=0)lit.incrementAndGet();
            if(changes!=0)varied.incrementAndGet();
            int index=images.incrementAndGet();
            variedNow=changes!=0;
            if(route){
                if(capture!=0){preview(frame,capture);capture=0;}
            }else{
                if(changes!=0 && varied.get()==1)preview(frame,1);
                if(index>1)preview(frame,index);
            }
        }
    }
    static void check(String[] args) throws Exception {
        String dir=args[0];
        final boolean fade=args.length==3 && args[2].equals("fade");
        final boolean blur=args.length==3 && args[2].equals("blur");
        route=args.length==3 && args[2].equals("prologue");
        previews=route || (args.length==3 && args[2].equals("frames"));
        final boolean bounded=previews || blur || fade || (args.length==3 && args[2].equals("inspect"));
        if(blur)android.system.Os.setenv("ORI_BLUR_PROBE","1",true);
        if(bounded && !route)android.system.Os.setenv("ORI_PASS_INPUTS","1",true);
        System.out.println("ProbePID "+android.os.Process.myPid());
        ParcelFileDescriptor[] fds=new ParcelFileDescriptor[Inputs.names.length];
        byte[][] bytes=new byte[8][];
        int[] extra=new int[Inputs.names.length-8];
        java.math.BigInteger selected=new java.math.BigInteger(args[1]);
        Arrays.fill(extra,-1);
        HandlerThread dispatch=new HandlerThread("Sample frames");
        dispatch.start();
        try(ImageReader queue=ImageReader.newInstance(1280,720,PixelFormat.RGBA_8888,4)){
            queue.setOnImageAvailableListener(SurfaceCheck::receive,new Handler(dispatch.getLooper()));
            for(int i=0;i<Inputs.names.length;i++){
                if(i>=8 && !selected.testBit(i-8))continue;
                File source=new File(dir,Inputs.names[i]);
                if(source.length()!=Inputs.sizes[i])throw new Exception("Size "+Inputs.names[i]);
                if(i<8 && i!=2 && i!=3)bytes[i]=Files.readAllBytes(source.toPath());
                else{
                    if(fade && Inputs.names[i].equals("level3")){
                        java.nio.file.Path temp=FadeProbe.copy(source.toPath(),new File(System.getenv("ORI_ARENA_CACHE_DIR")).toPath());
                        try{fds[i]=ParcelFileDescriptor.open(temp.toFile(),ParcelFileDescriptor.MODE_READ_ONLY);}
                        finally{Files.delete(temp);}
                        System.out.println("Isolated title fade probe");
                    }else fds[i]=ParcelFileDescriptor.open(source,ParcelFileDescriptor.MODE_READ_ONLY);
                    if(i>=8)extra[i-8]=fds[i].getFd();
                }
            }
            if(!Boolean.TRUE.equals(method("attachDisplay",Surface.class,int[].class).invoke(null,queue.getSurface(),extra)))
                throw new Exception("Surface setup failed");
            Handler observer=new Handler(dispatch.getLooper());
            observer.postDelayed(new Runnable(){
                private int postCaptures;
                public void run(){
                    try{
                        long snapshot=(Long)method("loadingProgress").invoke(null);
                        String progress="Progress "+(snapshot&0xffffffffL)+" "+(snapshot>>>32)+" "+images.get()+" "+lit.get()+" "+varied.get();
                        long[] memory=(long[])method("graphicsMemory").invoke(null);
                        progress+=" pss="+android.os.Debug.getPss()+" gpu="+Arrays.toString(memory);
                        System.out.println(progress);
                        android.util.Log.i("OriSurface",progress);
                        System.out.flush();
                        int frame=(int)snapshot;
                        if(route){
                            advance(observer,frame,memory);
                            if(skipFrame>=0 && frame-skipFrame>=100 && postCaptures<5 &&
                                frame-skipFrame>=100+postCaptures*160 && capture==0)capture=10008+postCaptures++;
                            if(frame>=8000 && skipFrame<0)throw new IllegalStateException("Prologue route incomplete");
                        }
                        if(bounded && (route ? skipFrame>=0 && frame-skipFrame>=900 : frame>=6050)){
                            String limit="Bounded "+(snapshot&0xffffffffL)+" "+(snapshot>>>32);
                            String counts="Samples "+images.get()+" "+lit.get()+" "+varied.get();
                            android.util.Log.i("OriSurface",limit);
                            android.util.Log.i("OriSurface",counts);
                            System.out.println(limit);
                            System.out.println(counts);
                            System.out.flush();
                            System.exit(0);
                            return;
                        }
                        observer.postDelayed(this,route && frame>=5400 ? 1500 : bounded ? 3000 : 10000);
                    }catch(Exception e){System.err.println(e);if(route)System.exit(2);}
                }
            },10000);
            try{
                Object result=method("boot",byte[].class,byte[].class,int.class,int.class,byte[].class,byte[][].class)
                    .invoke(null,bytes[0],bytes[1],fds[2].getFd(),fds[3].getFd(),bytes[4],new byte[][]{bytes[5],bytes[6],bytes[7]});
                Thread.sleep(180);
                System.out.println("GPU "+method("gpuStatus").invoke(null));
                System.out.println("Frames "+Arrays.toString((long[])method("counts").invoke(null)));
                System.out.println("ARM64 "+result);
                System.out.println("Samples "+images.get()+" "+lit.get()+" "+varied.get());
            }finally{method("closeDisplay").invoke(null);}
        } finally{
            for(ParcelFileDescriptor fd:fds)if(fd!=null)fd.close();
            dispatch.quitSafely();
        }
    }
    public static void main(String[] args)throws Exception{
        AtomicInteger status=new AtomicInteger(1);
        Thread runner=new Thread(null,()->{
            try{check(args);status.set(0);}catch(Throwable e){e.printStackTrace();}
        },"Unity ARM64",16777216);
        runner.start();runner.join();
        System.exit(status.get());
    }
}

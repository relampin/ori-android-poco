package com.poiopro.orinative;

// One owner per touch, physical key or joystick axis. Only the first press
// and last release of a shared key reach the game.
final class PadState {
    interface Sink { void change(int vk,boolean down,int ms); }
    static final int LEFT=1,UP=2,RIGHT=4,DOWN=8,SPACE=16,ENTER=32,ESC=64,SHIFT=128,
            E=256,Q=512,CTRL=1024,TAB=2048;
    static final int[] keys={37,38,39,40,32,13,27,16,69,81,17,9};
    private static final int[] wasd={65,87,68,83};
    private final int[] slots=new int[33],held=new int[256],physical=new int[320];
    private final Sink sink;
    private boolean letters;
    PadState(Sink s){sink=s;}
    boolean letters(){return letters;}
    static int direction(float x,float y){
        if(x*x+y*y<0.04f)return 0;
        int m=0;
        if(Math.abs(x)>0.45f*Math.abs(y))m|=x<0?LEFT:RIGHT;
        if(Math.abs(y)>0.45f*Math.abs(x))m|=y<0?UP:DOWN;
        return m;
    }
    private void change(int vk,boolean press,int ms){
        if(press){
            if(held[vk]++==0)sink.change(vk,true,ms);
        }else if(held[vk]>0 && --held[vk]==0)sink.change(vk,false,ms);
    }
    void set(int slot,int bits,int ms){
        if(slot<0 || slot>=slots.length)return;
        int changed=slots[slot]^bits;
        slots[slot]=bits;
        if(changed==0)return;
        // A rapid reversal must release the old direction before engaging its opposite.
        for(int pass=0;pass<2;pass++)for(int i=0;i<keys.length;i++){
            int bit=1<<i;
            boolean press=(bits&bit)!=0;
            if((changed&bit)!=0 && press==(pass==1))change(i<4 && letters?wasd[i]:keys[i],press,ms);
        }
    }
    void toggle(int ms){
        int[] saved=slots.clone();
        for(int i=0;i<slots.length;i++)set(i,saved[i]&~15,ms);
        letters=!letters;
        for(int i=0;i<slots.length;i++)set(i,saved[i],ms);
    }
    void hardware(int code,int vk,boolean press,int ms){
        if(code<0 || code>=physical.length || vk<=0 || vk>=256)return;
        if(press && physical[code]==0){
            physical[code]=vk;change(vk,true,ms);
        }else if(!press && physical[code]!=0){
            change(physical[code],false,ms);physical[code]=0;
        }
    }
    void cancelTouch(int ms){for(int i=0;i<32;i++)set(i,0,ms);}
    void reset(int ms){
        cancelTouch(ms);
        set(32,0,ms);
        for(int n=0;n<physical.length;n++)if(physical[n]!=0)hardware(n,physical[n],false,ms);
    }
    int active(){
        int mask=0;
        for(int bits:slots)mask|=bits;
        return mask;
    }
}

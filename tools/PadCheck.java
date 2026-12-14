package com.poiopro.orinative;

import static com.poiopro.orinative.PadState.*;

public final class PadCheck {
    public static void main(String[] args){
        StringBuilder s=new StringBuilder();
        PadState pad=new PadState((vk,press,ms)->s.append(press?"+":"-").append(vk));
        assert direction(0,0)==0 && direction(-.08f,.12f)==0;
        assert direction(-1,.1f)==LEFT && direction(.1f,1)==DOWN;
        assert direction(.7f,-.8f)==(UP|RIGHT);
        pad.set(0,RIGHT,1);
        pad.set(1,SPACE,2);
        pad.set(1,SPACE,3);
        pad.set(7,SPACE,4);
        pad.set(1,0,5);
        assert s.toString().equals("+39+32") && pad.active()==(RIGHT|SPACE);
        pad.toggle(6);
        pad.set(0,LEFT,7);
        pad.cancelTouch(8);
        assert s.toString().equals("+39+32-39+68-68+65-65-32") && pad.active()==0;
        System.out.println("Two fingers, duplicate contacts, slide, release, WASD switch and directions passed");
        s.setLength(0);
        pad.set(32,RIGHT|UP,9);
        pad.hardware(32,68,true,10);
        pad.hardware(32,68,true,11);
        pad.set(32,0,12);
        pad.set(0,ENTER,13);
        pad.set(31,ESC,14);
        pad.set(-1,SPACE,15);
        pad.set(33,SPACE,16);
        pad.reset(17);
        pad.reset(18);
        assert s.toString().equals("+87+68-87+13+27-13-27-68");
        assert pad.active()==0;
        System.out.println("Shared gamepad and keyboard keys, reset on focus loss and invalid touch IDs passed");
    }
}

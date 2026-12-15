package com.poiopro.orinative;

import java.lang.ref.WeakReference;

// The activity can be recreated while inputs are verified on the Unity thread.
// Publish a new generation even if SurfaceView reuses its Java Surface object.
final class StartupDisplay<T> {
    private WeakReference<T> owner=new WeakReference<>(null);
    private long generation;
    synchronized void created(T activity){
        owner=new WeakReference<>(activity);
        generation++;
    }
    synchronized void destroyed(T activity){
        if(owner.get()==activity){
            owner.clear();
            generation++;
        }
    }
    synchronized long ticket(T activity){
        return owner.get()==activity ? generation : -1;
    }
    synchronized boolean valid(T activity,long ticket){
        return ticket>=0 && generation==ticket && owner.get()==activity;
    }
    synchronized T current(){return owner.get();}
}

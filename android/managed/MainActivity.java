package com.poiopro.orinative;

import android.app.Activity;
import android.content.*;
import android.graphics.*;
import android.net.Uri;
import android.os.*;
import android.util.Log;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.math.BigInteger;
import java.security.MessageDigest;
import java.util.*;

public final class MainActivity extends Activity {
    private String release;
    static {
        // Align the application with the read-only CLI profile before DXVK is loaded.
        try {
            android.system.Os.setenv("DXVK_STATE_CACHE","0",true);
            android.system.Os.setenv("DXVK_LOG_PATH","none",true);
        } catch(android.system.ErrnoException e){throw new IllegalStateException(e);}
        System.loadLibrary("boot");
        System.loadLibrary("dxandroid");
    }
    private static native String boot(byte[] exe,byte[] unity,int game,int meta,byte[] settings,byte[][] libraries);
    private static native String gpuStatus();
    private static native void pointer(int x,int y,int action,int ms);
    private static native void key(int vk,boolean down,int ms);
    private static native int openProfile(String path);
    private static native long profileStatus();
    private static native void soundSession(boolean enabled);
    private static native void soundFocus(boolean enabled);
    private static native long soundFrames();
    private static native boolean soundCheck(int start,int end);
    private static native boolean loadEffects(byte[] pcm);
    private boolean effectsReady;
    private int nextEffect;
    private boolean prepareEffects(){
        int[] ends=Inputs.effectEnds;
        File dir=getExternalFilesDir(null);
        if(dir==null || ends.length!=7)return false;
        int last=0;
        for(int end:ends){
            if(end<=last || end>262144 || end-last>96000)return false;
            last=end;
        }
        File file=new File(dir,Inputs.effectFile);
        if(file.length()!=4*last)return false;
        try(DataInputStream in=new DataInputStream(new FileInputStream(file))){
            byte[] bytes=new byte[last*4];
            in.readFully(bytes);
            if(in.read()!=-1)return false;
            byte[] hash=MessageDigest.getInstance("SHA-256").digest(bytes);
            return Inputs.effectHash.equals(String.format(Locale.ROOT,"%064x",new BigInteger(1,hash)))
                    && loadEffects(bytes);
        }catch(Exception e){
            Log.w(TAG,"Teste dos efeitos indisponível",e);
            return false;
        }
    }
    private volatile boolean sessionReady;
    private boolean testingSound;
    private void trySound(){
        if(!sessionReady){
            Toast.makeText(this,"Aguarde a verificação dos arquivos.",Toast.LENGTH_SHORT).show();
            return;
        }
        if(testingSound)return;
        testingSound=true;
        final int i=effectsReady?nextEffect:-1;
        final int start=i<=0?0:Inputs.effectEnds[i-1];
        final int end=i<0?0:Inputs.effectEnds[i];
        final String test=i<0?"Clique de teste":"Efeito de teste "+(i+1)+" de "+Inputs.effectEnds.length;
        new Thread(()->{
            boolean sent=soundCheck(start,end);
            runOnUiThread(()->{
                testingSound=false;
                if(sent && i>=0)nextEffect=(i+1)%Inputs.effectEnds.length;
                if(!isDestroyed() && sessionReady)Toast.makeText(this,sent?test+" enviado ao Android":"Saída de áudio indisponível",Toast.LENGTH_SHORT).show();
            });
        },"Sound check").start();
    }
    private int prepareProfile() throws IOException {
        File dir=new File(getFilesDir(),"ori-profile-v1");
        try{
            android.system.Os.mkdir(dir.getAbsolutePath(),0700);
        }catch(android.system.ErrnoException e){
            if(e.errno!=android.system.OsConstants.EEXIST)throw new IOException("Não foi possível criar a pasta de saves.",e);
        }
        int result=openProfile(dir.getAbsolutePath());
        if(result<0)throw new IOException(result==-1?
            "Nenhuma cópia válida do perfil. Os arquivos foram preservados.":
            "Não foi possível abrir o perfil com segurança. Os arquivos foram preservados.");
        return result;
    }
    private GamePad pad;
    private ScrollView scroll;
    private boolean playing(){return pad!=null && started && summary==null && ready;}
    @Override public boolean dispatchKeyEvent(KeyEvent e){
        if(playing() && pad.hardware(e))return true;
        return super.dispatchKeyEvent(e);
    }
    @Override public boolean dispatchGenericMotionEvent(MotionEvent e){
        if(playing() && pad.joystick(e))return true;
        return super.dispatchGenericMotionEvent(e);
    }
    private void immersive(){
        getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY|View.SYSTEM_UI_FLAG_FULLSCREEN|
            View.SYSTEM_UI_FLAG_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_LAYOUT_STABLE|
            View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION|View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN);
    }
    @Override public void onWindowFocusChanged(boolean focus){
        super.onWindowFocusChanged(focus);
        soundFocus(focus);
        if(!focus && pad!=null)pad.release();
        if(focus && playing())immersive();
    }
    @Override protected void onResume(){
        super.onResume();
        soundFocus(hasWindowFocus());
    }
    @Override protected void onPause(){
        soundFocus(false);
        if(pad!=null)pad.release();
        super.onPause();
    }
    private static native String errorDetail();
    private static native int exceptionsHandled();
    private static native boolean attachDisplay(Surface screen,int[] files);
    private static native void closeDisplay();
    private static native long[] counts();
    private static native long loadingProgress();
    private static native void enablePreview();
    private static native void enableFullHD();
    private boolean fullHD;
    private static native long[] graphicsMemory();
    private static native boolean previewReady();
    private static native void previewDone(boolean hasColor);
    private static native boolean pgoTitleWaiting();
    private static native void resumePgoTitle(int tenths);
    private static native boolean replacePgoSurface(Surface next);
    private boolean coolTitle;
    private boolean screenRest;
    private long restGeneration;
    private boolean restSurfaceLost;
    private static boolean started;
    private static final StartupDisplay<MainActivity> displays=new StartupDisplay<>();
    private static volatile String summary;
    private static volatile int lastPixels=-1;
    private static volatile int maxPixels=-1;
    // Persist only numeric measurements. This thread never touches the UI.
    private void recordProgress(){
        File dir=getExternalFilesDir(null);
        if(dir==null)return;
        long start=SystemClock.elapsedRealtime();
        String name="ori-progress-"+release.split("-",2)[0]+"-"+System.currentTimeMillis()+"-"+android.os.Process.myPid()+".csv";
        File file=new File(dir,name);
        try{
            if(!file.createNewFile())return;
            try(BufferedWriter out=new BufferedWriter(new FileWriter(file))){
                out.write("elapsed_ms,frames,shaders,pss_kib,lit_samples,finished,vk_alloc_kib,vk_used_kib,vk_peak_kib,vk_released_kib,shader_cache_kib,requested_level,scene_read_kib,max_lit_samples,bc7_blocks,keys_consumed,profile_generation,audio_frames\n");
                for(int sample=0;sample<3600;sample++){
                    boolean end=summary!=null;
                    long value=loadingProgress();
                    long pss=Debug.getPss();
                    long[] mem=graphicsMemory();
                    long generation=profileStatus(),audio=soundFrames();
                    int last=lastPixels,high=maxPixels;
                    if(last>high)high=last;
                    out.write((SystemClock.elapsedRealtime()-start)+","+(value&0xffffffffL)+","+
                        (value>>>32)+","+pss+","+last+","+(end?1:0)+","+
                        mem[0]+","+mem[1]+","+mem[2]+","+mem[3]+","+mem[4]+","+mem[5]+","+mem[6]+","+high+","+mem[7]+","+mem[8]+","+generation+","+audio+"\n");
                    out.flush();
                    Log.i(TAG,"Runtime profile="+generation+" audio_frames="+audio);
                    Log.i(TAG,"Live "+(value&0xffffffffL)+" "+(value>>>32)+" "+pss+" "+mem[5]+" "+mem[7]+" "+mem[8]+" "+high);
                    if(end)return;
                    SystemClock.sleep(4000);
                }
            }
        }catch(IOException | SecurityException e){Log.w(TAG,"Registro local indispon\u00edvel",e);}
    }
    private static final String TAG="OriNative";
    private SurfaceView video;
    private TextView status,detail;
    private Button run,select;
    private LinearLayout panel;
    private boolean ready;
    private int dp(int v){return Math.round(getResources().getDisplayMetrics().density*v);}
    private TextView line(String text,int size,int color,int gap){
        TextView t=new TextView(this);
        t.setText(text);t.setTextSize(size);t.setTextColor(color);
        t.setPadding(0,dp(gap),0,0);t.setLineSpacing(dp(3),1);
        panel.addView(t,new LinearLayout.LayoutParams(-1,-2));return t;
    }
    private Button button(String caption){
        Button b=new Button(this);b.setText(caption);b.setAllCaps(false);
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,dp(56));
        p.topMargin=dp(10);panel.addView(b,p);return b;
    }
    private SharedPreferences files(){return getSharedPreferences("managed-inputs",MODE_PRIVATE);}
    private Uri location(int i) {
        if(Inputs.sizes[i]==0)return null;
        String key=Inputs.names[i];
        String path=files().getString(key,null);
        if(path!=null) return Uri.parse(path);
        File dir=getExternalFilesDir(null);
        File local=dir!=null?new File(dir,key):null;
        return local!=null && local.isFile()?Uri.fromFile(local):null;
    }
    private void refresh(){
        StringBuilder missing=new StringBuilder();
        for(int i=0;i<Inputs.names.length;i++) if(Inputs.sizes[i]!=0 && location(i)==null) missing.append("•  ").append(Inputs.names[i]).append("\n");
        detail.setText(missing.length()>0?"Arquivos ainda ausentes\n"+missing+
            "\nO Unity pode parar ao tentar ler um arquivo ausente.":"Arquivos selecionados. A leitura será verificada ao iniciar.");
        status.setText("Preparar a primeira cena");
        run.setEnabled(ready && !started);
    }
    // Only copy our bounded diagnostic thumbnails to the same area used for progress logs.
    private void collectProbes(int run){
        File root=getExternalFilesDir(null);
        if(root==null)return;
        File[] list=root.listFiles((dir,name)->name.matches("ori-pass-"+run+"-7000-[0-9]{1,3}\\.png"));
        if(list==null || list.length>16)return;
        int count=0;
        for(File source:list){
            File dest=new File(root,source.getName().replace("ori-pass-","ori-check-"));
            try{
                if(!source.isFile() || !source.equals(source.getCanonicalFile())
                        || source.length()<45 || source.length()>260000)continue;
                BitmapFactory.Options bounds=new BitmapFactory.Options();
                bounds.inJustDecodeBounds=true;
                BitmapFactory.decodeFile(source.getAbsolutePath(),bounds);
                if(bounds.outWidth!=320 || bounds.outHeight!=180 || !"image/png".equals(bounds.outMimeType))continue;
                if(!dest.createNewFile())continue;
                try(FileInputStream in=new FileInputStream(source);FileOutputStream out=new FileOutputStream(dest)){
                    byte[] buf=new byte[8192];
                    int n,total=0;
                    while((n=in.read(buf))>0){
                        if((total+=n)>260000)throw new IOException();
                        out.write(buf,0,n);
                    }
                }
                count++;
            }catch(IOException ignored){Log.w(TAG,"Falha ao salvar miniatura de diagnóstico");}
        }
        Log.i(TAG,"Probe copies "+count);
    }
    public void onCreate(Bundle state){
        super.onCreate(state);
        try {
            release=getPackageManager().getPackageInfo(getPackageName(),0).versionName;
        } catch(android.content.pm.PackageManager.NameNotFoundException e){
            throw new IllegalStateException(e);
        }
        // Only explicit PGO training sessions use a dim window. Leave Android settings alone.
        if(getIntent().getBooleanExtra("autocheck",false) &&
                ((release.endsWith("-pgo-train") && getIntent().getBooleanExtra("pgoTraining",false))
                || (release.endsWith("-pgo-use") && getIntent().getBooleanExtra("pgoCompare",false)))){
            WindowManager.LayoutParams params=getWindow().getAttributes();
            coolTitle=getIntent().getBooleanExtra("pgoCoolTitle",false);
            params.screenBrightness=coolTitle ? 0.015f : 0.06f;
            getWindow().setAttributes(params);
            Log.i(TAG,"PGO window brightness="+params.screenBrightness);
        }
        int probeRun=getIntent().getIntExtra("collectpasses",0);
        if(probeRun>0){
            collectProbes(probeRun);
            finish();
            return;
        }
        getWindow().setStatusBarColor(0xff08181f);
        FrameLayout root=new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        scroll=new ScrollView(this);scroll.setBackgroundColor(0xff08181f);
        panel=new LinearLayout(this);panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(22),dp(34),dp(22),dp(26));scroll.addView(panel);
        line("ANDROID ARM64   /   "+release,12,0xff79d7c6,10).setTypeface(Typeface.MONOSPACE);
        line("Ori and the Will of the Wisps",23,Color.WHITE,10).setTypeface(Typeface.DEFAULT_BOLD);
        line("Saída do Unity   ·   Direct3D 11 → Vulkan",14,0xffbacfd4,16);
        video=new SurfaceView(this);
        root.addView(video,new FrameLayout.LayoutParams(-1,-1,Gravity.CENTER));
        fullHD = getIntent().getBooleanExtra("fullhd",false)
                && "duchamp".equals(android.os.Build.DEVICE)
                && "2311DRK48I".equals(android.os.Build.MODEL);
        screenRest=Build.VERSION.SDK_INT>=34 && fullHD && coolTitle
                && "0.20.57-pgo-use".equals(release)
                && getIntent().getBooleanExtra("pgoScreenRest",false)
                && !getIntent().getBooleanExtra("startupPresent",false);
        if(screenRest)
            video.setSurfaceLifecycle(SurfaceView.SURFACE_LIFECYCLE_FOLLOWS_ATTACHMENT);
        video.getHolder().setFixedSize(fullHD ? 1920 : 1280,fullHD ? 1080 : 720);
        root.addOnLayoutChangeListener((view,l,t,r,b,ol,ot,or,ob)->{
            int width=r-l,height=b-t;
            int scale=Math.min(width/16,height/9);
            FrameLayout.LayoutParams params=(FrameLayout.LayoutParams)video.getLayoutParams();
            if(scale>0 && (params.width!=16*scale || params.height!=9*scale)){
                params.width=scale*16;params.height=scale*9;video.setLayoutParams(params);
            }
        });
        pad=new GamePad(this,video,MainActivity::key,MainActivity::pointer);
        if(fullHD)pad.setFullHD();
        pad.testSound=this::trySound;
        pad.setVisibility(View.GONE);
        root.addView(pad,new FrameLayout.LayoutParams(-1,-1));
        root.addView(scroll,new FrameLayout.LayoutParams(-1,-1));
        status=line("Preparando a tela…",19,0xff86e7ce,18);
        status.setTypeface(Typeface.DEFAULT_BOLD);
        detail=line("",15,0xffd8e9ef,10);
        run=button("Iniciar Unity");run.setEnabled(false);run.setOnClickListener(v->startRuntime());
        select=button("Selecionar arquivos");select.setOnClickListener(v->
            startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT).setType("*/*")
            .putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true).addCategory(Intent.CATEGORY_OPENABLE)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION|Intent.FLAG_GRANT_PERSISTABLE_URI_PERMISSION),17));
        line("O app abre os arquivos da versão 5845748 somente para leitura. O perfil é salvo na pasta privada do app. Desinstalar o app ou limpar os dados remove o perfil. As medições de tempo, quadros e memória ficam na pasta do app.",13,0xffa5bec8,12);
        video.getHolder().addCallback(new SurfaceHolder.Callback(){
            public void surfaceCreated(SurfaceHolder h){displays.created(MainActivity.this);}
            public void surfaceDestroyed(SurfaceHolder h){
                if(screenRest && restGeneration!=0){
                    restSurfaceLost=true;
                    Log.i(TAG,"ScreenSwap lost surface="+restGeneration);
                }
                displays.destroyed(MainActivity.this);
                pad.release();ready=false;run.setEnabled(false);
            }
            public void surfaceChanged(SurfaceHolder h,int f,int w,int height){
                ready=true;
                if(started){if(summary!=null) showReport();return;}
                refresh();
                if(getIntent().getBooleanExtra("autocheck",false) || location(8)!=null) startRuntime();
            }
        });
        setContentView(root);
    }
    // Keep the same descriptor from verification through the read-only mapping.
    private final class Input implements Closeable {
        ParcelFileDescriptor fd;
        FileInputStream stream;
        byte[] data;
        Input(Uri uri,int index) throws Exception {
            if(uri==null) throw new IOException("Falta "+Inputs.names[index]);
            fd=getContentResolver().openFileDescriptor(uri,"r");
            if(fd==null) throw new IOException("Não foi possível abrir o arquivo.");
            stream=new ParcelFileDescriptor.AutoCloseInputStream(fd);
            try{
                MessageDigest digest=MessageDigest.getInstance("SHA-256");
                boolean bytes=index>=0 && index<8 && index!=2 && index!=3;
                if(bytes) data=new byte[Inputs.sizes[index]];
                byte[] buf=new byte[65536];int total=0;
                int limit=0;
                if(index>=0) limit=Inputs.sizes[index];
                else for(int size:Inputs.sizes) limit=Math.max(limit,size);
                for(int n;(n=stream.read(buf))>0;){
                    if(total>limit-n)
                        throw new IOException("Tamanho incompatível.");
                    digest.update(buf,0,n);
                    if(bytes) System.arraycopy(buf,0,data,total,n);
                    total+=n;
                }
                String sha=String.format(Locale.ROOT,"%064x",new BigInteger(1,digest.digest()));
                if(index<0){
                    int selected=Arrays.asList(Inputs.hashes).indexOf(sha);
                    if(selected<0) throw new IOException("Arquivo incompatível com esta versão.");
                    getContentResolver().takePersistableUriPermission(uri,Intent.FLAG_GRANT_READ_URI_PERMISSION);
                    files().edit().putString(Inputs.names[selected],uri.toString()).apply();
                }else if(total!=Inputs.sizes[index] || !sha.equals(Inputs.hashes[index])){
                    throw new IOException("Versão diferente em "+Inputs.names[index]);
                }
            }catch(Exception e){close();throw e;}
        }
        public void close() throws IOException{stream.close();}
    }
    protected void onActivityResult(int code,int result,Intent intent){
        super.onActivityResult(code,result,intent);
        if(code!=17 || result!=RESULT_OK || intent==null)return;
        ArrayList<Uri> all=new ArrayList<>();ClipData clip=intent.getClipData();
        if(clip!=null) for(int i=0;i<clip.getItemCount();i++) all.add(clip.getItemAt(i).getUri());
        else if(intent.getData()!=null) all.add(intent.getData());
        run.setEnabled(false);select.setEnabled(false);status.setText("Conferindo os arquivos…");
        new Thread(()->{
            int loaded=0;
            for(Uri uri:all) try(Input in=new Input(uri,-1)){loaded++;}catch(Exception ignored){}
            final int count=loaded;
            runOnUiThread(()->{
                refresh();select.setEnabled(true);
                status.setText(count+" de "+all.size()+" arquivos compatíveis");
                if(started) detail.append("\n\nPara reiniciar o Unity, execute Testar no Poco.cmd no computador.");
            });
        }).start();
    }
    private void startRuntime(){
        final long ticket=displays.ticket(this);
        if(!ready || started || ticket<0 || isDestroyed() || isFinishing())return;
        started=true;run.setVisibility(View.GONE);select.setEnabled(false);
        immersive();
        scroll.setVisibility(View.GONE);
        pad.progress("Verificando arquivos e perfil…");
        pad.setVisibility(View.VISIBLE);
        video.setKeepScreenOn(true);status.setText("Iniciando o Unity…");
        detail.setText("Verificando a instalação e preparando os shaders.");
        new Thread(null,()->{
            Input[] opened=new Input[Inputs.names.length];boolean attached=false;
            boolean retry=false;
            try{
                int[] descriptors=new int[Inputs.names.length-8];
                Arrays.fill(descriptors,-1);
                for(int i=0;i<Inputs.names.length;i++){
                    if(!displays.valid(this,ticket)){retry=true;return;}
                    Uri uri=location(i);
                    if(i>=8 && uri==null)continue;
                    opened[i]=new Input(uri,i);
                    if(i>=8) descriptors[i-8]=opened[i].fd.getFd();
                }
                Surface surface=video.getHolder().getSurface();
                if(!displays.valid(this,ticket)){retry=true;return;}
                if(surface==null || !surface.isValid()){
                    retry=true;return;
                }
                attached=attachDisplay(surface,descriptors);
                if(!displays.valid(this,ticket) || !surface.isValid()){retry=true;return;}
                if(!attached)throw new IOException("Falha ao preparar a superfície ou os arquivos.");
                try{
                    if(fullHD){
                        android.system.Os.setenv("ORI_FHD","1",true);
                        if(getIntent().getBooleanExtra("pool8",false))
                            android.system.Os.setenv("ORI_FHD_POOL8","1",true);
                        enableFullHD();
                    }
                    boolean testedPoco = "duchamp".equals(android.os.Build.DEVICE)
                            && "2311DRK48I".equals(android.os.Build.MODEL);
                    boolean steady = testedPoco && !fullHD
                            && !getIntent().hasExtra("nativejobs")
                            && !getIntent().getBooleanExtra("autocheck",false)
                            && !getIntent().getBooleanExtra("workercost",false)
                            && getIntent().getBooleanExtra("duoplay",true);
                    boolean reuse = getIntent().getBooleanExtra("reusepresent",steady);
                    if(getIntent().getBooleanExtra("pool16",testedPoco))
                        android.system.Os.setenv("ORI_POOL16","1",true);
                    if(testedPoco && getIntent().getBooleanExtra("presentbench",false))
                        android.system.Os.setenv("ORI_PRESENT_BENCH","1",true);
                    else if(testedPoco && reuse)
                        android.system.Os.setenv("ORI_PRESENT_REUSE","1",true);
                    if(getIntent().getBooleanExtra("presentprobe",false))
                        android.system.Os.setenv("ORI_PRESENT_PROBE","1",true);
                    if(getIntent().getBooleanExtra("logbig",false))
                        android.system.Os.setenv("ORI_LOG_BIG","1",true);
                    if(getIntent().getBooleanExtra("rcpcbench",false))
                        android.system.Os.setenv("ORI_RCPC_BENCH","1",true);
                    else if(testedPoco && getIntent().getBooleanExtra("rcpcplay",true))
                        android.system.Os.setenv("ORI_RCPC_PLAY","1",true);
                    String nativeJobs=steady?"logicsteady":getIntent().getStringExtra("nativejobs");
                    // Explicit, uninstrumented task-0 crossover. The normal launcher
                    // and the other experimental modes stay restricted to 720p.
                    boolean paired = testedPoco && release.equals("0.20.57-pgo-use")
                            && getIntent().getBooleanExtra("pgoCompare",false)
                            && getIntent().getBooleanExtra("autocheck",false)
                            && "logicsteady".equals(nativeJobs) && reuse
                            && "base".equals(getIntent().getStringExtra("resources"))
                            && "wide".equals(getIntent().getStringExtra("logicbatch"))
                            && getIntent().getBooleanExtra("pool16",true)
                            && (!fullHD || getIntent().getBooleanExtra("pool8",false))
                            && !getIntent().getBooleanExtra("workercost",false)
                            && !getIntent().getBooleanExtra("resourcetiming",false)
                            && !getIntent().getBooleanExtra("streamhints",false)
                            && !getIntent().getBooleanExtra("logbig",false)
                            && !getIntent().getBooleanExtra("pgoTraining",false);
                    android.system.Os.unsetenv("ORI_PGO_COMPARE");
                    android.system.Os.unsetenv("ORI_PGO_SCREEN_REST");
                    android.system.Os.unsetenv("ORI_STARTUP_PRESENT");
                    android.system.Os.unsetenv("ORI_STREAM_HINTS");
                    android.system.Os.unsetenv("ORI_RESOURCES");
                    android.system.Os.unsetenv("ORI_RESOURCE_TIMING");
                    android.system.Os.unsetenv("ORI_LOGIC_BATCH");
                    if(testedPoco && !fullHD && getIntent().getBooleanExtra("streamhints",false)
                            && ("logicrenderplay".equals(nativeJobs) || "logicrender".equals(nativeJobs)
                                || "logicnative".equals(nativeJobs) || "logicnativeplay".equals(nativeJobs)))
                        android.system.Os.setenv("ORI_STREAM_HINTS","1",true);
                    android.system.Os.unsetenv("ORI_LOGIC");
                    android.system.Os.unsetenv("ORI_SPLIT");
                    if(testedPoco && !fullHD && ("split".equals(nativeJobs)
                            || "splitcost".equals(nativeJobs) || "splitorder".equals(nativeJobs))
                            && getIntent().getBooleanExtra("reusepresent",false)
                            && getIntent().getBooleanExtra("rcpcplay",true)
                            && !getIntent().getBooleanExtra("workercost",false)
                            && !getIntent().getBooleanExtra("parallelbc7",false)
                            && !getIntent().getBooleanExtra("inspectactor",false)
                            && !getIntent().getBooleanExtra("inspectpasses",false)
                            && !getIntent().getBooleanExtra("samplecpu",false)
                            && !getIntent().getBooleanExtra("presentbench",false)
                            && !getIntent().getBooleanExtra("presentprobe",false)
                            && !getIntent().getBooleanExtra("rcpcbench",false))
                        android.system.Os.setenv("ORI_SPLIT",nativeJobs,true);
                    else if(testedPoco && (!fullHD || paired) && ("logic330".equals(nativeJobs) || "logic426".equals(nativeJobs)
                            || (("logic610".equals(nativeJobs) || "logicpair".equals(nativeJobs)
                                || "logicblock".equals(nativeJobs) || "logicscan".equals(nativeJobs)
                                || "logicduo".equals(nativeJobs)
                                || "logictrio".equals(nativeJobs) || "logicduoplay".equals(nativeJobs)
                                || "logictrioplay".equals(nativeJobs) || "logicsteady".equals(nativeJobs)
                                || "logicrender".equals(nativeJobs) || "logicrenderplay".equals(nativeJobs)
                                || "logiclanes".equals(nativeJobs)
                                || "logicnative".equals(nativeJobs) || "logicnativeplay".equals(nativeJobs)
                                || "logicwide".equals(nativeJobs) || "logicwideplay".equals(nativeJobs)
                                || "logicmain".equals(nativeJobs) || "logicmainplay".equals(nativeJobs)) && reuse
                                && getIntent().getBooleanExtra("rcpcplay",true)
                                && !getIntent().getBooleanExtra("parallelbc7",false)))
                            && !getIntent().getBooleanExtra("inspectactor",false)
                            && !getIntent().getBooleanExtra("inspectpasses",false)
                            && !getIntent().getBooleanExtra("samplecpu",false)
                            && !getIntent().getBooleanExtra("presentbench",false)
                            && !getIntent().getBooleanExtra("presentprobe",false)
                            && !getIntent().getBooleanExtra("rcpcbench",false)){
                        android.system.Os.setenv("ORI_LOGIC",nativeJobs,true);
                        if(paired){
                            android.system.Os.setenv("ORI_PGO_COMPARE","1",true);
                            if(screenRest)android.system.Os.setenv("ORI_PGO_SCREEN_REST","1",true);
                            if(fullHD && coolTitle && getIntent().getBooleanExtra("startupPresent",false))
                                android.system.Os.setenv("ORI_STARTUP_PRESENT","1",true);
                        }
                        String resources=getIntent().getStringExtra("resources");
                        if("logicsteady".equals(nativeJobs) && getIntent().getBooleanExtra("autocheck",false)
                                && !getIntent().getBooleanExtra("workercost",false)
                                && !getIntent().getBooleanExtra("streamhints",false)
                                && ("base".equals(resources) || "read".equals(resources)
                                    || "bc7".equals(resources) || "both".equals(resources))){
                            android.system.Os.setenv("ORI_RESOURCES",resources,true);
                            String batch=getIntent().getStringExtra("logicbatch");
                            if("base".equals(resources) && ("wide".equals(batch) || "wide330".equals(batch)
                                    || ("compare".equals(batch) && getIntent().getBooleanExtra("resourcetiming",false))))
                                android.system.Os.setenv("ORI_LOGIC_BATCH",batch,true);
                            if(getIntent().getBooleanExtra("resourcetiming",false))
                                android.system.Os.setenv("ORI_RESOURCE_TIMING","1",true);
                        }
                        if(getIntent().getBooleanExtra("workercost",false))
                            android.system.Os.setenv("ORI_WORKER_COST","1",true);
                    }
                    else if(testedPoco && !fullHD && "dual".equals(nativeJobs)
                            && !getIntent().getBooleanExtra("inspectactor",false)
                            && !getIntent().getBooleanExtra("inspectpasses",false)
                            && !getIntent().getBooleanExtra("samplecpu",false)
                            && !getIntent().getBooleanExtra("presentbench",false)
                            && !getIntent().getBooleanExtra("presentprobe",false)
                            && !getIntent().getBooleanExtra("rcpcbench",false))
                        android.system.Os.setenv("ORI_DUAL_TRIAL","1",true);
                    else if(testedPoco && !fullHD && ("copy".equals(nativeJobs) || "textures".equals(nativeJobs))
                            && !getIntent().getBooleanExtra("samplecpu",false)
                            && !getIntent().getBooleanExtra("presentbench",false)
                            && !getIntent().getBooleanExtra("rcpcbench",false))
                        android.system.Os.setenv("ORI_NATIVE_JOBS",nativeJobs,true);
                    else if(testedPoco && !fullHD && getIntent().getBooleanExtra("workercost",false))
                        android.system.Os.setenv("ORI_WORKER_COST","1",true);
                    else if(testedPoco && !fullHD && getIntent().getBooleanExtra("parallelbc7",false))
                        android.system.Os.setenv("ORI_PARALLEL_BC7","1",true);
                    if(getIntent().getBooleanExtra("samplecpu",false))
                        android.system.Os.setenv("ORI_SAMPLE_CPU","1",true);
                    if(getIntent().getBooleanExtra("inspectactor",false))
                        android.system.Os.setenv("ORI_ACTOR_DRAW","1",true);
                    if(getIntent().getBooleanExtra("inspectpasses",false)){
                        android.system.Os.setenv("ORI_PASS_INPUTS","1",true);
                        File folder=getExternalFilesDir(null);
                        if(folder!=null)android.system.Os.setenv("ORI_TARGET_DIR",folder.getAbsolutePath(),true);
                    }
                    if(getIntent().getBooleanExtra("pgoTraining",false)){
                        File training=getExternalFilesDir(null);
                        if(training!=null)android.system.Os.setenv("ORI_PGO_DIR",training.getAbsolutePath(),true);
                    }
                    if(coolTitle)android.system.Os.setenv("ORI_PGO_COOL_TITLE","1",true);
                    File cache=getCacheDir();
                    if(cache!=null && cache.getUsableSpace()>(8L<<30)){
                        android.system.Os.setenv("ORI_SHADER_CACHE_DIR",cache.getAbsolutePath(),true);
                        android.system.Os.setenv("ORI_ARENA_CACHE_DIR",cache.getAbsolutePath(),true);
                    }
                }catch(android.system.ErrnoException e){
                    Log.w(TAG,"Sem cache temporário",e);
                }
                int profile=prepareProfile();
                Log.i(TAG,"Profile start="+profile+" generation="+profileStatus());
                if(profile==2)runOnUiThread(()->Toast.makeText(this,"Perfil recuperado da cópia anterior.",Toast.LENGTH_LONG).show());
                effectsReady=prepareEffects();
                Log.i(TAG,"Effect previews="+(effectsReady?Inputs.effectEnds.length:0));
                soundSession(true);
                sessionReady=true;
                enablePreview();
                video.post(()->sampleFrame(0));
                video.post(this::showProgress);
                Thread recorder=new Thread(this::recordProgress,"OriMetrics");
                recorder.setDaemon(true);
                recorder.start();
                String result=boot(opened[0].data,opened[1].data,opened[2].fd.getFd(),opened[3].fd.getFd(),
                    opened[4].data,new byte[][]{opened[5].data,opened[6].data,opened[7].data});
                long[] stats=counts();
                Log.i(TAG,"GPU "+gpuStatus());
                Log.i(TAG,"Frames "+Arrays.toString(stats));
                Log.i(TAG,"Resumed "+exceptionsHandled());
                String[] values=result.split("[|]");
                StringJoiner missing=new StringJoiner(", ");
                for(int i=0;i<descriptors.length;i++)
                    if(Inputs.sizes[8+i]>0 && (stats[4+i/63]&(1L<<(i%63)))!=0 && descriptors[i]<0) missing.add(Inputs.names[8+i]);
                String why=values.length>3?values[1]+" ("+values[3]+")":result;
                if(values.length>1 && values[1].equals("exception requires unwind")){
                    String detail=errorDetail();
                    if(!detail.isEmpty()) why=detail;
                    Log.i(TAG,"Exception "+why);
                }
                if(values.length>1 && values[1].equals("recursive missing resource")){
                    int index=Integer.decode(values[3]);
                    why="O Unity repetiu a busca por "+Inputs.names[8+index]+". O teste parou para evitar uma falha de pilha.";
                }
                if(values.length>1 && values[1].equals("scene data unavailable"))
                    why="O Unity pediu a cena seguinte. Selecione os arquivos indicados e reinicie o teste.";
                if(missing.length()>0) Log.i(TAG,"Missing "+missing);
                Log.i(TAG,"ARM64 "+result);
                summary=(stats[5]>0?"O Unity leu level0. ":"")+
                    (stats[0]==0?"Nenhum quadro apresentado.":(stats[0]==1?"Um quadro apresentado.":stats[0]+" quadros apresentados."))+"\n"+
                    stats[1]+" chamadas de desenho   \u00b7   "+stats[2]+" shaders   \u00b7   "+stats[3]+" falhas\n\n"+
                    (missing.length()>0?"Arquivos solicitados e ausentes em oriwotw_Data\n"+missing+"\n\n":"")+
                    "Parada do Unity \u2014 "+why;
            } catch(Exception e){
                Log.e(TAG,"Input failure",e);
                summary="Não foi possível concluir a inicialização. "+e.getMessage();
            } finally {
                if(sessionReady){
                    sessionReady=false;
                    soundSession(false);
                }
                if(attached)closeDisplay();
                for(Input item:opened)if(item!=null)try{item.close();}catch(IOException ignored){}
                if(retry){
                    Log.i(TAG,"Startup display replaced before boot");
                    // All old descriptors and mappings have been released before a new owner may start.
                    runOnUiThread(()->{
                        started=false;
                        MainActivity current=displays.current();
                        if(current!=null && current.ready && current.video.getHolder().getSurface().isValid()){
                            current.refresh();
                            current.startRuntime();
                        }
                    });
                }else runOnUiThread(this::showReport);
            }
        },"Unity ARM64",16777216).start();
    }
    private void showReport(){
        pad.release();
        pad.setVisibility(View.GONE);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_VISIBLE);
        scroll.setVisibility(View.VISIBLE);
        video.setKeepScreenOn(false);select.setEnabled(true);run.setVisibility(View.GONE);
        status.setText(summary.contains("Arquivos solicitados")?"Aguardando arquivos da cena":"Resultado do diagnóstico");
        detail.setText(summary);
    }
    private long previousSnapshot;
    private boolean restCanResume(int tenths){
        if(!screenRest)return true;
        Surface surface=video.getHolder().getSurface();
        if(!ready || !surface.isValid())return false;
        if(restGeneration==0){
            long ticket=displays.ticket(this);
            if(ticket<=0)return false;
            restGeneration=ticket;
            Log.i(TAG,"ScreenRest armed surface="+restGeneration);
        }
        if(tenths<=0 || tenths>389 || !hasWindowFocus() || !video.isShown()
                || !getSystemService(PowerManager.class).isInteractive()
                || getSystemService(android.app.KeyguardManager.class).isKeyguardLocked()
                || getSystemService(PowerManager.class).getCurrentThermalStatus()!=PowerManager.THERMAL_STATUS_NONE)
            return false;
        if(restSurfaceLost || !displays.valid(this,restGeneration)){
            long next=displays.ticket(this);
            if(!restSurfaceLost || next!=restGeneration+2 || !replacePgoSurface(surface)){
                Log.w(TAG,"ScreenSwap rejected");
                return false;
            }
            Log.i(TAG,"ScreenSwap queued old="+restGeneration+" new="+next);
            restGeneration=next;
            restSurfaceLost=false;
        }
        Log.i(TAG,"ScreenRest resumed surface="+restGeneration+" battery="+tenths);
        restGeneration=0;
        return true;
    }
    private void showProgress(){
        if(summary!=null || isDestroyed())return;
        long snapshot=loadingProgress();
        long frames=snapshot&0xffffffffL,shaders=snapshot>>>32;
        if(coolTitle && pgoTitleWaiting()){
            Intent battery=registerReceiver(null,new IntentFilter(Intent.ACTION_BATTERY_CHANGED));
            int tenths=battery==null ? -1 : battery.getIntExtra(BatteryManager.EXTRA_TEMPERATURE,-1);
            pad.progress("Resfriando antes do teste PGO");
            if(restCanResume(tenths) && tenths>0 && tenths<=389)resumePgoTitle(tenths);
        }else if(profileStatus()<0)pad.progress("Erro ao gravar o perfil");
        else if(maxPixels>0)pad.progress("");
        else if(frames==0)pad.progress("Iniciando o Unity…");
        else pad.progress(frames+" quadros   ·   "+shaders+" shaders");
        if(frames>0 && previousSnapshot!=snapshot){
            previousSnapshot=snapshot;
            if(!"Unity em execução".contentEquals(status.getText()))status.setText("Unity em execução");
            detail.setText(shaders+" shaders criados   ·   "+frames+" quadros apresentados");
            Log.i(TAG,"Progress "+frames+" "+shaders);
        }
        video.postDelayed(this::showProgress,4000);
    }
    private void sampleFrame(int attempt){
        if(summary!=null || isDestroyed())return;
        if(!ready || !previewReady()){
            video.postDelayed(()->sampleFrame(attempt),35);return;
        }
        {
            Bitmap sample=Bitmap.createBitmap(32,18,Bitmap.Config.ARGB_8888);
            try{
                PixelCopy.request(video,sample,code->{
                    int nonblack=0;
                    if(code==0)for(int y=0;y<18;y++)for(int x=0;x<32;x++)
                        if((sample.getPixel(x,y)&0xffffff)!=0)nonblack++;
                    if(code==0 || attempt>=8){
                        if(code==0){lastPixels=nonblack;maxPixels=Math.max(maxPixels,nonblack);}
                        Log.i(TAG,"Surface "+code+" nonblack="+nonblack+" frame="+(loadingProgress()&0xffffffffL));
                        previewDone(code==0 && nonblack>0);
                        video.postDelayed(()->sampleFrame(0),35);
                    } else video.postDelayed(()->sampleFrame(attempt+1),45);
                    sample.recycle();
                },new Handler(Looper.getMainLooper()));
            }catch(IllegalArgumentException e){
                sample.recycle();
                if(attempt<8) video.postDelayed(()->sampleFrame(attempt+1),45);
                else {previewDone(false);video.postDelayed(()->sampleFrame(0),100);}
            }
        }
    }
}

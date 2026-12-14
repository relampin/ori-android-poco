package com.poiopro.orinative;

import android.app.Activity;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Bitmap;
import android.graphics.Typeface;
import android.widget.*;
import android.view.*;
import java.io.*;
import java.security.MessageDigest;
import java.math.BigInteger;

public final class MainActivity extends Activity {
    static { System.loadLibrary("boot"); System.loadLibrary("dxandroid"); }
    private static native String boot(byte[] image, byte[] unity, int assemblyFd, int metadataFd, byte[] settings, byte[][] libraries);
    private static native String gpuStatus();
    private static native String presentDX(Surface surface);
    private static final String DLL_HASH = "2b3fb84a9af767dd126ec484e61c1178f3ab5ba8952474c49467d5b0be7b2c0c";
    private byte[] launcher, unity;
    private android.net.Uri assemblyUri,metadataUri;
    private static final String[] libraryFiles={"unity-default.bin","unity-extra.bin","unity-managers.bin"};
    private static final String[] originalNames={"Resources/unity default resources","Resources/unity_builtin_extra","globalgamemanagers.assets"};
    private static final int[] librarySizes={3721196,375832,2647112};
    private static final String[] libraryHashes={
        "15150be5e88a2675beec66f1217a31ecf4593628799e86689db8d4a9c43bc7e5",
        "111ef75979909210f1719299b7227b32de6f641dc75b79454a12581aceadee93",
        "63804da1a6a01e70f00fd882385c01e5cb9cf3b566dcd888722116b72ae68958"};
    private byte[][] libraries=new byte[libraryFiles.length][];
    private byte[] gameConfig;
    private int loaded;
    private byte[] readExact(android.net.Uri uri,int size,String sha) throws Exception {
        byte[] data=new byte[size];
        try(InputStream in=getContentResolver().openInputStream(uri)) {
            new DataInputStream(in).readFully(data);
            String found=String.format("%064x",new BigInteger(1,MessageDigest.getInstance("SHA-256").digest(data)));
            if(in.read()!=-1 || !sha.equals(found)) throw new IOException();
        }
        return data;
    }
    private static final String SETTINGS_HASH = "86e39b4f7b7ef28e2ec1a1c006428e9ad614fd928633adfa043d8a46b3db4984";
    private static final String META_HASH = "c3704eeaab71f0199cfda92dd209799a168bf0f9229e8eb8becd0446d52b35be";
    private static void verify(InputStream in,int expected,String sha) throws Exception {
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        byte[] chunk=new byte[262144];
        int n, length=0;
        while((n=in.read(chunk))!=-1) {
            length+=n;
            if(length>expected) throw new IOException();
            digest.update(chunk,0,n);
        }
        String hash=String.format("%064x",new BigInteger(1,digest.digest()));
        if(length!=expected || !sha.equals(hash)) throw new IOException();
    }
    private static final String ASSEMBLY_HASH = "475827a37396bdfbc6678b8c430f02bcfb6fcae47162d570266911647a341a89";
    private static final String HASH = "7f6bf137f31c6e0fb644103a87a0cc66b9354cfd29c97d0ea2751407ff601d22";
    private static String result;
    private LinearLayout box;
    private TextView headline, detail;
    private Button pick;
    private TextView monitor;
    private int generation;
    private int dp(int n) { return Math.round(n*getResources().getDisplayMetrics().density); }
    private TextView line(String value, int size, int tint, int gap) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(size);
        t.setTextColor(tint);
        t.setLineSpacing(dp(3),1);
        t.setPadding(0,dp(gap),0,0);
        box.addView(t);
        return t;
    }
    public void onCreate(Bundle saved) {
        super.onCreate(saved);
        ScrollView page = new ScrollView(this);
        page.setBackgroundColor(0xff091922);
        box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(24),dp(38),dp(24),dp(44));
        page.addView(box);
        page.setKeepScreenOn(true);
        setContentView(page);
        line("ANDROID    /    ARM64     ·     0.11.0",12,0xff7edbd2,8).setTypeface(Typeface.MONOSPACE);
        line("Ori and the Will of the Wisps",24,Color.WHITE,12).setTypeface(Typeface.DEFAULT_BOLD);
        line("Teste gráfico independente  •  D3D11 → Vulkan",14,0xffb1c6d1,22);
        SurfaceView screen=new SurfaceView(this);
        LinearLayout.LayoutParams displaySize=new LinearLayout.LayoutParams(-1,dp(148));
        displaySize.topMargin=dp(10);
        box.addView(screen,displaySize);
        monitor=line("Preparando a superfície…",14,0xffb1c6d1,8);
        screen.getHolder().addCallback(new SurfaceHolder.Callback() {
            public void surfaceCreated(SurfaceHolder h) {}
            public void surfaceChanged(SurfaceHolder h,int format,int w,int height) {
                int token=++generation;
                String result=presentDX(h.getSurface());
                android.util.Log.i("OriNative","D3D11 Vulkan "+result);
                if(result.startsWith("OK ")) {
                    screen.postDelayed(() -> checkFrame(screen,token,result.substring(3),0),100);
                } else monitor.setText("Falha na apresentação D3D11 · "+result);
            }
            public void surfaceDestroyed(SurfaceHolder h) {
                ++generation;
                presentDX(null);
            }
        });
        headline = line("Selecione o executável",21,0xffa0f1dc,28);
        detail = line("Selecione oriwotw.exe, UnityPlayer.dll, GameAssembly.dll, global-metadata.dat e globalgamemanagers da mesma instalação da Steam. Depois, selecione as três bibliotecas do Unity. O celular verifica cada arquivo.",16,0xffdae7f0,14);
        pick = new Button(this);
        pick.setText("Escolher oriwotw.exe");
        pick.setAllCaps(false);
        pick.setOnClickListener(v -> startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                .setType("*/*").addCategory(Intent.CATEGORY_OPENABLE), 12));
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1,dp(56));
        p.topMargin=dp(28);
        box.addView(pick,p);
        line("A imagem acima testa a GPU. O jogo ainda não iniciou e suas partidas permanecem intactas.",14,0xff9cb4c0,20);
        if(result!=null) { showResult(); return; }
        File dir=getExternalFilesDir(null);
        if(dir!=null) {
            File exe=new File(dir,"oriwotw.exe");
            if(exe.isFile()) load(android.net.Uri.fromFile(exe));
        }
    }
    private void checkFrame(SurfaceView screen,int token,String size,int attempt) {
        if(token!=generation || isDestroyed() || !screen.getHolder().getSurface().isValid()) return;
        Bitmap sample=Bitmap.createBitmap(96,48,Bitmap.Config.ARGB_8888);
        PixelCopy.request(screen,sample,status -> {
            if(token!=generation || isDestroyed()) {sample.recycle();return;}
            int[] rgb={0xff2fd9c1,0xff386bf0,0xffffb852};
            int matches=0;
            StringBuilder values=new StringBuilder();
            for(int i=0;i<3;i++) {
                int px=sample.getPixel(16+32*i,46), ref=rgb[i];
                values.append(String.format(" %08x",px));
                if(Math.abs(Color.red(px)-Color.red(ref))<=6 &&
                   Math.abs(Color.green(px)-Color.green(ref))<=6 &&
                   Math.abs(Color.blue(px)-Color.blue(ref))<=6) matches++;
            }
            sample.recycle();
            boolean ok=status==PixelCopy.SUCCESS && matches==3;
            if(!ok && attempt<2) {
                screen.postDelayed(() -> checkFrame(screen,token,size,attempt+1),180);
                return;
            }
            String msg=ok?"Quadro verificado":"Falha na leitura do quadro";
            monitor.setText(msg+"  ·  "+size+" px");
            monitor.setTextColor(ok?0xff86ead4:0xffffbb74);
            android.util.Log.i("OriNative","PixelCopy "+status+" "+matches+"/3"+values);
        },new android.os.Handler(getMainLooper()));
    }
    @Override protected void onActivityResult(int req,int status,Intent data) {
        super.onActivityResult(req,status,data);
        if(req==12 && status==RESULT_OK && data!=null && data.getData()!=null) load(data.getData());
    }
    private void load(android.net.Uri uri) {
        pick.setEnabled(false);
        headline.setText("Verificando a versão…");
        new Thread(null, () -> {
            try {
                if(unity==null) {
                    boolean first=launcher==null;
                    byte[] buf=new byte[first?650752:23571968];
                    try(InputStream in=getContentResolver().openInputStream(uri)) {
                        new DataInputStream(in).readFully(buf);
                        String hash=String.format("%064x",new BigInteger(1,MessageDigest.getInstance("SHA-256").digest(buf)));
                        if(in.read()!=-1 || !(first?HASH:DLL_HASH).equals(hash)) throw new IOException();
                    }
                    if(first) launcher=buf;
                    else unity=buf;
                    String name=first?"UnityPlayer.dll":"GameAssembly.dll";
                    runOnUiThread(() -> {
                        if(isDestroyed()) return;
                        File dir=getExternalFilesDir(null);
                        File dll=dir==null?null:new File(dir,name);
                        if(dll!=null && dll.isFile()) { load(android.net.Uri.fromFile(dll)); return; }
                        headline.setText(first?"Executável verificado":"UnityPlayer verificado");
                        detail.setText("Selecione "+name+" da mesma pasta do jogo.");
                        pick.setText("Escolher "+name);
                        pick.setEnabled(true);
                    });
                    return;
                }
                if(assemblyUri==null) {
                    assemblyUri=uri;
                    runOnUiThread(() -> {
                        if(isDestroyed()) return;
                        File dir=getExternalFilesDir(null);
                        File meta=dir==null?null:new File(dir,"global-metadata.dat");
                        if(meta!=null && meta.isFile()) { load(android.net.Uri.fromFile(meta)); return; }
                        headline.setText("Metadados do IL2CPP");
                        detail.setText("Selecione oriwotw_Data/il2cpp_data/Metadata/global-metadata.dat.");
                        pick.setText("Escolher global-metadata.dat");
                        pick.setEnabled(true);
                    });
                    return;
                }
                if(metadataUri==null) {
                    metadataUri=uri;
                    runOnUiThread(() -> {
                        if(isDestroyed()) return;
                        File dir=getExternalFilesDir(null);
                        File config=dir==null?null:new File(dir,"globalgamemanagers");
                        if(config!=null && config.isFile()) { load(android.net.Uri.fromFile(config)); return; }
                        headline.setText("Configurações do Unity");
                        detail.setText("Selecione oriwotw_Data/globalgamemanagers.");
                        pick.setText("Escolher globalgamemanagers");
                        pick.setEnabled(true);
                    });
                    return;
                }
                if(gameConfig==null) gameConfig=readExact(uri,2508600,SETTINGS_HASH);
                else if(loaded<libraryFiles.length) {
                    libraries[loaded]=readExact(uri,librarySizes[loaded],libraryHashes[loaded]);
                    loaded++;
                }
                if(loaded<libraryFiles.length) {
                    runOnUiThread(() -> {
                        if(isDestroyed()) return;
                        File dir=getExternalFilesDir(null);
                        File f=dir==null?null:new File(dir,libraryFiles[loaded]);
                        if(f!=null && f.isFile()) {load(android.net.Uri.fromFile(f));return;}
                        headline.setText("Recursos do Unity");
                        detail.setText("Selecione oriwotw_Data/"+originalNames[loaded]+".");
                        pick.setText("Escolher arquivo");
                        pick.setEnabled(true);
                    });
                    return;
                }
                byte[] settings=gameConfig;
                // Verify both descriptors and keep them open until the native test finishes.
                android.net.Uri assembly=assemblyUri,metadataFile=metadataUri;
                assemblyUri=null;
                metadataUri=null;
                ParcelFileDescriptor fd=getContentResolver().openFileDescriptor(assembly,"r");
                if(fd==null) throw new IOException();
                try(InputStream in=new ParcelFileDescriptor.AutoCloseInputStream(fd)) {
                    verify(in,77572608,ASSEMBLY_HASH);
                    assemblyUri=assembly;
                    ParcelFileDescriptor meta=getContentResolver().openFileDescriptor(metadataFile,"r");
                    if(meta==null) throw new IOException();
                    try(InputStream metadata=new ParcelFileDescriptor.AutoCloseInputStream(meta)) {
                        verify(metadata,20949544,META_HASH);
                        synchronized(MainActivity.class) {
                            if(result==null) result=boot(launcher,unity,fd.getFd(),meta.getFd(),settings,libraries);
                        }
                    }
                }
                assemblyUri=null;
                launcher=unity=gameConfig=null;
                libraries=null;
                android.util.Log.i("OriNative","GPU "+gpuStatus());
                android.util.Log.i("OriNative","ARM64 "+result);
                runOnUiThread(this::showResult);
            } catch(Exception e) {
                runOnUiThread(() -> {
                    headline.setText("Arquivo incompatível");
                    String name=launcher==null?"oriwotw.exe":unity==null?"UnityPlayer.dll":assemblyUri==null?"GameAssembly.dll":metadataUri==null?"global-metadata.dat":gameConfig!=null && loaded<libraryFiles.length?originalNames[loaded]:"globalgamemanagers";
                    detail.setText("Confira se escolheu "+name+" da Steam, versão 5845748.");
                    pick.setText("Escolher "+name);
                    pick.setEnabled(true);
                });
            }
        },"ARM64",8388608).start();
    }
    private void showResult() {
        pick.setVisibility(View.GONE);
        String[] fields=result.split("[|]");
        if(fields.length<11) {
            headline.setText("Inicialização interrompida");
            detail.setText(result);
            return;
        }
        int n=fields.length;
        boolean entered="1".equals(fields[n-3]);
        
        String graphics=n==15 ? fields[4]+"   ·   Vulkan "+fields[5] : "Vulkan indisponível";
        String[] config=fields[n-7].split(",");
        if(config.length!=22) { headline.setText("Dados de diagnóstico incompletos"); return; }
        boolean attached="1".equals(config[6]);
        boolean attaching="1".equals(config[5]);
        headline.setText("1".equals(config[17])?"IL2CPP inicializado":
                !"0".equals(config[19])?"IL2CPP em inicialização":
                !"0".equals(config[15])?"Metadados do IL2CPP mapeados":
                !"0".equals(config[10]) && "0".equals(config[11])?"IL2CPP em inicialização":
                attached?"GameAssembly carregada":attaching?"GameAssembly em inicialização":
                entered?"UnityMain em execução parcial":"Carregamento parcial");
        String[] gpu=gpuStatus().split(" ");
        if(gpu.length==5 && gpu[0].equals("level=b000")) {
            headline.setText("Direct3D 11 inicializado");
            graphics+="\nObjetos gráficos   ·   "+gpu[1].substring(8)
                    +"   ·   Shaders   ·   "+gpu[2].substring(8)
                    +"   ·   Falhas   ·   "+gpu[3].substring(7)
                    +"\nChamadas de desenho   ·   "+gpu[4].substring(6);
        }
        String reason=fields[1];
        if(fields[0].equals("2")) reason="Falta implementar "+fields[1];
        if(fields[1].equals("ws2_32.dll!#115")) reason="Falta implementar WSAStartup (Windows Sockets)";
        if(fields[0].equals("3")) reason="Função pendente em "+fields[3];
        if(fields[0].equals("6")) reason="Limite do diagnóstico  ·  "+fields[1];
        if("D3D11CreateDevice HRESULT".equals(fields[1])) {
            headline.setText("Unity não conseguiu iniciar o Direct3D");
            reason="D3D11CreateDevice   ·   "+fields[3]+"\nO jogo ainda não chegou ao menu.";
        }
        detail.setText(fields[n-1]+" de 2977 rotinas de inicialização concluídas\n"+
                "Unity   ·   "+fields[n-5]+" chamadas indiretas concluídas\n"+
                (attaching?"GameAssembly   ·   "+config[12]+" chamadas indiretas concluídas\n":"")+
                (attached?"IL2CPP   ·   "+config[9]+" registros concluídos\n":"")+
                (config[18].equals("0")?"":"Threads auxiliares   ·   "+config[19]+"/"+config[18]+"   ·   "+config[20]+" trocas de contexto\n")+
                "Configurações do Unity   ·   "+config[21]+" bytes lidos\n"+
                (config[13].equals("0")?"":"Região   ·   pt-BR\n")+graphics+
                "\n\nPonto de parada\n"+reason+"\n\nÚltima função registrada   "+fields[2]);
    }
}

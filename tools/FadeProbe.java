package com.poiopro.orinative;

import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.math.BigInteger;

// ADB ImageReader test only. Never open a game file for writing or ship it with the APK.
final class FadeProbe {
    static final int OFFSET=1706048+12;
    static final String INPUT="c2d56d6ed6b54d8d5d8ee460fb3a10a2dec4346172c7f0646a2133eb0a22dd7a";
    static final String OUTPUT="60b5521fa77825afcd6e32dce0375c2badbf7a94a04a72a43935e711e4ed4497";
    private static boolean matches(byte[] data,String wanted) throws Exception{
        return new BigInteger(1,MessageDigest.getInstance("SHA-256").digest(data)).equals(new BigInteger(wanted,16));
    }
    static Path copy(Path original,Path scratch) throws Exception{
        if(!original.getFileName().toString().equals("level3") || Files.size(original)!=1769096)
            throw new IllegalArgumentException("Unexpected scene");
        byte[] data=Files.readAllBytes(original);
        if(!matches(data,INPUT) || data[OFFSET]!=1)throw new IllegalArgumentException("Wrong scene build");
        // Unity MonoBehaviour 2905 m_Enabled on wotwTitleScreen/fadeWhileSceneIsLoading.
        data[OFFSET]=0;
        if(!matches(data,OUTPUT))throw new IllegalStateException("Unexpected test image");
        Path p=Files.createTempFile(scratch,"title-fade-",".bin");
        try{return Files.write(p,data);}
        catch(Exception error){Files.deleteIfExists(p);throw error;}
    }
}

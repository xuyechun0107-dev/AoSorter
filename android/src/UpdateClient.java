package com.aosorter.home;

import android.content.Context;
import android.content.pm.PackageInfo;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.SystemClock;
import java.io.*;
import java.net.URL;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.cert.CertificateFactory;
import java.util.Arrays;
import javax.net.ssl.HttpsURLConnection;

/** No inventory, identifiers or layout data go into a request. No redirects or server-selected paths. */
final class UpdateClient {
    private final Context app;
    private final PackageInfo installed;
    private final byte[] certificate;
    private final PublicKey key;
    // Android 9/10 may skip certificate collection for archives unless GET_SIGNATURES is set.
    private static final int FLAGS=PackageManager.GET_SIGNATURES|
        (Build.VERSION.SDK_INT>=28?PackageManager.GET_SIGNING_CERTIFICATES:0);

    UpdateClient(Context context)throws Exception{
        app=context.getApplicationContext();
        installed=app.getPackageManager().getPackageInfo(app.getPackageName(),FLAGS);
        UpdateFeed.require(UpdateFeed.PACKAGE.equals(installed.packageName));
        certificate=signer(installed);
        key=CertificateFactory.getInstance("X.509").generateCertificate(new ByteArrayInputStream(certificate)).getPublicKey();
    }
    static long code(PackageInfo info){return Build.VERSION.SDK_INT>=28?info.getLongVersionCode():info.versionCode;}
    static byte[] signer(PackageInfo info)throws GeneralSecurityException{
        android.content.pm.Signature[] signatures;
        if(Build.VERSION.SDK_INT>=28&&info.signingInfo!=null){
            signatures=info.signingInfo.getApkContentsSigners();
        }else signatures=info.signatures;
        UpdateFeed.require(signatures!=null&&signatures.length==1&&signatures[0]!=null);
        byte[] cert=signatures[0].toByteArray();
        UpdateFeed.require(cert.length>0);
        return cert;
    }
    static void archive(PackageInfo info,UpdateFeed f,byte[] expected)throws GeneralSecurityException{
        UpdateFeed.require(info!=null&&UpdateFeed.PACKAGE.equals(info.packageName)&&code(info)==f.code&&
            f.version.equals(info.versionName)&&Arrays.equals(expected,signer(info)));
    }
    private static HttpsURLConnection request(String url,int limit,int exact)throws IOException,GeneralSecurityException{
        HttpsURLConnection c=(HttpsURLConnection)new URL(url).openConnection();
        c.setConnectTimeout(8000);c.setReadTimeout(12000);c.setInstanceFollowRedirects(false);c.setUseCaches(false);
        c.setRequestProperty("User-Agent","AoSorter-Android");
        c.setRequestProperty("Accept-Encoding","identity");c.setRequestProperty("Cache-Control","no-cache");
        try{
            if(c.getResponseCode()!=200)throw new IOException("Update server unavailable");
            long n=c.getContentLengthLong();
            UpdateFeed.require(n<0||(n>0&&n<=limit&&(exact<0||n==exact)));
            return c;
        }catch(IOException|GeneralSecurityException|RuntimeException error){c.disconnect();throw error;}
    }
    static String fetch()throws IOException,GeneralSecurityException{
        HttpsURLConnection c=request(UpdateFeed.MANIFEST,UpdateFeed.MAX_FEED,-1);
        try(InputStream in=c.getInputStream();ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] b=new byte[2048];int n;
            long start=SystemClock.elapsedRealtime();
            while((n=in.read(b))!=-1){
                if(Thread.currentThread().isInterrupted()||SystemClock.elapsedRealtime()-start>20000)throw new InterruptedIOException();
                UpdateFeed.require(out.size()+n<=UpdateFeed.MAX_FEED);
                out.write(b,0,n);
            }
            return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(out.toByteArray())).toString();
        }finally{c.disconnect();}
    }
    UpdateFeed check(String json)throws GeneralSecurityException,IOException{
        UpdateFeed item=UpdateFeed.parse(json,key);
        return item.newerThan(code(installed),installed.versionName)?item:null;
    }
    void prepare(UpdateFeed f)throws Exception{
        UpdateFeed.require(f.newerThan(code(installed),installed.versionName));
        File apk=UpdateProvider.file(app,f.sha256);
        if(apk.isFile()){
            try{
                try(InputStream in=new FileInputStream(apk)){f.copyVerified(in,null);}
                archive(app.getPackageManager().getPackageArchiveInfo(apk.getPath(),FLAGS),f,certificate);
                return;
            }catch(GeneralSecurityException invalid){
                if(!apk.delete())throw new IOException("Unable to discard stale package");
            }
        }
        File tmp=File.createTempFile("download-",".apk",apk.getParentFile());
        try{
            HttpsURLConnection c=request(UpdateFeed.ORIGIN+f.filename,UpdateFeed.MAX_APK,f.size);
            try(InputStream in=c.getInputStream();OutputStream out=new BufferedOutputStream(new FileOutputStream(tmp))){
                f.copyVerified(in,out);
            }finally{c.disconnect();}
            archive(app.getPackageManager().getPackageArchiveInfo(tmp.getPath(),FLAGS),f,certificate);
            if(Thread.currentThread().isInterrupted())throw new InterruptedIOException();
            if(!tmp.renameTo(apk))throw new IOException("Unable to save verified package");
        }finally{if(tmp.exists())tmp.delete();}
    }
}

package com.aosorter.home;

import android.content.pm.PackageInfo;
import android.net.Uri;
import android.os.Build;
import android.os.ParcelFileDescriptor;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.Arrays;
import java.util.Base64;
import org.json.JSONObject;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.RuntimeEnvironment;
import org.robolectric.annotation.Config;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={29,35},manifest=Config.NONE)
public class UpdateTest {
    private static KeyPair pair;
    private static final byte[] APK="synthetic test download".getBytes(StandardCharsets.UTF_8);
    private static final String NOTES="更新桌面图标\n增加手动检查";
    @BeforeClass public static void init()throws Exception{
        KeyPairGenerator gen=KeyPairGenerator.getInstance("RSA");
        gen.initialize(2048);pair=gen.generateKeyPair();
    }
    private static JSONObject signed()throws Exception{
        String sha=UpdateFeed.hex(MessageDigest.getInstance("SHA-256").digest(APK));
        JSONObject out=new JSONObject().put("platform","android").put("package","com.aosorter.home")
            .put("version","0.2.10").put("versionCode",17).put("filename","AoSorter-Home-0.2.10.apk")
            .put("size",APK.length).put("sha256",sha).put("notes",NOTES);
        String record="aosorter-update-v1\nandroid\ncom.aosorter.home\n0.2.10\n17\nAoSorter-Home-0.2.10.apk\n"+
            APK.length+"\n"+sha+"\n"+NOTES;
        Signature signer=Signature.getInstance("SHA256withRSA");
        signer.initSign(pair.getPrivate());signer.update(record.getBytes(StandardCharsets.UTF_8));
        return out.put("signature",Base64.getEncoder().encodeToString(signer.sign()));
    }
    private static UpdateFeed parse(String json)throws Exception{return UpdateFeed.parse(json,pair.getPublic());}
    private static void invalid(String json)throws Exception{
        try{parse(json);fail("Accepted invalid update");}
        catch(GeneralSecurityException|IOException expected){}
    }
    @Test public void signedJsonHasStrictTypesAndBindsAllFields()throws Exception{
        String json=signed().toString();
        UpdateFeed item=parse(json);
        assertEquals("0.2.10",item.version);assertEquals(NOTES,item.notes);assertEquals(17,item.code);
        for(String key:Arrays.asList("platform","package","version","versionCode","filename","size","sha256","notes","signature")){
            JSONObject changed=new JSONObject(json);
            changed.put(key,key.equals("size")||key.equals("versionCode")?Integer.valueOf(100):"invalid");
            invalid(changed.toString());
            changed.remove(key);invalid(changed.toString());
        }
        invalid(signed().put("url","https://invalid.example").toString());
        invalid(signed().put("filename","../AoSorter-Home-0.2.10.apk").toString());
        invalid(signed().put("versionCode","17").toString());
        invalid(signed().put("size",Integer.MAX_VALUE).toString());
        invalid(signed().put("size",0).toString());
        invalid(signed().put("size",-1).toString());
        invalid(signed().put("notes",NOTES+"\n").toString());
        invalid("{\"platform\":\"android\","+json.substring(1));
        invalid(json+"{}");invalid("[]");invalid("{}");invalid(json.substring(0,50));
        invalid(new String(new char[UpdateFeed.MAX_FEED+1]));
        try{UpdateFeed.parse(json,KeyPairGenerator.getInstance("RSA").generateKeyPair().getPublic());fail();}
        catch(GeneralSecurityException expected){}
    }
    @Test public void bothVersionAndBuildMustIncrease()throws Exception{
        UpdateFeed item=parse(signed().toString());
        assertTrue(item.newerThan(16,"0.2.9"));
        assertFalse(item.newerThan(17,"0.2.10"));
        assertFalse(item.newerThan(18,"0.3.0"));
        assertThrows(GeneralSecurityException.class,()->item.newerThan(17,"0.2.9"));
        assertThrows(GeneralSecurityException.class,()->item.newerThan(15,"0.2.11"));
        assertThrows(GeneralSecurityException.class,()->item.newerThan(16,"0.2.10"));
        assertThrows(GeneralSecurityException.class,()->item.newerThan(15,"0.2.8-beta"));
    }
    @Test public void onlyExactDownloadsCanProceed()throws Exception{
        UpdateFeed f=parse(signed().toString());
        ByteArrayOutputStream result=new ByteArrayOutputStream();
        f.copyVerified(new ByteArrayInputStream(APK),result);
        assertArrayEquals(APK,result.toByteArray());
        for(int extra=-1;extra<=1;extra++){
            byte[] invalid=Arrays.copyOf(APK,APK.length+extra);invalid[1]=0;
            assertThrows(GeneralSecurityException.class,()->f.copyVerified(new ByteArrayInputStream(invalid),null));
        }
        PackageInfo pkg=new PackageInfo();pkg.packageName="another";pkg.versionName=f.version;
        if(Build.VERSION.SDK_INT>=28)pkg.setLongVersionCode(f.code);
        assertThrows(GeneralSecurityException.class,()->UpdateClient.archive(pkg,f,APK));
        pkg.packageName=UpdateFeed.PACKAGE;
        assertThrows(GeneralSecurityException.class,()->UpdateClient.archive(pkg,f,APK));
    }
    @Test public void dailyCadenceFailuresAndClockChanges(){
        long day=SoftwareUpdates.DAY,hour=SoftwareUpdates.RETRY,now=5*day;
        assertEquals(0,SoftwareUpdates.delay(now,0,0));
        assertEquals(day,SoftwareUpdates.delay(now,now,now));
        assertEquals(0,SoftwareUpdates.delay(now,now-day,now-day));
        assertEquals(hour,SoftwareUpdates.delay(now,now-day,now));
        assertEquals(0,SoftwareUpdates.delay(now,now+hour,now+hour));
        assertEquals(day-5,SoftwareUpdates.delay(now,now-5,now-20));
    }
    @Test public void legacyArchiveStillRequiresExactlyOneMatchingSigner()throws Exception{
        UpdateFeed f=parse(signed().toString());
        PackageInfo pkg=new PackageInfo();pkg.packageName=UpdateFeed.PACKAGE;pkg.versionName=f.version;
        pkg.setLongVersionCode(f.code);
        android.content.pm.Signature good=new android.content.pm.Signature(APK);
        android.content.pm.Signature wrong=new android.content.pm.Signature(new byte[]{1,2,3});
        pkg.signatures=new android.content.pm.Signature[]{good};
        UpdateClient.archive(pkg,f,APK);
        for(android.content.pm.Signature[] bad:new android.content.pm.Signature[][]{
                null,{}, {null},{wrong},{good,wrong},{good,good},{new android.content.pm.Signature(new byte[0])}}){
            pkg.signatures=bad;
            assertThrows(GeneralSecurityException.class,()->UpdateClient.archive(pkg,f,APK));
        }
    }
    @Test public void providerServesOnlyTheOneReadOnlyUri()throws Exception{
        UpdateProvider provider=Robolectric.buildContentProvider(UpdateProvider.class).create("com.aosorter.home.updates").get();
        String hash=parse(signed().toString()).sha256;
        Uri uri=UpdateProvider.uri(hash);
        File f=UpdateProvider.file(RuntimeEnvironment.getApplication(),hash);
        try(FileOutputStream out=new FileOutputStream(f)){out.write(APK);}
        assertEquals(UpdateProvider.TYPE,provider.getType(uri));
        try(ParcelFileDescriptor fd=provider.openFile(uri,"r")){
            assertNotNull(fd);
        }
        for(String mode:Arrays.asList("rw","wt","w","wa"))assertThrows(FileNotFoundException.class,()->provider.openFile(uri,mode));
        for(Uri bad:Arrays.asList(uri.buildUpon().appendQueryParameter("file","other").build(),
            uri.buildUpon().authority("other").build(),uri.buildUpon().appendPath("x").build(),
            Uri.parse("content://com.aosorter.home.updates/../"+hash+".apk"),
            Uri.parse("content://com.aosorter.home.updates/download-test.apk"))){
            assertNull(provider.getType(bad));
            assertThrows(FileNotFoundException.class,()->provider.openFile(bad,"r"));
        }
        assertThrows(UnsupportedOperationException.class,()->provider.delete(uri,null,null));
        assertTrue(f.delete());
    }
    @Test public void pruneOnlyStaleUpdateFiles()throws Exception{
        android.content.Context app=RuntimeEnvironment.getApplication();
        String sha=parse(signed().toString()).sha256;
        File keep=UpdateProvider.file(app,sha);
        File old=UpdateProvider.file(app,UpdateFeed.hex(new byte[32]));
        File tmp=new File(keep.getParentFile(),"download-1234.apk");
        File other=new File(keep.getParentFile(),"other.apk");
        for(File f:new File[]{keep,old,tmp,other})try(FileOutputStream out=new FileOutputStream(f)){out.write(APK);}
        UpdateProvider.prune(app,sha);
        assertTrue(keep.exists());assertTrue(other.exists());
        assertFalse(old.exists());assertFalse(tmp.exists());
        UpdateProvider.prune(app,null);
        assertFalse(keep.exists());assertTrue(other.delete());
    }
}

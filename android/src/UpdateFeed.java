package com.aosorter.home;

import android.util.JsonReader;
import android.util.JsonToken;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import java.util.regex.Pattern;

/** Only a signature from the currently installed APK's signer can announce an update. */
final class UpdateFeed {
    static final String PACKAGE="com.aosorter.home";
    static final String ORIGIN="https://sorter.aoke.work/updates/";
    static final String MANIFEST=ORIGIN+"android.json";
    static final int MAX_FEED=16384, MAX_APK=32*1024*1024;
    private static final Pattern VERSION=Pattern.compile("(0|[1-9][0-9]{0,5})(\\.(0|[1-9][0-9]{0,5})){2}");
    private static final Set<String> KEYS=new HashSet<>(Arrays.asList(
        "platform","package","version","versionCode","filename","size","sha256","notes","signature"));
    final String version,filename,sha256,notes;
    final int code,size;

    private UpdateFeed(Map<String,String> values){
        version=values.get("version");filename=values.get("filename");
        sha256=values.get("sha256");notes=values.get("notes");
        code=Integer.parseInt(values.get("versionCode"));
        size=Integer.parseInt(values.get("size"));
    }
    private byte[] signedBytes(){
        // All fields before the final free-text field are constrained to single-line ASCII.
        return ("aosorter-update-v1\nandroid\n"+PACKAGE+"\n"+version+"\n"+code+"\n"+filename+
            "\n"+size+"\n"+sha256+"\n"+notes).getBytes(StandardCharsets.UTF_8);
    }
    static UpdateFeed parse(String body,PublicKey signer)throws GeneralSecurityException,IOException{
        require(body!=null&&body.length()<=MAX_FEED&&signer!=null);
        Map<String,String> values=new HashMap<>();
        try(JsonReader input=new JsonReader(new StringReader(body))){
            input.setLenient(false);
            input.beginObject();
            while(input.hasNext()){
                String k=input.nextName();
                require(KEYS.contains(k)&&!values.containsKey(k));
                boolean number=k.equals("versionCode")||k.equals("size");
                require(input.peek()==(number?JsonToken.NUMBER:JsonToken.STRING));
                String value=input.nextString();
                if(number)require(value.matches("[1-9][0-9]{0,9}"));
                values.put(k,value);
            }
            input.endObject();
            require(input.peek()==JsonToken.END_DOCUMENT);
        }catch(IllegalStateException|IllegalArgumentException bad){throw new GeneralSecurityException("Invalid JSON",bad);}
        require(KEYS.equals(values.keySet())&&PACKAGE.equals(values.get("package"))&&"android".equals(values.get("platform")));
        UpdateFeed f;
        byte[] signature;
        try{
            f=new UpdateFeed(values);
            signature=Base64.getDecoder().decode(values.get("signature"));
        }catch(IllegalArgumentException invalid){throw new GeneralSecurityException("Invalid value",invalid);}
        require(VERSION.matcher(f.version).matches()&&f.code>0&&f.size>0&&f.size<=MAX_APK);
        require(f.filename.equals("AoSorter-Home-"+f.version+".apk")&&f.sha256.matches("[a-f0-9]{64}"));
        require(f.notes.length()<=1200&&!f.notes.trim().isEmpty()&&StandardCharsets.UTF_8.newEncoder().canEncode(f.notes));
        for(int i=0;i<f.notes.length();i++){
            char ch=f.notes.charAt(i);
            require(ch=='\n'||(!Character.isISOControl(ch)&&Character.getType(ch)!=Character.FORMAT));
        }
        Signature verifier=Signature.getInstance("SHA256withRSA");
        verifier.initVerify(signer);verifier.update(f.signedBytes());
        require(verifier.verify(signature));
        return f;
    }
    static void require(boolean condition)throws GeneralSecurityException{
        if(!condition)throw new GeneralSecurityException("Invalid update");
    }
    /** Reject inconsistent names and codes, even with a valid signature. */
    boolean newerThan(long installed,String name)throws GeneralSecurityException{
        require(installed>0&&name!=null&&VERSION.matcher(name).matches());
        String[] a=version.split("\\."),b=name.split("\\.");
        int order=0;
        for(int i=0;i<3&&order==0;i++)order=Integer.compare(Integer.parseInt(a[i]),Integer.parseInt(b[i]));
        require(order==Long.compare(code,installed));
        return order>0;
    }
    static String hex(byte[] bytes){
        StringBuilder text=new StringBuilder(bytes.length*2);
        for(byte b:bytes)text.append(Character.forDigit((b>>4)&15,16)).append(Character.forDigit(b&15,16));
        return text.toString();
    }
    void copyVerified(InputStream in,OutputStream out)throws IOException,GeneralSecurityException{
        MessageDigest hash=MessageDigest.getInstance("SHA-256");
        byte[] buf=new byte[16384];int count=0,n;
        while((n=in.read(buf))!=-1){
            if(Thread.currentThread().isInterrupted())throw new InterruptedIOException();
            count+=n;require(count<=size);
            hash.update(buf,0,n);
            if(out!=null)out.write(buf,0,n);
        }
        require(count==size&&sha256.equals(hex(hash.digest())));
    }
}

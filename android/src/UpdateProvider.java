package com.aosorter.home;

import android.content.*;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import java.io.*;

/** Grant only the system installer temporary read access to one verified, content-addressed APK. */
public final class UpdateProvider extends ContentProvider {
    static final String TYPE="application/vnd.android.package-archive";
    private static final String AUTHORITY=UpdateFeed.PACKAGE+".updates";
    static Uri uri(String digest){return new Uri.Builder().scheme("content").authority(AUTHORITY).appendPath(digest+".apk").build();}
    static File file(Context context,String digest)throws FileNotFoundException{
        if(digest==null||!digest.matches("[0-9a-f]{64}"))throw new FileNotFoundException();
        File dir=new File(context.getCacheDir(),"signed-updates");
        if(!dir.isDirectory()&&!dir.mkdirs()&&!dir.isDirectory())throw new FileNotFoundException();
        return new File(dir,digest+".apk");
    }
    static void prune(Context context,String keep){
        File dir=new File(context.getCacheDir(),"signed-updates");
        File[] files=dir.listFiles();
        if(files==null)return;
        for(File f:files){
            String name=f.getName();
            if(f.isFile()&&!name.equals(keep+".apk")&&name.matches("([0-9a-f]{64}|download-[0-9]+)\\.apk"))f.delete();
        }
    }
    private static String id(Uri u){
        String path=u.getLastPathSegment();
        if(path==null||!path.matches("[0-9a-f]{64}\\.apk"))return null;
        String digest=path.substring(0,64);
        return uri(digest).equals(u)?digest:null;
    }
    @Override public boolean onCreate(){return true;}
    @Override public String getType(Uri u){return id(u)==null?null:TYPE;}
    @Override public ParcelFileDescriptor openFile(Uri u,String mode)throws FileNotFoundException{
        if(!"r".equals(mode))throw new FileNotFoundException();
        return ParcelFileDescriptor.open(file(getContext(),id(u)),ParcelFileDescriptor.MODE_READ_ONLY);
    }
    @Override public Cursor query(Uri u,String[] cols,String selection,String[] args,String order){
        if(id(u)==null)return null;
        File apk;
        try{apk=file(getContext(),id(u));}catch(FileNotFoundException missing){return null;}
        String[] columns=cols==null?new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE}:cols;
        MatrixCursor cursor=new MatrixCursor(columns,1);
        if(apk.isFile()){
            MatrixCursor.RowBuilder row=cursor.newRow();
            for(String name:columns){
                if(OpenableColumns.DISPLAY_NAME.equals(name))row.add("AoSorter-Home.apk");
                else if(OpenableColumns.SIZE.equals(name))row.add(apk.length());
                else row.add(null);
            }
        }
        return cursor;
    }
    @Override public Uri insert(Uri u,ContentValues values){throw new UnsupportedOperationException();}
    @Override public int delete(Uri u,String sel,String[] args){throw new UnsupportedOperationException();}
    @Override public int update(Uri u,ContentValues values,String sel,String[] args){throw new UnsupportedOperationException();}
}

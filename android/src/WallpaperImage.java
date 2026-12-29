package com.aosorter.home;

import android.content.*;
import android.graphics.*;
import android.media.ExifInterface;
import android.net.Uri;
import java.io.*;

/** One bounded local wallpaper. Keep neither a grant to the gallery nor the source's EXIF. */
final class WallpaperImage {
    private static final int MAX_BYTES=32*1024*1024;
    private static final int MAX_PIXELS=3000000;
    private static File saved(Context c){return new File(c.getFilesDir(),"desktop-photo.jpg");}
    static Bitmap load(Context c){
        try{return BitmapFactory.decodeFile(saved(c).getPath());}
        catch(OutOfMemoryError|RuntimeException invalid){return null;}
    }
    static void clear(Context c){saved(c).delete();}
    static File stage(Context c,Bitmap image){
        if(image==null)return null;
        File stage=null;
        try{
            stage=File.createTempFile("desktop-new-",".jpg",c.getFilesDir());
            try(FileOutputStream stream=new FileOutputStream(stage)){
                if(!image.compress(Bitmap.CompressFormat.JPEG,93,stream))throw new IOException();
                stream.getFD().sync();
            }
            return stage;
        }catch(IOException|RuntimeException|OutOfMemoryError invalid){
            if(stage!=null)stage.delete();return null;
        }
    }
    static boolean install(Context c,File stage){return stage!=null&&stage.renameTo(saved(c));}
    static Bitmap decode(Context c,Uri uri){
        if(!ContentResolver.SCHEME_CONTENT.equals(uri.getScheme()))return null;
        File temp=null;
        try{
            temp=File.createTempFile("wallpaper-",".tmp",c.getCacheDir());
            try(InputStream in=c.getContentResolver().openInputStream(uri);FileOutputStream out=new FileOutputStream(temp)){
                if(in==null)return null;
                byte[] buffer=new byte[32*1024];int total=0,n;
                while((n=in.read(buffer))!=-1){
                    if(n==0||(total+=n)>MAX_BYTES||Thread.currentThread().isInterrupted())return null;
                    out.write(buffer,0,n);
                }
            }
            return sampled(temp);
        }catch(IOException|RuntimeException|OutOfMemoryError invalid){return null;}
        finally{if(temp!=null)temp.delete();}
    }
    static Bitmap sampled(File file)throws IOException{
        BitmapFactory.Options options=new BitmapFactory.Options();
        options.inJustDecodeBounds=true;
        BitmapFactory.decodeFile(file.getPath(),options);
        int w=options.outWidth,h=options.outHeight;
        if(w<1||h<1||w>65535||h>65535)return null;
        int orientation=1;
        try{orientation=new ExifInterface(file).getAttributeInt(ExifInterface.TAG_ORIENTATION,1);}
        catch(IOException ignored){}
        options.inJustDecodeBounds=false;
        int sample=1;
        while((long)(w/sample)*(h/sample)>MAX_PIXELS||Math.max(w,h)/sample>3600)sample*=2;
        options.inSampleSize=sample;
        Bitmap source=BitmapFactory.decodeFile(file.getPath(),options);
        if(source==null)return null;
        Matrix m=new Matrix();
        switch(orientation){
            case 2:m.setScale(-1,1);break;
            case 3:m.setRotate(180);break;
            case 4:m.setScale(1,-1);break;
            case 5:m.setRotate(90);m.postScale(-1,1);break;
            case 6:m.setRotate(90);break;
            case 7:m.setRotate(-90);m.postScale(-1,1);break;
            case 8:m.setRotate(-90);break;
        }
        if(m.isIdentity()&&!source.hasAlpha())return source;
        // Composite transparency against the same dark background before preview and JPEG export.
        Bitmap result=Bitmap.createBitmap(orientation>=5&&orientation<=8?source.getHeight():source.getWidth(),
            orientation>=5&&orientation<=8?source.getWidth():source.getHeight(),Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(result);canvas.drawColor(0xff14151a);
        m.preTranslate(-source.getWidth()*.5f,-source.getHeight()*.5f);
        m.postTranslate(result.getWidth()*.5f,result.getHeight()*.5f);
        canvas.drawBitmap(source,m,new Paint(Paint.FILTER_BITMAP_FLAG));source.recycle();
        return result;
    }
}

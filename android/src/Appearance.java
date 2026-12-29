package com.aosorter.home;

import android.content.SharedPreferences;
import android.graphics.*;
import android.graphics.drawable.*;

/** Appearance is independent of the layout, undo history and backup slots. */
final class Appearance {
    static final int SOFT=0,SYSTEM=1,SOLID=2,PHOTO=3;
    static final int GLASS=0,CLEAR=1,FLAT=2;
    static final int[] COLORS={0xff14151a,0xff3d4759,0xff234885,0xff176660,0xff5a477e,0xff984964};
    static final String[] SWATCHES={"墨黑","石灰蓝","深海蓝","青绿","暮紫","莓红"};
    int background=SYSTEM,surface,color,dim,strength=48;
    boolean customBar=true,frost;

    Appearance(){}
    Appearance(SharedPreferences prefs){
        // 0.2.3 used the blurred mesh even if only the dock had ever been edited.
        // The old app could not distinguish that implicit choice from selecting it.
        background=Layout.clamp(prefs.getInt("wallpaperType",SYSTEM),0,PHOTO);
        boolean oldMesh=background==SOFT&&!prefs.contains("wallpaperFrost");
        if(oldMesh)background=SYSTEM;
        color=Layout.clamp(prefs.getInt("wallpaperColor",0),0,COLORS.length-1);
        surface=Layout.clamp(prefs.getInt("desktopSurface",GLASS),0,FLAT);
        dim=oldMesh?0:Layout.clamp(prefs.getInt("wallpaperDim",0),0,70);
        frost=prefs.getBoolean("wallpaperFrost",false);
        strength=Layout.clamp(prefs.getInt("wallpaperStrength",48),1,100);
        customBar=prefs.getBoolean("desktopStatus",true);
    }
    void save(SharedPreferences prefs){
        prefs.edit().putBoolean("systemWallpaper",background==SYSTEM).putInt("wallpaperType",background)
            .putInt("wallpaperColor",color).putInt("desktopSurface",surface).putInt("wallpaperDim",dim)
            .putBoolean("wallpaperFrost",frost).putInt("wallpaperStrength",strength)
            .putBoolean("desktopStatus",customBar).apply();
    }
    boolean usesFrost(){return frost&&(background==SYSTEM||background==PHOTO);}
    int mist(boolean nativeBlur){
        if(!usesFrost())return Color.TRANSPARENT;
        int alpha=Math.round(strength*(background==SYSTEM&&!nativeBlur?1.66f:.58f));
        return Color.argb(alpha,205,219,231);
    }
    int shade(boolean open){
        int alpha=Math.round(dim*2.55f);
        return open?Color.argb(Math.max(alpha,117),12,26,40):Color.argb(alpha,0,0,0);
    }
    Drawable wallpaper(Home h,Bitmap photo){
        if(background==SYSTEM)return new ColorDrawable(Color.TRANSPARENT);
        if(background==SOLID)return new ColorDrawable(COLORS[color]);
        if(background==SOFT)return Glass.backdrop(h);
        if(photo==null)return new ColorDrawable(COLORS[0]);
        return cropped(photo);
    }
    static Drawable cropped(Bitmap photo){
        return new Drawable(){
            final Paint p=new Paint(Paint.FILTER_BITMAP_FLAG|Paint.DITHER_FLAG);
            final Rect src=new Rect();
            @Override protected void onBoundsChange(Rect b){
                if(b.isEmpty())return;
                int w=photo.getWidth(),height=photo.getHeight();
                float scale=Math.max(b.width()/(float)w,b.height()/(float)height);
                int x=(w-Math.max(1,Math.round(b.width()/scale)))/2;
                int y=(height-Math.max(1,Math.round(b.height()/scale)))/2;
                src.set(x,y,w-x,height-y);
            }
            @Override public void draw(Canvas c){c.drawBitmap(photo,src,getBounds(),p);}
            @Override public void setAlpha(int a){p.setAlpha(a);invalidateSelf();}
            @Override public void setColorFilter(ColorFilter f){p.setColorFilter(f);invalidateSelf();}
            @Override public int getOpacity(){return PixelFormat.OPAQUE;}
        };
    }
}

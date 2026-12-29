package com.aosorter.home;

import android.graphics.*;
import android.graphics.drawable.*;
import android.os.Build;
import android.view.*;
import java.util.function.Consumer;

/** The wallpaper is drawn behind the workspace, never through the icons or the dock. */
final class DesktopWallpaper {
    private final Home h;
    private final Window window;
    private final ColorDrawable tint=new ColorDrawable(),shade=new ColorDrawable();
    private Appearance current;
    private Bitmap photo,softened;
    private Drawable photoBlur;
    private int source=-1;
    private boolean systemBlur,watching,light,folder;
    private final Consumer<Boolean> blurChanges=this::changeBlur;
    private void changeBlur(boolean enabled){
        if(!watching||systemBlur==enabled)return;
        systemBlur=enabled;
        update();
        h.wallpaperCapabilityChanged();
    }
    DesktopWallpaper(Home host){
        h=host;window=host.getWindow();
        if(Build.VERSION.SDK_INT>=29){
            window.setNavigationBarContrastEnforced(false);
            window.setStatusBarContrastEnforced(false);
        }
    }
    void watch(boolean active){
        if(Build.VERSION.SDK_INT<31||active==watching)return;
        WindowManager manager=h.getWindowManager();
        if(active){
            watching=true;
            try{
                blurChanges.accept(manager.isCrossWindowBlurEnabled());
                manager.addCrossWindowBlurEnabledListener(blurChanges);
            }catch(RuntimeException unavailable){blurChanges.accept(false);watching=false;}
        }else{
            watching=false;
            try{manager.removeCrossWindowBlurEnabledListener(blurChanges);}catch(RuntimeException ignored){}
        }
    }
    boolean canBlurSystem(){return systemBlur;}
    void show(Appearance look,Bitmap image){
        boolean system=look.background==Appearance.SYSTEM;
        if(system){
            window.addFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER);
            window.setFormat(PixelFormat.TRANSLUCENT);
        }else window.clearFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER);
        current=look;
        if(image!=photo||look.background!=Appearance.PHOTO){
            softened=null;photo=look.background==Appearance.PHOTO?image:null;
        }
        source=look.background;
        Drawable under=look.wallpaper(h,photo);
        photoBlur=null;
        if(source==Appearance.PHOTO&&photo!=null&&look.usesFrost()){
            if(softened==null)softened=Glass.frostedPhoto(photo);
            photoBlur=Appearance.cropped(softened);
            under=new LayerDrawable(new Drawable[]{under,photoBlur});
        }
        window.setBackgroundDrawable(new LayerDrawable(new Drawable[]{under,tint,shade}));
        update();
    }
    void backdrop(boolean light,boolean folder){
        this.light=light;this.folder=folder;
        update();
    }
    void update(){
        if(current==null)return;
        boolean frosted=current.usesFrost();
        boolean nativeBlur=source==Appearance.SYSTEM&&frosted&&systemBlur&&!light;
        if(Build.VERSION.SDK_INT>=31){
            WindowManager.LayoutParams p=window.getAttributes();
            int flag=WindowManager.LayoutParams.FLAG_BLUR_BEHIND;
            int radius=nativeBlur?h.dp(3+current.strength/4):0;
            if(((p.flags&flag)!=0)!=nativeBlur||p.getBlurBehindRadius()!=radius){
                p.flags=nativeBlur?p.flags|flag:p.flags&~flag;
                p.setBlurBehindRadius(radius);
                window.setAttributes(p);
            }
        }
        if(photoBlur!=null)photoBlur.setAlpha(frosted?Math.round(2.55f*current.strength):0);
        int mist=current.mist(nativeBlur);
        if(tint.getColor()!=mist)tint.setColor(mist);
        int color=light?Home.GROUPED:current.shade(folder);
        if(shade.getColor()!=color)shade.setColor(color);
    }
}

package com.aosorter.home;

import android.content.pm.ActivityInfo;
import android.content.pm.ApplicationInfo;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import java.util.Locale;

/** Classify Android's own packages, including OEM equivalents. Do not rely on icon titles alone. */
final class IconAnalysis {
    private static boolean any(String text,String...words){
        for(String key:words)if(text.contains(key))return true;
        return false;
    }
    static String category(ActivityInfo info,String label,String fallback){
        if((info.applicationInfo.flags&(ApplicationInfo.FLAG_SYSTEM|ApplicationInfo.FLAG_UPDATED_SYSTEM_APP))==0)return fallback;
        String text=(info.packageName+" "+label).toLowerCase(Locale.ROOT);
        if(any(text,".phone",".dialer","contacts","messaging",".mms","email","calendar","incallui",
            "permissioncontroller","vending","appstore","market","account","finddevice","wallet","reminder",
            "电话","通讯录","短信","日历","邮箱","邮件","应用商店","软件商店","账户","钱包","查找","便签"))return "系统服务";
        if(any(text,"gallery","photos","camera","music","weather","maps","video","podcast","health","fitness",
            "reader","recorder.video","图册","图库","相机","相册","天气","地图","音乐","视频","运动","健康"))return "系统生活";
        if(any(text,"settings","clock","deskclock","calculator","documentsui","filemanager","browser","search",
            "compass","recorder","downloads","securitycenter","flashlight","chrome","webview","设置","时钟","计算器",
            "指南针","文件","录音","浏览器","搜索","手电筒","手机管理","安全中心","下载","遥控"))return "系统工具";
        return fallback;
    }
    static final class Appearance {
        Palette.Tone tone=Palette.UNKNOWN;
        boolean plate;
    }
    static Appearance sample(Drawable drawable){
        Appearance result=new Appearance();
        if(drawable==null)return result;
        Bitmap image=Bitmap.createBitmap(24,24,Bitmap.Config.ARGB_8888);
        Rect old=drawable.copyBounds();
        try{
            drawable.setBounds(0,0,24,24);drawable.draw(new Canvas(image));
            int[] pixels=new int[400];image.getPixels(pixels,0,20,2,2,20,20);
            result.tone=Palette.dominant(pixels);
            if(!(drawable instanceof android.graphics.drawable.AdaptiveIconDrawable)){
                int transparent=0;
                int[] all=new int[24*24];image.getPixels(all,0,24,0,0,24,24);
                for(int px:all)if((px>>>24)<176)transparent++;
                result.plate=transparent>54;
            }
            return result;
        }catch(RuntimeException invalid){return result;}
        finally{drawable.setBounds(old);image.recycle();}
    }
}

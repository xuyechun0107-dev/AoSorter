package com.aosorter.home;

import android.app.ActivityManager;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.Build;
import android.provider.Settings;
import java.util.Locale;

/** Android exposes background restriction, but no common API for OEM autostart or cleaner lists. */
final class StartupSettings {
    enum Brand {
        SMARTISAN("应用自启动","进入 AoSorter 应用信息后，点「权限管理」，在「启动权限」下打开「应用自启动」。"),
        XIAOMI("后台自启动","在设置中搜索「后台自启动」或「自启动管理」，找到 AoSorter 桌面并允许自启动。"),
        COLOR_OS("自启动管理","在设置中搜索「自启动管理」，找到 AoSorter 桌面。若没有此项，可在应用耗电管理中查看「允许后台活动」。"),
        VIVO("自启动","在设置中搜索「自启动」，或在「权限管理」中找到 AoSorter 桌面，查看自启动权限。"),
        HUAWEI("应用启动管理","在设置中搜索「应用启动管理」。找到 AoSorter 桌面，按需改为手动管理，允许自启动和后台活动。"),
        HONOR("应用启动管理","在设置中搜索「应用启动管理」。找到 AoSorter 桌面，按需改为手动管理，允许自启动和后台活动。"),
        SAMSUNG("后台使用限制","在「电池」中找到「后台使用限制」。若 AoSorter 桌面被休眠，可将它移出休眠列表。"),
        ANDROID("后台使用","打开「电池」或「应用的电池使用情况」，检查是否允许后台使用。正常使用时保留系统优化即可。");

        final String label,steps;
        Brand(String label,String steps){this.label=label;this.steps=steps;}

        static Brand identify(String brand,String maker){
            // The brand can differ from the OEM (e.g. HONOR on earlier Huawei hardware).
            for(String name:new String[]{brand,maker}){
                if(name==null)continue;
                switch(name.trim().toLowerCase(Locale.ROOT)){
                    case "smartisan":return SMARTISAN;
                    case "xiaomi":case "redmi":case "poco":return XIAOMI;
                    case "oppo":case "oneplus":case "realme":return COLOR_OS;
                    case "vivo":case "iqoo":return VIVO;
                    case "huawei":return HUAWEI;
                    case "honor":return HONOR;
                    case "samsung":return SAMSUNG;
                }
            }
            return ANDROID;
        }
    }
    enum Restriction {
        RESTRICTED("受限"), NORMAL("未受限"), UNKNOWN("无法读取");
        final String text;
        Restriction(String text){this.text=text;}
    }
    static Restriction background(Context context){
        if(Build.VERSION.SDK_INT>=28){
            try{
                ActivityManager manager=context.getSystemService(ActivityManager.class);
                if(manager!=null)return manager.isBackgroundRestricted()?Restriction.RESTRICTED:Restriction.NORMAL;
            }catch(RuntimeException unavailable){/* Vendor policy can be unavailable. */}
        }
        return Restriction.UNKNOWN;
    }

    final Brand brand;
    private final Context context;
    StartupSettings(Context context,Brand brand){this.context=context;this.brand=brand;}
    private static Intent component(String pkg,String activity){
        return new Intent().setClassName(pkg,activity);
    }
    private static Intent settings(){return new Intent(Settings.ACTION_SETTINGS);}
    private Intent details(){
        return new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,Uri.fromParts("package",context.getPackageName(),null));
    }
    static boolean systemPage(ActivityInfo info){
        return info!=null&&info.exported&&info.enabled&&info.applicationInfo!=null&&info.applicationInfo.enabled
            &&(info.applicationInfo.flags&(ApplicationInfo.FLAG_SYSTEM|ApplicationInfo.FLAG_UPDATED_SYSTEM_APP))!=0;
    }
    // Only launch an explicitly resolved, accessible system page. Never follow a third-party handler.
    Intent resolve(Intent request){
        PackageManager pm=context.getPackageManager();
        try{
            for(ResolveInfo match:pm.queryIntentActivities(request,PackageManager.MATCH_DEFAULT_ONLY|PackageManager.MATCH_SYSTEM_ONLY)){
                ActivityInfo info=match.activityInfo;
                if(!systemPage(info))continue;
                if(info.permission!=null&&context.checkSelfPermission(info.permission)!=PackageManager.PERMISSION_GRANTED)continue;
                ComponentName name=new ComponentName(info.packageName,info.name);
                if(request.getComponent()==null||request.getComponent().equals(name))return new Intent(request).setComponent(name);
            }
        }catch(RuntimeException unavailable){/* Retry with a standard Settings action. */}
        return null;
    }
    private Intent first(Intent... options){
        for(Intent option:options){
            Intent page=resolve(option);
            if(page!=null)return page;
        }
        return null;
    }
    Intent startup(){
        switch(brand){
            case XIAOMI:return first(component("com.miui.securitycenter","com.miui.permcenter.autostart.AutoStartManagementActivity"));
            case HONOR:return first(component("com.hihonor.systemmanager","com.hihonor.systemmanager.startupmgr.ui.StartupNormalAppListActivity"),
                                    component("com.huawei.systemmanager","com.huawei.systemmanager.startupmgr.ui.StartupNormalAppListActivity"));
            case HUAWEI:return first(component("com.huawei.systemmanager","com.huawei.systemmanager.startupmgr.ui.StartupNormalAppListActivity"));
            case COLOR_OS:return first(component("com.oplus.safecenter","com.oplus.safecenter.startupapp.StartupAppListActivity"),
                                      component("com.coloros.safecenter","com.coloros.safecenter.permission.startup.StartupAppListActivity"));
            default:return null;
        }
    }
    Intent memory(){
        return brand==Brand.SMARTISAN?resolve(component("com.smartisanos.security",
            "com.smartisanos.clearmemory.ManagerApplicationsRunningActivity")):null;
    }
    private boolean launch(Intent request){
        Intent page=resolve(request);
        if(page==null)return false;
        try{
            context.startActivity(page);return true;
        }catch(RuntimeException rejected){return false;}
    }
    boolean home(){return launch(new Intent(Settings.ACTION_HOME_SETTINGS))||launch(settings());}
    boolean app(){return launch(details())||launch(settings());}
    boolean open(Intent preferred){
        if(preferred!=null&&launch(preferred))return true;
        return launch(settings())||launch(details());
    }
}

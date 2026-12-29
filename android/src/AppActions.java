package com.aosorter.home;

import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.UserManager;
import android.provider.Settings;
import android.view.*;
import android.widget.*;

/** A shelf move edits the draft. Only the system installer can remove a package. */
final class AppActions {
    static boolean system(ApplicationInfo info){
        return (info.flags&(ApplicationInfo.FLAG_SYSTEM|ApplicationInfo.FLAG_UPDATED_SYSTEM_APP))!=0;
    }
    static void open(Home h,Home.App app,Runnable hide){
        Panels.Sheet sheet=new Panels.Sheet(h,"管理应用");
        sheet.done.setText("取消");
        LinearLayout header=h.row(false);
        header.setPadding(h.dp(14),0,h.dp(14),0);
        header.addView(h.icon(app),h.dp(46),h.dp(46));h.space(header,12);
        LinearLayout names=h.row(true);
        names.addView(h.label(app.name,17,Home.INK,true),h.fill(h.dp(25)));
        names.addView(h.label(app.target.getPackageName(),12,Home.MUTED,false),h.fill(h.dp(20)));
        header.addView(names,h.share(-2));
        OrganizerUI.append(h,sheet.group(),header,73,14);
        sheet.action("移出桌面",()->{sheet.close();hide.run();});
        sheet.text("仅将这个图标移入回收区。点桌面上的「完成」保存，之后可在「整理」中移回。");
        systemOptions(h,sheet,app);
        sheet.open();
    }
    static void systemOptions(Home h,Panels.Sheet sheet,Home.App app){
        sheet.action("应用信息",()->details(h,app));
        if(app.system){
            sheet.text("系统应用可在「应用信息」中查看可用操作。");
            return;
        }
        if(!allowed(h,app)){
            sheet.text("当前设备限制了卸载。");
            return;
        }
        int count=0;
        for(Home.App entry:h.apps.values())
            if(app.target.getPackageName().equals(entry.target.getPackageName()))count++;
        sheet.action("卸载应用",()->uninstall(h,app)).setTextColor(OrganizerUI.RED);
        String warning=count>1?"这个应用有 "+count+" 个入口，卸载会一并移除。":"";
        sheet.text(warning+"系统确认卸载后，应用及其本机数据可能被删除。桌面撤销无法恢复应用。");
    }
    private static boolean allowed(Home h,Home.App app){
        if(app.system||h.getPackageName().equals(app.target.getPackageName()))return false;
        UserManager user=h.getSystemService(UserManager.class);
        return user!=null&&!user.hasUserRestriction(UserManager.DISALLOW_UNINSTALL_APPS)
            &&!user.hasUserRestriction(UserManager.DISALLOW_APPS_CONTROL);
    }
    private static boolean current(Home h,Home.App app){
        Home.App live=h.apps.get(app.id);
        return live!=null&&app.target.equals(live.target)&&!h.getPackageName().equals(app.target.getPackageName());
    }
    private static Uri address(Home.App app){return Uri.fromParts("package",app.target.getPackageName(),null);}
    private static void details(Home h,Home.App app){
        if(!current(h,app)){h.toast("应用已变化，请重新选择");return;}
        try{h.startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,address(app)));}
        catch(ActivityNotFoundException|SecurityException e){h.toast("请在系统设置中查看应用信息");}
    }
    static void uninstall(Home h,Home.App app){
        if(!current(h,app)||!allowed(h,app)){h.toast("当前无法卸载此应用");return;}
        PackageManager pm=h.getPackageManager();
        try{
            ActivityInfo target=pm.getActivityInfo(app.target,0);
            if(!target.exported||!app.target.getPackageName().equals(target.packageName)||
               target.applicationInfo==null||system(target.applicationInfo)){
                h.toast("应用状态已变化，请重新选择");return;
            }
            Intent ask=new Intent(Intent.ACTION_DELETE,address(app));
            // Avoid a third-party activity claiming the package: scheme. Never remove a
            // shortcut optimistically: resume and package broadcasts reconcile the board.
            for(ResolveInfo result:pm.queryIntentActivities(ask,PackageManager.MATCH_DEFAULT_ONLY|PackageManager.MATCH_SYSTEM_ONLY)){
                ActivityInfo receiver=result.activityInfo;
                if(receiver!=null&&receiver.exported&&receiver.applicationInfo!=null&&system(receiver.applicationInfo)){
                    ask.setClassName(receiver.packageName,receiver.name);
                    h.startActivity(ask);
                    return;
                }
            }
        }catch(PackageManager.NameNotFoundException stale){
            h.toast("此应用已变化，请重新选择");h.refresh();return;
        }catch(SecurityException|ActivityNotFoundException unavailable){
            // The vendor may only expose removal through the system app-details screen.
        }
        h.toast("请在系统应用信息中确认是否可卸载");details(h,app);
    }
}

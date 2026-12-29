package com.aosorter.home;

import android.content.Intent;
import android.content.pm.*;
import android.net.Uri;
import android.provider.AlarmClock;
import android.provider.MediaStore;
import java.util.*;

/** Read declarations via PackageManager only. No app is opened and no extra visibility is requested. */
final class AndroidCategories {
    private static final String[][] ROLES={
        {Intent.CATEGORY_APP_BROWSER,"浏览网盘"},{Intent.CATEGORY_APP_CALCULATOR,"工具"},
        {Intent.CATEGORY_APP_CALENDAR,"办公"},{Intent.CATEGORY_APP_CONTACTS,"社交"},
        {Intent.CATEGORY_APP_EMAIL,"办公"},{Intent.CATEGORY_APP_FILES,"工具"},
        {Intent.CATEGORY_APP_FITNESS,"医疗健康"},{Intent.CATEGORY_APP_GALLERY,"摄影"},
        {Intent.CATEGORY_APP_MAPS,"出行"},{Intent.CATEGORY_APP_MARKET,"工具"},
        {Intent.CATEGORY_APP_MESSAGING,"社交"},{Intent.CATEGORY_APP_MUSIC,"影音"},
        {Intent.CATEGORY_APP_WEATHER,"生活"}
    };
    private final Map<String,String> roles=new HashMap<>();
    private Map<String,String> actions;
    static AndroidCategories read(PackageManager pm){
        AndroidCategories result=new AndroidCategories();
        for(String[] item:ROLES)query(pm,result.roles,new Intent(Intent.ACTION_MAIN).addCategory(item[0]),0,item[1]);
        return result;
    }
    private static void query(PackageManager pm,Map<String,String> index,Intent purpose,int flags,String group){
        try{
            for(ResolveInfo match:pm.queryIntentActivities(purpose,flags)){
                ActivityInfo a=match.activityInfo;
                if(a!=null&&a.exported)add(index,a,group);
            }
        }catch(RuntimeException unavailable){
            // Some OEMs do not expose every optional role. Keep the other signals.
        }
    }
    private static Map<String,String> readActions(PackageManager pm){
        // Query matching declarations only. These intents are never sent to another app.
        Map<String,String> found=new HashMap<>();
        int flags=PackageManager.MATCH_DEFAULT_ONLY;
        query(pm,found,new Intent(Intent.ACTION_DIAL,Uri.parse("tel:")),flags,"社交");
        query(pm,found,new Intent(Intent.ACTION_SENDTO,Uri.parse("smsto:")),flags,"社交");
        query(pm,found,new Intent(Intent.ACTION_SENDTO,Uri.parse("mailto:")),flags,"办公");
        query(pm,found,new Intent(Intent.ACTION_VIEW,Uri.parse("geo:0,0")),flags,"出行");
        query(pm,found,new Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA),flags,"摄影");
        query(pm,found,new Intent(MediaStore.INTENT_ACTION_VIDEO_CAMERA),flags,"摄影");
        query(pm,found,new Intent(AlarmClock.ACTION_SET_ALARM),flags,"工具");
        return found;
    }
    void add(ActivityInfo a,String category){add(roles,a,category);}
    private static void add(Map<String,String> index,ActivityInfo a,String category){
        remember(index,a.packageName+"/"+a.name,category);
        remember(index,a.packageName,category);
    }
    private static void remember(Map<String,String> index,String key,String category){
        index.merge(key,category,(a,b)->a.equals(b)?a:"");
    }
    String role(ActivityInfo a,boolean multiple){return lookup(roles,a,multiple);}
    private static String lookup(Map<String,String> index,ActivityInfo a,boolean multiple){
        String hit=index.get(a.packageName+"/"+a.name);
        if(hit==null&&!multiple)hit=index.get(a.packageName);
        return hit==null||hit.isEmpty()?null:hit;
    }
    static String declared(ApplicationInfo app){
        switch(app.category){
            case ApplicationInfo.CATEGORY_GAME:return "游戏";
            case ApplicationInfo.CATEGORY_AUDIO:case ApplicationInfo.CATEGORY_VIDEO:return "影音";
            case ApplicationInfo.CATEGORY_IMAGE:return "摄影";
            case ApplicationInfo.CATEGORY_MAPS:return "出行";
            case ApplicationInfo.CATEGORY_SOCIAL:return "社交";
            case ApplicationInfo.CATEGORY_PRODUCTIVITY:return "办公";
            case ApplicationInfo.CATEGORY_NEWS:return "阅读";
            case ApplicationInfo.CATEGORY_ACCESSIBILITY:return "工具";
            default:return (app.flags&ApplicationInfo.FLAG_IS_GAME)!=0?"游戏":null;
        }
    }
    AppClassifier.Result classify(AppClassifier classifier,ActivityInfo a,String name,boolean multiple,PackageManager pm){
        String builtin=IconAnalysis.category(a,name,null);
        // A bundled third-party title can carry FLAG_SYSTEM too. Keep native platform
        // tools in the system groups, but don't put a carrier-bundled QQ Music there.
        if(builtin!=null&&(!classifier.hasPreset(a.packageName)||a.packageName.startsWith("com.android.")||
                a.packageName.startsWith("com.google.android.")||a.packageName.startsWith("com.miui.")||
                a.packageName.startsWith("com.sec.android.")))return new AppClassifier.Result(builtin,"系统应用");
        ApplicationInfo app=a.applicationInfo;
        AppClassifier.Result result=classifier.classify(a.packageName,name,multiple,role(a,multiple),declared(app),()->{
            try{
                CharSequence label=app.loadLabel(pm);
                return label==null?null:label.toString();
            }catch(RuntimeException unavailable){return null;}
        });
        if(!AppClassifier.OTHER.equals(result.category))return result;
        // These optional descriptions are local Android resources, not store requests.
        if(a.descriptionRes!=0)try{
            result=classifier.description(pm.getText(a.packageName,a.descriptionRes,app));
            if(!AppClassifier.OTHER.equals(result.category))return result;
        }catch(RuntimeException unavailable){ /* Optional resource may be missing. */ }
        if(!multiple&&app.descriptionRes!=0)try{
            result=classifier.description(app.loadDescription(pm));
            if(!AppClassifier.OTHER.equals(result.category))return result;
        }catch(RuntimeException unavailable){ /* A package may disappear during refresh. */ }
        if(actions==null)actions=readActions(pm);
        String handler=lookup(actions,a,multiple);
        if(handler!=null)return new AppClassifier.Result(handler,"系统功能");
        return classifier.component(a.name);
    }
}
